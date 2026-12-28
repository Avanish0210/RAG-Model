"""E40 stage 1: per-tenant recall and server latency of partition indexes over an ef_search ladder, by query source.

For every tenant with >= tau documents: own HNSW index (m=16, ef_construction=64), queries stored in a table, one
LATERAL join per ef, so no large request crosses the Windows port relay. Sources (all from REPORT queries):
  own_cal / own_eval : the tenant's own queries, split at random; own_eval is only used to score policies
  borrowed           : calibration-half queries of OTHER tenants
  stored             : the tenant's own stored vectors, self removed
Recall runs with several tenants in parallel. Latency (--timing) is a separate, strictly serial pass on own_eval.
Policies are applied afterwards by ragbench.calib_policy, so changing a policy never needs a new run.

    python -m ragbench.calib --seed 1 --zipf 1.0 --model snowflake-arctic-embed:33m --query-variant arctic --timing
"""
import argparse
import csv
import datetime
import json
import subprocess
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import psycopg

from . import c3, config, tenants

EFS = [40, 80, 120, 160, 240, 320, 480, 640]
S = "calib"
EXTRA, OUT = None, "calib"                                  # ragbench.calib_bgen: optional hook that adds query sources, and its own folder
NAMES = "scifact,nfcorpus,arguana,scidocs,fiqa,trec-covid,quora"


def build(dsn, t, X, srcs, tau):
    """Tenant table (+ HNSW if indexed), halfvec column, query table with exact 10th distances."""
    dim = X.shape[1]
    with psycopg.connect(dsn, autocommit=True) as c:
        c.execute(f"CREATE TABLE {S}.t{t} (i int, emb vector({dim}), emb_h halfvec({dim}))")
        with c.cursor().copy(f"COPY {S}.t{t} FROM STDIN") as cp:
            for i, v in enumerate(X):
                lit = c3.vec_literal(v)
                cp.write_row((i, lit, lit))
        c.execute("SET maintenance_work_mem='1GB'")
        c.execute("SET max_parallel_maintenance_workers=0")
        t0 = time.time()
        if len(X) >= tau:
            c.execute(f"CREATE INDEX t{t}_hnsw ON {S}.t{t} USING hnsw (emb vector_cosine_ops) WITH (m=16, ef_construction=64)")
        built = time.time() - t0
        c.execute(f"CREATE TABLE {S}.q{t} (src text, j int, self int, kth float8, emb vector({dim}))")
        with c.cursor().copy(f"COPY {S}.q{t} FROM STDIN") as cp:
            for s, (Q, selfs, _) in srcs.items():
                for j, q in enumerate(Q):
                    d = 1 - X @ q
                    if selfs is not None:
                        d[selfs[j]] = np.inf
                    cp.write_row((s, j, -1 if selfs is None else int(selfs[j]), float(np.partition(d, 9)[9] + 1e-4), c3.vec_literal(q)))
        c.execute(f"ALTER TABLE {S}.q{t} ADD PRIMARY KEY (src, j)")       # else enable_seqscan=off makes the lookup look huge and triggers JIT
        c.execute(f"ANALYZE {S}.t{t}")
        c.execute(f"ANALYZE {S}.q{t}")
    return built


def recall(dsn, t, srcs):
    out = {}
    with psycopg.connect(dsn, autocommit=True) as c:
        c.execute("SET enable_seqscan=off")
        for ef in EFS:
            c.execute(f"SET hnsw.ef_search={ef}")
            sql = (f"SELECT q.src, q.j, count(*) FILTER (WHERE r.i <> q.self AND r.d <= q.kth) FROM {S}.q{t} q CROSS JOIN LATERAL "
                   f"(SELECT i, emb <=> q.emb AS d FROM {S}.t{t} ORDER BY emb <=> q.emb LIMIT 11) r GROUP BY 1, 2")
            if ef == EFS[0]:
                plan = "\n".join(x[0] for x in c.execute("EXPLAIN " + sql).fetchall())
                assert f"t{t}_hnsw" in plan, plan
            for s, j, n in c.execute(sql).fetchall():
                out[s, j, ef] = min(10, n) / 10
    return {k: v for k, v in out.items()}


def timing(dsn, t, n, indexed, rng):
    """Server ms per query, arms in random order: each ef, and the half-precision exact scan (ef = 0)."""
    out = defaultdict(list)
    with psycopg.connect(dsn, autocommit=True, prepare_threshold=None) as c:
        for j in range(n):
            q = f"(SELECT emb FROM {S}.q{t} WHERE src='own_eval' AND j={j})"
            for ef in rng.permutation((EFS if indexed else []) + [0]):
                if ef:
                    c.execute(f"SET hnsw.ef_search={int(ef)}")
                c.execute(f"SET enable_seqscan={'off' if ef else 'on'}")   # at high ef the planner may prefer a full scan
                order = f"emb <=> {q}" if ef else f"(emb_h <=> {q}::halfvec) + 0"
                sql = f"SELECT i FROM {S}.t{t} ORDER BY {order} LIMIT 10"
                c.execute(sql).fetchall()                                  # untimed first, as in c3.run
                e = c.execute("EXPLAIN (ANALYZE, TIMING OFF, FORMAT JSON) " + sql).fetchone()[0][0]
                assert ("_hnsw" in json.dumps(e["Plan"])) == bool(ef)
                assert not (ef and "JIT" in e), "JIT in an index arm"
                out[int(ef)].append(e["Planning Time"] + e["Execution Time"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--zipf", type=float, default=1.0)
    ap.add_argument("--model", default=config.EMBED_MODEL)
    ap.add_argument("--query-variant", default="plain")
    ap.add_argument("--max-queries", type=int, default=5000, help="per dataset split; raised so more tenants have own queries")
    ap.add_argument("--tau", type=int, default=1000)
    ap.add_argument("--n-cal", type=int, default=200)
    ap.add_argument("--n-eval", type=int, default=300)
    ap.add_argument("--max-tenants", type=int, default=0, help="smoke runs only")
    ap.add_argument("--timing", action="store_true")
    ap.add_argument("--timing-queries", type=int, default=30)
    a = ap.parse_args()
    t0 = time.time()
    ids, mat, qids, qmat, qrels, role = c3.load_pooled(NAMES.split(","), "ollama", a.model, a.max_queries, a.query_variant)
    doc_t, q_t = tenants.assign_tenants(ids, qrels, 200, a.zipf, seed=a.seed)
    rows, own = defaultdict(list), defaultdict(list)
    for i, d in enumerate(ids):
        rows[doc_t[d]].append(i)
    rng = np.random.default_rng(4000 + a.seed)
    rep = [i for i, q in enumerate(qids) if q in q_t and role[q] == "report"]
    half = {i: bool(b) for i, b in zip(rep, rng.random(len(rep)) < 0.4)}   # True = calibration half
    for i in rep:
        own[q_t[qids[i]]].append(i)
    cal = np.array([i for i in rep if half[i]])
    cal_t = np.array([q_t[qids[i]] for i in cal])
    pick = sorted((int(t) for t in rows if len(rows[t]) >= a.tau), key=lambda t: -len(rows[t]))
    if a.max_tenants:
        pick = [pick[i] for i in np.linspace(3, len(pick) - 1, a.max_tenants).astype(int)]
    print(f"loaded {time.time() - t0:.0f}s: {len(ids)} docs, {len(rep)} report queries, {len(pick)} indexed tenants", flush=True)
    srcs, size = {}, {}
    for t in pick:
        X, size[t] = mat[rows[t]], len(rows[t])
        oc = [i for i in own[t] if half[i]][:a.n_cal]
        oe = [i for i in own[t] if not half[i]][:a.n_eval]
        b = rng.choice(cal[cal_t != t], a.n_cal, replace=False)
        s = rng.choice(len(X), min(a.n_cal, len(X)), replace=False)
        srcs[t] = {"own_cal": (qmat[oc], None, [qids[i] for i in oc]), "own_eval": (qmat[oe], None, [qids[i] for i in oe]),
                   "borrowed": (qmat[b], None, [qids[i] for i in b]), "stored": (X[s], s, [ids[rows[t][i]] for i in s])}
    if EXTRA:
        pick = EXTRA(a, pick, srcs)
    with psycopg.connect(config.PG_DSN, autocommit=True) as c:
        c.execute(f"DROP SCHEMA IF EXISTS {S} CASCADE")
        c.execute(f"CREATE SCHEMA {S}")
    out = config.subdir("results", OUT, datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    with ThreadPoolExecutor(4) as ex:
        built = dict(zip(pick, ex.map(lambda t: build(config.PG_DSN, t, mat[rows[t]], srcs[t], a.tau), pick)))
    print(f"built {time.time() - t0:.0f}s", flush=True)
    with ThreadPoolExecutor(6) as ex:
        rec = dict(zip(pick, ex.map(lambda t: recall(config.PG_DSN, t, srcs[t]), pick)))
    print(f"recall {time.time() - t0:.0f}s", flush=True)
    with open(out / "recall.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["tenant", "tenant_size", "source", "qid", "ef", "recall@10"])
        for t in pick:
            for (s, j, ef), v in sorted(rec[t].items()):
                w.writerow([t, size[t], s, srcs[t][s][2][j], ef, v])
    if a.timing:
        with open(out / "latency.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["tenant", "tenant_size", "ef", "j", "ms"])
            for t in pick:
                n = min(a.timing_queries, len(srcs[t]["own_eval"][2]))
                for ef, v in timing(config.PG_DSN, t, n, True, rng).items():
                    w.writerows([t, size[t], ef, j, x] for j, x in enumerate(v))
        print(f"timing {time.time() - t0:.0f}s", flush=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    (out / "manifest.json").write_text(json.dumps({"args": vars(a), "commit": commit, "n_docs": len(ids), "build_s": built,
                                                   "own_eval_n": {t: len(srcs[t]["own_eval"][2]) for t in pick}, "efs": EFS}, indent=2))
    with psycopg.connect(config.PG_DSN, autocommit=True) as c:
        c.execute(f"DROP SCHEMA {S} CASCADE")
    n = [len(srcs[t]["own_eval"][2]) for t in pick]
    print(f"tenants with >= 50 own evaluation queries: {sum(x >= 50 for x in n)}/{len(n)}; done {time.time() - t0:.0f}s -> {out}")


if __name__ == "__main__":
    main()

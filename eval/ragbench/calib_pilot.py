"""EXPLORATORY pilot (seed 0, TUNING queries only; not reportable): does recall in a tenant's own HNSW index differ by
query source? Sources: the tenant's own queries, other tenants' queries, and stored documents used as queries (self
removed). Recall only, no timing, so tenants run in parallel. Queries sit in a table, so no 44 ms port relay cost.

    python -m ragbench.calib_pilot --model snowflake-arctic-embed:33m --query-variant arctic
"""
import argparse
import json
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import psycopg

from . import config, tenants
from .c3 import load_pooled, vec_literal

EFS = [40, 80, 160, 320]
SCHEMA = "calib_pilot"


def one_tenant(dsn, t, X, sources):
    """Build the tenant's table + HNSW (defaults m=16, efc=64); return {(source, ef): per-query recall@10}."""
    out, dim = {}, X.shape[1]
    with psycopg.connect(dsn, autocommit=True) as c:
        c.execute(f"CREATE TABLE {SCHEMA}.t{t} (i int, emb vector({dim}))")
        with c.cursor().copy(f"COPY {SCHEMA}.t{t} FROM STDIN") as cp:
            for i, v in enumerate(X):
                cp.write_row((i, vec_literal(v)))
        c.execute("SET maintenance_work_mem='512MB'")
        c.execute("SET max_parallel_maintenance_workers=0")
        c.execute(f"CREATE INDEX ON {SCHEMA}.t{t} USING hnsw (emb vector_cosine_ops)")
        c.execute(f"CREATE TABLE {SCHEMA}.q{t} (src text, j int, self int, emb vector({dim}))")
        truth = {}
        with c.cursor().copy(f"COPY {SCHEMA}.q{t} FROM STDIN") as cp:
            for s, (Q, selfs) in sources.items():
                for j, q in enumerate(Q):
                    d = 1 - X @ q
                    if selfs is not None:
                        d[selfs[j]] = np.inf
                    truth[s, j] = np.partition(d, 9)[9] + 1e-4
                    cp.write_row((s, j, -1 if selfs is None else int(selfs[j]), vec_literal(q)))
        c.execute("SET enable_seqscan=off")
        for ef in EFS:
            c.execute(f"SET hnsw.ef_search={ef}")
            rows = c.execute(f"SELECT q.src, q.j, q.self, r.i, r.d FROM {SCHEMA}.q{t} q CROSS JOIN LATERAL "
                             f"(SELECT i, emb <=> q.emb AS d FROM {SCHEMA}.t{t} ORDER BY emb <=> q.emb LIMIT 11) r "
                             f"ORDER BY q.src, q.j, r.d").fetchall()
            got = defaultdict(list)
            for s, j, self_, i, d in rows:
                if i != self_ and len(got[s, j]) < 10:
                    got[s, j].append(d)
            for s in sources:
                out[s, ef] = [min(10, sum(d <= truth[s, j] for d in got[s, j])) / 10 for j in range(len(sources[s][0]))]
    return t, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=config.EMBED_MODEL)
    ap.add_argument("--query-variant", default="plain")
    ap.add_argument("--n-tenants", type=int, default=16)
    ap.add_argument("--n-q", type=int, default=60)
    a = ap.parse_args()
    t0 = time.time()
    names = "scifact,nfcorpus,arguana,scidocs,fiqa,trec-covid,quora".split(",")
    ids, mat, qids, qmat, qrels, role = load_pooled(names, "ollama", a.model, 1000, a.query_variant)
    doc_t, q_t = tenants.assign_tenants(ids, qrels, 200, 1.0, seed=0)
    rows, own = defaultdict(list), defaultdict(list)
    for i, d in enumerate(ids):
        rows[doc_t[d]].append(i)
    tune = [i for i, q in enumerate(qids) if q in q_t and role[q] == "tune"]
    for i in tune:
        own[q_t[qids[i]]].append(i)
    rng = np.random.default_rng(0)
    ok = [t for t in rows if 1000 <= len(rows[t]) <= 15000 and len(own[t]) >= 8]
    pick = sorted(rng.choice(ok, min(a.n_tenants, len(ok)), replace=False), key=lambda t: -len(rows[t]))
    print(f"loaded in {time.time()-t0:.0f}s; {len(ok)} eligible tenants, using {len(pick)}", flush=True)
    with psycopg.connect(config.PG_DSN, autocommit=True) as c:
        c.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
        c.execute(f"CREATE SCHEMA {SCHEMA}")
    jobs = []
    for t in pick:
        X = mat[rows[t]]
        other = [i for i in tune if q_t[qids[i]] != t]
        s = rng.choice(len(X), a.n_q, replace=False)
        jobs.append((int(t), X, {"own": (qmat[own[t][:a.n_q]], None),
                                 "other": (qmat[rng.choice(other, a.n_q, replace=False)], None),
                                 "stored": (X[s], s)}))
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda j: one_tenant(config.PG_DSN, *j), jobs))
    with psycopg.connect(config.PG_DSN, autocommit=True) as c:
        c.execute(f"DROP SCHEMA {SCHEMA} CASCADE")
    print("tenant size n_own | " + " | ".join(f"{s}@{e}" for s in ("own", "other", "stored") for e in EFS))
    for t, r in res:
        print(t, len(rows[t]), len(r["own", 40]), "|", " ".join(f"{np.mean(r[s, e]):.3f}" for s in ("own", "other", "stored") for e in EFS))
    for s in ("own", "other", "stored"):
        print(s, "tenant-mean recall", {e: round(float(np.mean([np.mean(r[s, e]) for _, r in res])), 3) for e in EFS},
              "tenants < 0.95", {e: sum(np.mean(r[s, e]) < .95 for _, r in res) for e in EFS})
    out = config.subdir("results", "calib_pilot") / f"{a.model.split(':')[0]}_{time.strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps([{"tenant": t, "size": len(rows[t]), **{f"{s}@{e}": v for (s, e), v in r.items()}} for t, r in res]))
    print(f"total {time.time()-t0:.0f}s -> {out}")


if __name__ == "__main__":
    main()

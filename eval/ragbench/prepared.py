"""E38: prepared statements (custom / auto / generic plans) on the tables of run 20261225-143723 (nomic, seed 1, s=1.0).

psql runs INSIDE the container and reads a script on stdin, so the Windows port relay (44 ms per large request) plays no
part. Every query runs as EXPLAIN (ANALYZE, TIMING OFF) EXECUTE (plan, time) and as EXECUTE (rows, recall). Arms run in
random order, one at a time. `auto` uses several sessions with different query orders.

    python -m ragbench.prepared --per-bucket 300
"""
import argparse
import csv
import datetime
import json
import re
import subprocess
import time
from collections import defaultdict

import numpy as np

from . import c3, config, tenants

TABLE = {"shared": "docs", "partition": "docs_p", "partial": "docs_pi"}
PSQL = ["docker", "exec", "-i", "AIClinic", "psql", "-U", "postgres", "-d", "rag_database", "-qAtX", "-v", "ON_ERROR_STOP=1"]


def session(layout, mode, jobs, lits, warm):
    """Run one psql session; returns [(ms, plan, dists)] per job."""
    s = [f"SET plan_cache_mode = {mode};",
         f"PREPARE p(vector, int) AS SELECT id, emb <=> $1 AS d FROM c3.{TABLE[layout]} WHERE tenant = $2 ORDER BY emb <=> $1 LIMIT 10;"]
    for q, t in warm:                      # warms the cache with a plain statement, so the prepared one stays unused
        s.append(f"SELECT count(*) FROM (SELECT id FROM c3.{TABLE[layout]} WHERE tenant = {t} ORDER BY emb <=> '{lits[q]}' LIMIT 10) w;")
    for q, t in jobs:
        s += [r"\echo @@E", f"EXPLAIN (ANALYZE, TIMING OFF, FORMAT JSON) EXECUTE p('{lits[q]}', {t});",
              r"\echo @@R", f"EXECUTE p('{lits[q]}', {t});"]
    r = subprocess.run(PSQL, input="\n".join(s) + "\n", capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    out = []
    for block in r.stdout.split("@@E\n")[1:]:
        e, rows = block.split("@@R\n") if "@@R\n" in block else (block.split("@@R")[0], "")
        j = json.loads(e)[0]
        out.append((j["Planning Time"] + j["Execution Time"], c3.plan_kind(json.dumps(j["Plan"])),
                    [float(x.rsplit("|", 1)[1]) for x in rows.splitlines() if "|" in x]))
    assert len(out) == len(jobs), (len(out), len(jobs))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-bucket", type=int, default=300)
    ap.add_argument("--auto-sessions", type=int, default=5)
    ap.add_argument("--layouts", default="shared,partition,partial")
    a = ap.parse_args()
    names = "scifact,nfcorpus,arguana,scidocs,fiqa,trec-covid,quora".split(",")
    ids, mat, qids, qmat, qrels, role = c3.load_pooled(names, "ollama", config.EMBED_MODEL)
    doc_t, q_t = tenants.assign_tenants(ids, qrels, 200, 1.0, seed=1)
    bucket = tenants.size_buckets(doc_t)
    rows = defaultdict(list)
    for i, d in enumerate(ids):
        rows[doc_t[d]].append(i)
    db = subprocess.run(PSQL + ["-c", "SELECT tenant, count(*) FROM c3.docs GROUP BY 1"], capture_output=True, text=True, check=True).stdout
    assert {int(x.split("|")[0]): int(x.split("|")[1]) for x in db.split()} == {t: len(r) for t, r in rows.items()}, "table is another layout"
    qidx = {q: i for i, q in enumerate(qids)}
    use = sorted(q for q in q_t if role[q] == "report")
    rng = np.random.default_rng(1001)                                 # same job list as run 20261225-143723
    jobs = [("own", q, q_t[q]) for q in use]
    for t in sorted(rows):
        jobs += [("probe", str(q), t) for q in rng.choice(use, 10, replace=False)]
    by = defaultdict(list)
    for j in jobs:
        by[bucket[j[2]]].append(j)
    rng = np.random.default_rng(38)
    pick = [b[i] for b in (by[k] for k in sorted(by)) for i in rng.permutation(len(b))[:a.per_bucket]]
    lits = {q: c3.vec_literal(qmat[qidx[q]]) for _, q, _ in pick}
    truth = {(q, t): c3.exact_topk(mat, np.array(rows[t]), qmat[qidx[q]])[1] for _, q, t in pick}
    del mat
    print(f"{len(pick)} queries, per bucket { {k: min(len(v), a.per_bucket) for k, v in by.items()} }", flush=True)
    arms = [(l, m, s) for l in a.layouts.split(",") for m in ("force_custom_plan", "auto", "force_generic_plan")
            for s in range(a.auto_sessions if m == "auto" else 1)]
    for layout in a.layouts.split(","):                              # discarded pass: the smoke run showed cold-cache outliers
        session(layout, "force_custom_plan", [(q, int(t)) for _, q, t in pick], lits, [])
        print(f"  prewarmed {layout}", flush=True)
    res = []
    for n in rng.permutation(len(arms)):
        layout, mode, sess = arms[n]
        order = rng.permutation(len(pick))
        if mode == "auto":                                           # each session gets its own share of the queries
            order = order[: len(pick) // a.auto_sessions]
        js = [pick[i] for i in order]
        t0 = time.time()
        got = session(layout, mode, [(q, int(t)) for _, q, t in js], lits, [(pick[i][1], int(pick[i][2])) for i in rng.permutation(len(pick))[:60]])
        for pos, ((kind, q, t), (ms, plan, d)) in enumerate(zip(js, got)):
            res.append({"layout": layout, "mode": mode, "session": sess, "pos": pos, "kind": kind, "qid": q, "tenant": int(t),
                        "tenant_size": len(rows[t]), "bucket": bucket[t], "returned": len(d),
                        "recall@10": c3.recall_vs_exact(d, truth[q, t]), "latency_ms": ms, "plan": plan})
        print(f"  {layout} {mode} #{sess}: {len(js)} queries, {time.time() - t0:.0f}s", flush=True)
    out = config.subdir("results", "prepared", datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    with open(out / "per_query.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(res[0]))
        w.writeheader()
        w.writerows(res)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    sett = subprocess.run(PSQL + ["-c", "SELECT name||'='||setting FROM pg_settings WHERE name IN ('shared_buffers','work_mem','jit','effective_cache_size','max_parallel_workers_per_gather','hnsw.iterative_scan')"], capture_output=True, text=True).stdout.split()
    (out / "manifest.json").write_text(json.dumps({"args": vars(a), "commit": commit, "tables_from_run": "20261225-143723", "server": sett}, indent=2))
    L = ["| layout | mode | bucket | n | recall@10 | short | p50 ms | p95 ms | plans |", "|---|---|---|---|---|---|---|---|---|"]
    for l in a.layouts.split(","):
        for m in ("force_custom_plan", "auto", "force_generic_plan"):
            for b in c3.BUCKETS:
                s = [r for r in res if (r["layout"], r["mode"], r["bucket"]) == (l, m, b)]
                if s:
                    lat = [r["latency_ms"] for r in s]
                    pl = defaultdict(int)
                    for r in s:
                        pl[r["plan"]] += 1
                    L.append(f"| {l} | {m} | {b} | {len(s)} | {np.mean([r['recall@10'] for r in s]):.3f} | "
                             f"{np.mean([r['returned'] < 10 for r in s]):.3f} | {np.median(lat):.2f} | {np.percentile(lat, 95):.2f} | {dict(pl)} |")
    (out / "summary.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L) + f"\n{out}")


if __name__ == "__main__":
    main()

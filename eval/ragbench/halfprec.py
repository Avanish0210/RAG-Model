"""E39: exact against half precision on separately built, compact tables (rows from c3.docs: nomic, seed 1, s=1.0).

Tables e39.full (vector only), e39.half (halfvec only), e39.both (both columns, written in one pass). Arms are interleaved
per query in random order inside one psql session in the container, one client. Recall is against numpy full precision.
The half table returns ids; its recall is computed from full-precision distances of those ids.

    python -m ragbench.halfprec --per-bucket 200
"""
import argparse
import csv
import datetime
import json
import subprocess
from collections import defaultdict

import numpy as np

from . import c3, config, tenants
from .prepared import PSQL

ARMS = {
    "exact_full": "SELECT id FROM e39.full WHERE tenant={t} ORDER BY (emb <=> '{q}'::vector) + 0 LIMIT 10",
    "exact_full_on_both": "SELECT id FROM e39.both WHERE tenant={t} ORDER BY (emb <=> '{q}'::vector) + 0 LIMIT 10",
    "half_on_both": "SELECT id FROM e39.both WHERE tenant={t} ORDER BY (emb_h <=> '{q}'::halfvec) + 0 LIMIT 10",
    "half_only": "SELECT id FROM e39.half WHERE tenant={t} ORDER BY (emb_h <=> '{q}'::halfvec) + 0 LIMIT 10",
}


def psql(sql):
    r = subprocess.run(PSQL, input=sql, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    return r.stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-bucket", type=int, default=200)
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--reuse", action="store_true", help="use the e39 tables an earlier --keep call built")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    names = "scifact,nfcorpus,arguana,scidocs,fiqa,trec-covid,quora".split(",")
    ids, mat, qids, qmat, qrels, role = c3.load_pooled(names, "ollama", config.EMBED_MODEL)
    doc_t, q_t = tenants.assign_tenants(ids, qrels, 200, 1.0, seed=1)
    bucket, pos = tenants.size_buckets(doc_t), {d: i for i, d in enumerate(ids)}
    rows, by = defaultdict(list), defaultdict(list)
    for i, d in enumerate(ids):
        rows[doc_t[d]].append(i)
    qidx = {q: i for i, q in enumerate(qids)}
    use = sorted(q for q in q_t if role[q] == "report")
    rng = np.random.default_rng(1001)
    jobs = [(q, q_t[q]) for q in use] + [(str(q), t) for t in sorted(rows) for q in rng.choice(use, 10, replace=False)]
    for j in jobs:
        by[bucket[j[1]]].append(j)
    rng = np.random.default_rng(39)
    pick = [b[i] for b in (by[k] for k in sorted(by)) for i in rng.permutation(len(b))[:a.per_bucket]]
    n = psql("SELECT count(*) FROM c3.docs").strip()
    assert int(n) == len(ids)
    build = "DROP SCHEMA IF EXISTS e39 CASCADE; CREATE SCHEMA e39;"
    for name, cols in (("full", "emb"), ("half", "emb::halfvec(768) AS emb_h"), ("both", "emb, emb::halfvec(768) AS emb_h")):
        build += (f"CREATE UNLOGGED TABLE e39.{name} AS SELECT id, tenant, {cols} FROM c3.docs; CREATE INDEX {name}_tenant_idx ON e39.{name} (tenant);"
                  f"VACUUM (ANALYZE) e39.{name}; SELECT '{name}', pg_table_size('e39.{name}');")
    if not a.reuse:
        psql(build)
    sizes = psql("".join(f"SELECT '{x}', pg_table_size('e39.{x}'), (SELECT count(*) FROM e39.{x});" for x in ("full", "half", "both"))).split()
    print("table bytes", sizes, flush=True)
    seq, script = [], []
    for rep in range(a.reps):
        for i in rng.permutation(len(pick)):
            q, t = pick[i]
            for arm in rng.permutation(list(ARMS)):
                sql = ARMS[arm].format(t=int(t), q=c3.vec_literal(qmat[qidx[q]]))
                seq.append((rep, int(i), str(arm)))
                script.append("\\echo @@R\n" + sql + ";\n\\echo @@E\nEXPLAIN (ANALYZE, TIMING OFF, FORMAT JSON) " + sql + ";")  # untimed first, as in c3.run
    blocks = psql("\n".join(script) + "\n").split("@@R\n")[1:]
    assert len(blocks) == len(seq)
    ms, rec, plans = defaultdict(list), {}, {}
    truth = {}
    for (rep, i, arm), b in zip(seq, blocks):
        r, _, e = b.partition("@@E\n")
        j = json.loads(e)[0]
        q, t = pick[i]
        ms[i, arm].append(j["Planning Time"] + j["Execution Time"])
        plans[i, arm] = c3.plan_kind(json.dumps(j["Plan"]))
        if rep == 0:
            if i not in truth:
                truth[i] = c3.exact_topk(mat, np.array(rows[t]), qmat[qidx[q]])[1]
            got = [pos[x] for x in r.split()]
            rec[i, arm] = c3.recall_vs_exact(list(1 - mat[got] @ qmat[qidx[q]]), truth[i])
    out = config.subdir("results", "halfprec", datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    recs = [{"arm": arm, "qid": pick[i][0], "tenant": int(pick[i][1]), "tenant_size": len(rows[pick[i][1]]), "bucket": bucket[pick[i][1]],
             "recall@10": rec[i, arm], "latency_ms": float(np.median(v)), "plan": plans[i, arm]} for (i, arm), v in ms.items()]
    with open(out / "per_query.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(recs[0]))
        w.writeheader()
        w.writerows(recs)
    (out / "manifest.json").write_text(json.dumps({"args": vars(a), "table_bytes": sizes, "rows_from_run": "20261225-143723"}, indent=2))
    L = [f"table bytes: {sizes}", "", "| arm | bucket | n | recall@10 | p50 ms | p95 ms | p95 ratio exact_full / arm |", "|---|---|---|---|---|---|---|"]
    for b in c3.BUCKETS:
        base = np.percentile([r["latency_ms"] for r in recs if r["arm"] == "exact_full" and r["bucket"] == b], 95)
        for arm in ARMS:
            s = [r for r in recs if r["arm"] == arm and r["bucket"] == b]
            lat = [r["latency_ms"] for r in s]
            L.append(f"| {arm} | {b} | {len(s)} | {np.mean([r['recall@10'] for r in s]):.4f} | {np.median(lat):.2f} | {np.percentile(lat, 95):.2f} | {base / np.percentile(lat, 95):.2f} |")
    (out / "summary.md").write_text("\n".join(L), encoding="utf-8")
    if not a.keep:
        psql("DROP SCHEMA e39 CASCADE")
    print("\n".join(L) + f"\n{out}")


if __name__ == "__main__":
    main()

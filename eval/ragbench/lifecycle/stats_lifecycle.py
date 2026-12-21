"""Article-clustered statistics for a lifecycle run (queries of one article are not independent).

    python -m ragbench.lifecycle.stats_lifecycle RAG-Research/results/lifecycle-v0/<run>

CIs: cluster bootstrap over articles (resample articles, keep all their queries). Paired tests: cluster sign-flip
permutation on per-article summed differences, Holm-corrected over the comparison family below.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from .. import config, metrics

N = 10000
COMPARISONS = [  # (metric, qtype, (scope, method) A, (scope, method) B)
    ("latest@1", "changed", ("all", "convex_plain+recency"), ("all", "convex_plain")),
    ("stale_above", "changed", ("all", "convex_plain+recency"), ("all", "convex_plain")),
    ("latest@1", "changed", ("active", "bm25"), ("all", "convex_plain+recency")),
    ("latest@1", "changed", ("active", "bm25"), ("active", "dense_plain")),
    ("latest@1", "changed", ("active", "convex_plain"), ("active", "bm25")),
    ("ndcg@10", "changed", ("active", "convex_plain+recency"), ("active", "convex_plain")),
    ("ndcg@10", "stable", ("all", "convex_plain+recency"), ("all", "convex_plain")),
]


def cluster_ci(vals: np.ndarray, groups: np.ndarray, n=N, seed=0):
    rng = np.random.default_rng(seed)
    ug = np.unique(groups)
    sums = np.array([vals[groups == g].sum() for g in ug])
    cnts = np.array([(groups == g).sum() for g in ug])
    idx = rng.integers(0, len(ug), size=(n, len(ug)))
    means = sums[idx].sum(1) / cnts[idx].sum(1)
    return float(vals.mean()), float(np.quantile(means, .025)), float(np.quantile(means, .975))


def cluster_signflip_p(d: np.ndarray, groups: np.ndarray, n=N, seed=0) -> float:
    rng = np.random.default_rng(seed)
    ug = np.unique(groups)
    s = np.array([d[groups == g].sum() for g in ug])
    obs = abs(s.sum())
    flips = rng.choice([-1.0, 1.0], size=(n, len(ug)))
    return float((np.sum(np.abs((flips * s).sum(1)) >= obs - 1e-12) + 1) / (n + 1))


def main(run_dir: str):
    run = Path(run_dir)
    queries = {}
    with open(config.subdir("datasets", "lifecycle-v0") / "queries.jsonl", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                queries[r["_id"]] = r["article"]
    pq = defaultdict(dict)  # (scope, method, qtype, metric) -> {qid: value}
    with open(run / "per_query.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            for m in ("ndcg@10", "latest@1", "stale_above", "stale_rate@10"):
                if r[m] != "":
                    pq[(r["scope"], r["method"], r["qtype"], m)][r["qid"]] = float(r[m])
    out = ["| scope | method | qtype | metric | n | articles | mean | 95% CI (article bootstrap) |", "|---|---|---|---|---|---|---|---|"]
    for (scope, method, qt, m), v in sorted(pq.items()):
        if m not in ("ndcg@10", "latest@1", "stale_above"):
            continue
        q = sorted(v)
        g = np.array([queries[x] for x in q])
        mean, lo, hi = cluster_ci(np.array([v[x] for x in q]), g)
        out.append(f"| {scope} | {method} | {qt} | {m} | {len(q)} | {len(set(g))} | {mean:.3f} | [{lo:.3f}, {hi:.3f}] |")
    rows, ps = [], []
    for m, qt, a, b in COMPARISONS:
        va, vb = pq[(*a, qt, m)], pq[(*b, qt, m)]
        q = sorted(va)
        d = np.array([va[x] - vb[x] for x in q])
        g = np.array([queries[x] for x in q])
        mean, lo, hi = cluster_ci(d, g)
        p = cluster_signflip_p(d, g)
        ps.append(p)
        rows.append((m, qt, a, b, mean, lo, hi, p, metrics.cohens_d_paired([va[x] for x in q], [vb[x] for x in q])))
    adj = metrics.holm(ps)
    out += ["", "| comparison (A - B) | metric | qtype | diff | 95% CI | p (cluster sign-flip) | p Holm | d_z |", "|---|---|---|---|---|---|---|---|"]
    for (m, qt, a, b, mean, lo, hi, p, dz), pa in zip(rows, adj):
        out.append(f"| {a[0]}/{a[1]} - {b[0]}/{b[1]} | {m} | {qt} | {mean:+.3f} | [{lo:+.3f}, {hi:+.3f}] | {p:.4f} | {pa:.4f} | {dz:.2f} |")
    text = "\n".join(out)
    (run / "stats_clustered.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main(sys.argv[1])

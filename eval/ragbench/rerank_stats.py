"""K10 / E21: reranker setup check and stronger reranker, on the four BEIR collections.

    python -m ragbench.rerank_stats --runs scifact=<stamp>,nfcorpus=<stamp>,arguana=<stamp>,scidocs=<stamp>

1. Setup check (H13): BM25 top-100 + ms-marco-MiniLM-L-6-v2 against BEIR Table 2 (BM25+CE, nDCG@10).
2. H14: each reranker x first stage against tuned convex fusion (convex_cv), paired query bootstrap CI, paired bootstrap p,
   Holm over all 24 tests (2 models x 3 first stages x 4 datasets); "matters" = |diff| >= 0.01.
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict

import numpy as np

from . import config, metrics
from .beir_stats import boot_diff_ci

BEIR_T2 = {  # Thakur et al. 2021, Table 2, nDCG@10 (read from arXiv 2104.08663v4, p. 7)
    "scifact": {"bm25": 0.665, "bm25_ce": 0.688}, "nfcorpus": {"bm25": 0.325, "bm25_ce": 0.350},
    "arguana": {"bm25": 0.315, "bm25_ce": 0.311}, "scidocs": {"bm25": 0.158, "bm25_ce": 0.166},
}


def load(path):
    per = defaultdict(dict)
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            per[r["run"]][r["qid"]] = float(r["ndcg@10"])
    return per


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs", required=True)
    a = ap.parse_args(argv)
    runs = dict(x.split("=") for x in a.runs.split(","))
    root = config.home() / "results"
    out = ["# Reranker check (E21)\n", "## Setup check against BEIR Table 2 (nDCG@10)\n",
           "| dataset | our BM25 | BEIR BM25 | our BM25 + MiniLM (top-100) | BEIR BM25+CE | diff |", "|---|---|---|---|---|---|"]
    tests = []
    for ds, stamp in runs.items():
        per = load(root / ds / stamp / "per_query.csv")
        names = list(per)
        mm = np.mean(list(per["bm25"].values()))
        ce = next((n for n in names if n.startswith("rerank_") and "MiniLM" in n and "_bm25_" in n), None)
        cev = np.mean(list(per[ce].values())) if ce else float("nan")
        out.append(f"| {ds} | {mm:.3f} | {BEIR_T2[ds]['bm25']:.3f} | {cev:.3f} | {BEIR_T2[ds]['bm25_ce']:.3f} | "
                   f"{cev - BEIR_T2[ds]['bm25_ce']:+.3f} |")
        base = per["convex_cv_bm25_plain"]
        for n in sorted(x for x in names if x.startswith("rerank_")):
            qids = sorted(base)
            d = np.array([per[n][q] - base[q] for q in qids])
            est, lo, hi = boot_diff_ci(d)
            p = metrics.paired_bootstrap_p([per[n][q] for q in qids], [base[q] for q in qids])
            dz = float(d.mean() / d.std(ddof=1)) if d.std(ddof=1) > 0 else 0.0
            tests.append([ds, n, float(np.mean([per[n][q] for q in qids])), float(np.mean(list(base.values()))),
                          est, lo, hi, p, dz])
    adj = metrics.holm([t[7] for t in tests])
    out += ["", f"## Rerankers against tuned convex fusion (Holm over {len(tests)} tests)\n",
            "| dataset | run | nDCG@10 | convex_cv | diff [95% CI] | p Holm | d_z | significant | matters |",
            "|---|---|---|---|---|---|---|---|---|"]
    for t, p in zip(tests, adj):
        out.append(f"| {t[0]} | {t[1]} | {t[2]:.3f} | {t[3]:.3f} | {t[4]:+.4f} [{t[5]:+.4f}, {t[6]:+.4f}] | {p:.4f} | "
                   f"{t[8]:+.2f} | {'yes' if p < 0.05 else 'no'} | {'yes' if abs(t[4]) >= 0.01 else 'no'} |")
    dest = config.subdir("results", "rerank_analysis")
    (dest / "rerank_stats.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()

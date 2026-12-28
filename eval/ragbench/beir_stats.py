"""Paired comparisons with 95% CIs for the BEIR baseline tables (K2, K3).

    python -m ragbench.beir_stats

Reads the per-query nDCG@10 of the final baseline run per dataset (commit 35fff4e, full corpus, all queries) and
reports, for each comparison, the mean paired difference with a 95% query-bootstrap CI, a paired bootstrap p-value
(Holm over all datasets x comparisons), Cohen's d_z, and whether |diff| >= 0.01 ("matters").
Convex fusion uses the cross-validated alpha (convex_cv_*) so that no test query tunes its own weight.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

import numpy as np

from . import config, metrics

RUNS = {"scifact": "20261217-030027", "nfcorpus": "20261217-031251",
        "arguana": "20261217-033257", "scidocs": "20261217-034109"}
COMPARISONS = [
    ("dense_plain", "bm25"),
    ("rrf_bm25_plain", "bm25"), ("rrf_bm25_plain", "dense_plain"),
    ("convex_cv_bm25_plain", "bm25"), ("convex_cv_bm25_plain", "dense_plain"),
    ("convex_cv_bm25_plain", "rrf_bm25_plain"),
    ("pg_rank", "bm25"), ("pg_or", "bm25"),
]
THRESH = 0.01


def boot_diff_ci(d: np.ndarray, n=10000, seed=0):
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(n, len(d)))
    m = d[idx].mean(1)
    return float(d.mean()), float(np.quantile(m, .025)), float(np.quantile(m, .975))


def main():
    root = config.home() / "results"
    rows, means = [], {}
    for ds, run in RUNS.items():
        per = defaultdict(dict)
        for r in csv.DictReader(open(root / ds / run / "per_query.csv", encoding="utf-8")):
            per[r["run"]][r["qid"]] = float(r["ndcg@10"])
        for name, v in per.items():
            vals = np.array(list(v.values()))
            means[(ds, name)] = (vals.mean(), *metrics.bootstrap_ci(vals, n_boot=10000)[1:], len(vals))
        for a, b in COMPARISONS:
            if a not in per or b not in per:
                continue
            q = sorted(set(per[a]) & set(per[b]))
            x, y = np.array([per[a][k] for k in q]), np.array([per[b][k] for k in q])
            mean, lo, hi = boot_diff_ci(x - y)
            rows.append({"dataset": ds, "a": a, "b": b, "n": len(q), "diff": mean, "lo": lo, "hi": hi,
                         "p": metrics.paired_bootstrap_p(x, y), "dz": metrics.cohens_d_paired(x, y)})
    for r, adj in zip(rows, metrics.holm([r["p"] for r in rows])):
        r["p_holm"] = adj
    out = ["# BEIR baselines: nDCG@10 with 95% CIs and paired comparisons", "",
           "Runs (commit 35fff4e, nomic-embed-text plain, full corpora, test queries): " +
           ", ".join(f"{d} `{r}`" for d, r in RUNS.items()), "",
           "| run | " + " | ".join(RUNS) + " |", "|---|" + "---|" * len(RUNS)]
    for name in ["bm25", "dense_plain", "rrf_bm25_plain", "convex_cv_bm25_plain", "pg_rank", "pg_or"]:
        cells = []
        for ds in RUNS:
            m = means.get((ds, name))
            cells.append(f"{m[0]:.3f} [{m[1]:.3f}, {m[2]:.3f}]" if m else "—")
        out.append(f"| {name} | " + " | ".join(cells) + " |")
    out += ["", f"Paired differences (A − B), 95% query-bootstrap CI, Holm over {len(rows)} tests, "
                f"'matters' = |diff| ≥ {THRESH}:", "",
            "| dataset | A | B | n | diff [95% CI] | p Holm | d_z | significant | matters |",
            "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['dataset']} | {r['a']} | {r['b']} | {r['n']} | {r['diff']:+.4f} [{r['lo']:+.4f}, {r['hi']:+.4f}] | "
                   f"{r['p_holm']:.4f} | {r['dz']:+.2f} | {'yes' if r['p_holm'] < 0.05 else 'no'} | "
                   f"{'yes' if abs(r['diff']) >= THRESH else 'no'} |")
    dest = config.subdir("results", "beir_analysis")
    (dest / "beir_stats.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    with open(dest / "beir_comparisons.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"Saved to {dest}")


if __name__ == "__main__":
    main()

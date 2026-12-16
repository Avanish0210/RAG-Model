"""Headroom analysis from a results folder's per_query.csv.

How much could ANY per-query choice between two retrievers gain? (an upper bound for adaptive fusion)

    python -m ragbench.oracle <results_dir> [--a dense_plain] [--b bm25] [--fused convex_bm25_plain]
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np

from . import metrics


def load(path: Path, metric: str = "ndcg@10") -> dict[str, dict[str, float]]:
    runs: dict[str, dict[str, float]] = {}
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            runs.setdefault(row["run"], {})[row["qid"]] = float(row[metric])
    return runs


def analyse(runs, a: str, b: str, fused: str | None = None, eps: float = 1e-9) -> dict:
    qids = sorted(runs[a])
    x = np.array([runs[a][q] for q in qids])
    y = np.array([runs[b][q] for q in qids])
    oracle = np.maximum(x, y)
    res = {
        "n_queries": len(qids), a: float(x.mean()), b: float(y.mean()), "oracle_choice": float(oracle.mean()),
        "a_wins": int((x > y + eps).sum()), "b_wins": int((y > x + eps).sum()), "ties": int((abs(x - y) <= eps).sum()),
        "both_zero": int(((x <= eps) & (y <= eps)).sum()),
        "corr": float(np.corrcoef(x, y)[0, 1]) if x.std() > 0 and y.std() > 0 else float("nan"),
    }
    if fused:
        f = np.array([runs[fused][q] for q in qids])
        res[fused] = float(f.mean())
        res["headroom_over_fused"] = float(oracle.mean() - f.mean())
        res["fused_below_oracle_pct"] = float(100 * (oracle.mean() - f.mean()) / oracle.mean()) if oracle.mean() else 0.0
        res["fused_beats_oracle_queries"] = int((f > oracle + eps).sum())   # fusion can exceed a pure choice
    res["headroom_over_best_single"] = float(oracle.mean() - max(x.mean(), y.mean()))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results_dir", type=Path)
    ap.add_argument("--a", default="dense_plain")
    ap.add_argument("--b", default="bm25")
    ap.add_argument("--fused", default="convex_bm25_plain")
    args = ap.parse_args(argv)
    runs = load(args.results_dir / "per_query.csv")
    r = analyse(runs, args.a, args.b, args.fused if args.fused in runs else None)
    lines = [f"# Oracle headroom: {args.a} vs {args.b} (nDCG@10, {r['n_queries']} queries)", "",
             f"- {args.a}: {r[args.a]:.4f}   {args.b}: {r[args.b]:.4f}",
             f"- per-query oracle choice (best of the two): {r['oracle_choice']:.4f}  "
             f"(+{r['headroom_over_best_single']:.4f} over the best single retriever)",
             f"- {args.a} wins on {r['a_wins']} queries, {args.b} on {r['b_wins']}, ties {r['ties']} "
             f"(both zero on {r['both_zero']}); per-query correlation {r['corr']:.2f}"]
    if args.fused in runs:
        lines += [f"- {args.fused}: {r[args.fused]:.4f}; oracle headroom over it: +{r['headroom_over_fused']:.4f} "
                  f"({r['fused_below_oracle_pct']:.1f}% of the oracle); fusion beats the oracle on "
                  f"{r['fused_beats_oracle_queries']} queries"]
    lines += ["", "Oracle = upper bound for choosing one retriever per query using knowledge of the answers; "
                  "a real router will reach only part of it."]
    out = "\n".join(lines)
    (args.results_dir / "oracle.md").write_text(out + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()

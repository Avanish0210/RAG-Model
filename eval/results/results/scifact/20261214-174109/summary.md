# scifact (test), 300 queries, 5183 docs

| run | nDCG@10 [95% CI] | Recall@10 | Recall@100 | MRR@10 |
|---|---|---|---|---|
| bm25 | 0.6791 [0.6352, 0.7221] | 0.8078 | 0.9127 | 0.6431 |
| pg_or | 0.3201 [0.2794, 0.3622] | 0.4944 | 0.7529 | 0.2684 |
| pg_and | 0.0703 [0.0433, 0.1001] | 0.0694 | 0.0694 | 0.0733 |
| dense_plain | 0.7021 [0.6577, 0.7432] | 0.8455 | 0.9417 | 0.6612 |
| rrf_bm25_plain | 0.7338 [0.6914, 0.7735] | 0.8566 | 0.9550 | 0.7017 |
| rrf_pgor_plain | 0.5905 [0.5430, 0.6376] | 0.7272 | 0.9500 | 0.5564 |
| convex_bm25_plain | 0.7450 [0.7031, 0.7847] | 0.8729 | 0.9517 | 0.7102 |
| dense_nomic_prefix | 0.7028 [0.6596, 0.7442] | 0.8436 | 0.9283 | 0.6662 |
| rrf_bm25_nomic_prefix | 0.7337 [0.6906, 0.7739] | 0.8554 | 0.9550 | 0.7029 |
| rrf_pgor_nomic_prefix | 0.5968 [0.5489, 0.6437] | 0.7314 | 0.9450 | 0.5631 |
| convex_bm25_nomic_prefix | 0.7339 [0.6923, 0.7739] | 0.8646 | 0.9483 | 0.6977 |

Paired tests on nDCG@10 (Holm-adjusted):

| A | B | diff | d | p boot (Holm) | p Wilcoxon (Holm) |
|---|---|---|---|---|---|
| dense_plain | bm25 | +0.0230 | +0.08 | 0.7264 | 0.7319 |
| rrf_bm25_plain | dense_plain | +0.0317 | +0.14 | 0.0952 | 0.0580 |
| rrf_bm25_plain | bm25 | +0.0547 | +0.26 | 0.0020 | 0.0000 |
| convex_bm25_plain | dense_plain | +0.0429 | +0.20 | 0.0050 | 0.0068 |
| convex_bm25_plain | bm25 | +0.0659 | +0.33 | 0.0020 | 0.0000 |
| convex_bm25_plain | rrf_bm25_plain | +0.0112 | +0.10 | 0.5249 | 0.5001 |
| rrf_pgor_plain | dense_plain | -0.1117 | -0.36 | 0.0020 | 0.0000 |
| rrf_pgor_plain | pg_or | +0.2703 | +0.92 | 0.0020 | 0.0000 |
| dense_nomic_prefix | bm25 | +0.0237 | +0.08 | 0.7264 | 0.5001 |
| rrf_bm25_nomic_prefix | dense_nomic_prefix | +0.0309 | +0.15 | 0.0872 | 0.0524 |
| rrf_bm25_nomic_prefix | bm25 | +0.0546 | +0.26 | 0.0020 | 0.0000 |
| convex_bm25_nomic_prefix | dense_nomic_prefix | +0.0311 | +0.16 | 0.0540 | 0.0681 |
| convex_bm25_nomic_prefix | bm25 | +0.0548 | +0.28 | 0.0020 | 0.0000 |
| convex_bm25_nomic_prefix | rrf_bm25_nomic_prefix | +0.0002 | +0.00 | 1.0000 | 1.0000 |
| rrf_pgor_nomic_prefix | dense_nomic_prefix | -0.1060 | -0.38 | 0.0020 | 0.0000 |
| rrf_pgor_nomic_prefix | pg_or | +0.2767 | +0.89 | 0.0020 | 0.0000 |
| dense_nomic_prefix | dense_plain | +0.0006 | +0.00 | 1.0000 | 1.0000 |
| rrf_bm25_nomic_prefix | rrf_bm25_plain | -0.0002 | -0.00 | 1.0000 | 1.0000 |
| pg_or | bm25 | -0.3590 | -0.93 | 0.0020 | 0.0000 |
| pg_or | pg_and | +0.2498 | +0.62 | 0.0020 | 0.0000 |

Convex-fusion alpha (tuned on train): {'plain': 0.5, 'nomic_prefix': 0.5}

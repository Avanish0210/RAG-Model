# scidocs (test), 1000 queries, 25657 docs

| run | nDCG@10 [95% CI] | Recall@10 | Recall@100 | MRR@10 |
|---|---|---|---|---|
| bm25 | 0.1565 [0.1438, 0.1695] | 0.1636 | 0.3630 | 0.2730 |
| dense_plain | 0.2002 [0.1862, 0.2142] | 0.2107 | 0.4392 | 0.3403 |
| rrf_bm25_plain | 0.1941 [0.1806, 0.2084] | 0.2019 | 0.4409 | 0.3357 |
| convex_bm25_plain | 0.1969 [0.1833, 0.2110] | 0.2044 | 0.4405 | 0.3415 |

Paired tests on nDCG@10 (Holm-adjusted):

| A | B | diff | d | p boot (Holm) | p Wilcoxon (Holm) |
|---|---|---|---|---|---|
| dense_plain | bm25 | +0.0437 | +0.27 | 0.0006 | 0.0000 |
| rrf_bm25_plain | dense_plain | -0.0060 | -0.05 | 0.2379 | 0.4375 |
| rrf_bm25_plain | bm25 | +0.0376 | +0.39 | 0.0006 | 0.0000 |
| convex_bm25_plain | dense_plain | -0.0032 | -0.03 | 0.3448 | 0.4375 |
| convex_bm25_plain | bm25 | +0.0404 | +0.41 | 0.0006 | 0.0000 |
| convex_bm25_plain | rrf_bm25_plain | +0.0028 | +0.06 | 0.2379 | 0.1630 |

Convex-fusion alpha (tuned on None): {'plain': 0.5}

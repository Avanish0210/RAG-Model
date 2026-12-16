# arguana (test), 1401 queries, 8674 docs

| run | nDCG@10 [95% CI] | Recall@10 | Recall@100 | MRR@10 |
|---|---|---|---|---|
| bm25 | 0.3631 [0.3509, 0.3754] | 0.7545 | 0.9665 | 0.2395 |
| dense_plain | 0.3959 [0.3844, 0.4077] | 0.8101 | 0.9893 | 0.2643 |
| rrf_bm25_plain | 0.4002 [0.3887, 0.4117] | 0.8144 | 0.9900 | 0.2681 |
| convex_bm25_plain | 0.4079 [0.3964, 0.4195] | 0.8244 | 0.9907 | 0.2748 |

Paired tests on nDCG@10 (Holm-adjusted):

| A | B | diff | d | p boot (Holm) | p Wilcoxon (Holm) |
|---|---|---|---|---|---|
| dense_plain | bm25 | +0.0328 | +0.16 | 0.0006 | 0.0000 |
| rrf_bm25_plain | dense_plain | +0.0043 | +0.03 | 0.2226 | 0.0582 |
| rrf_bm25_plain | bm25 | +0.0371 | +0.29 | 0.0006 | 0.0000 |
| convex_bm25_plain | dense_plain | +0.0120 | +0.12 | 0.0006 | 0.0000 |
| convex_bm25_plain | bm25 | +0.0448 | +0.28 | 0.0006 | 0.0000 |
| convex_bm25_plain | rrf_bm25_plain | +0.0077 | +0.09 | 0.0014 | 0.0028 |

Convex-fusion alpha (tuned on None): {'plain': 0.5}

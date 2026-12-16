# scifact (test), 300 queries, 5183 docs

| run | nDCG@10 [95% CI] | Recall@10 | Recall@100 | MRR@10 |
|---|---|---|---|---|
| bm25 | 0.6791 [0.6352, 0.7221] | 0.8078 | 0.9127 | 0.6431 |
| dense_plain | 0.7021 [0.6577, 0.7432] | 0.8455 | 0.9417 | 0.6612 |
| rrf_bm25_plain | 0.7338 [0.6914, 0.7735] | 0.8566 | 0.9550 | 0.7017 |
| convex_bm25_plain | 0.7450 [0.7031, 0.7847] | 0.8729 | 0.9517 | 0.7102 |
| rerank_cross-encoder_ms-marco-MiniLM-L-6-v2_plain | 0.6945 [0.6505, 0.7368] | 0.8256 | 0.9550 | 0.6619 |

Paired tests on nDCG@10 (Holm-adjusted):

| A | B | diff | d | p boot (Holm) | p Wilcoxon (Holm) |
|---|---|---|---|---|---|
| dense_plain | bm25 | +0.0230 | +0.08 | 0.3628 | 0.3660 |
| rrf_bm25_plain | dense_plain | +0.0317 | +0.14 | 0.0544 | 0.0332 |
| rrf_bm25_plain | bm25 | +0.0547 | +0.26 | 0.0008 | 0.0000 |
| convex_bm25_plain | dense_plain | +0.0429 | +0.20 | 0.0030 | 0.0041 |
| convex_bm25_plain | bm25 | +0.0659 | +0.33 | 0.0008 | 0.0000 |
| convex_bm25_plain | rrf_bm25_plain | +0.0112 | +0.10 | 0.2625 | 0.2501 |
| rerank_cross-encoder_ms-marco-MiniLM-L-6-v2_plain | rrf_bm25_plain | -0.0394 | -0.17 | 0.0200 | 0.0332 |
| rerank_cross-encoder_ms-marco-MiniLM-L-6-v2_plain | dense_plain | -0.0077 | -0.03 | 0.5818 | 0.5605 |

Convex-fusion alpha (tuned on train): {'plain': 0.5}

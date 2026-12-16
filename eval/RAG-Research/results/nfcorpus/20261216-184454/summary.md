# nfcorpus (test), 323 queries, 3633 docs

| run | nDCG@10 [95% CI] | Recall@10 | Recall@100 | MRR@10 |
|---|---|---|---|---|
| bm25 | 0.3187 [0.2832, 0.3537] | 0.1446 | 0.2469 | 0.5245 |
| bm25_nostem | 0.3053 [0.2708, 0.3399] | 0.1435 | 0.2346 | 0.5147 |
| dense_plain | 0.3416 [0.3070, 0.3768] | 0.1694 | 0.3041 | 0.5363 |
| rrf_bm25_plain | 0.3560 [0.3211, 0.3904] | 0.1732 | 0.3162 | 0.5708 |
| convex_bm25_plain | 0.3590 [0.3238, 0.3943] | 0.1714 | 0.3134 | 0.5789 |

Paired tests on nDCG@10 (Holm-adjusted):

| A | B | diff | d | p boot (Holm) | p Wilcoxon (Holm) |
|---|---|---|---|---|---|
| dense_plain | bm25 | +0.0228 | +0.13 | 0.0669 | 0.0679 |
| rrf_bm25_plain | dense_plain | +0.0144 | +0.12 | 0.0669 | 0.0627 |
| rrf_bm25_plain | bm25 | +0.0373 | +0.34 | 0.0007 | 0.0000 |
| convex_bm25_plain | dense_plain | +0.0175 | +0.16 | 0.0280 | 0.0154 |
| convex_bm25_plain | bm25 | +0.0403 | +0.36 | 0.0007 | 0.0000 |
| convex_bm25_plain | rrf_bm25_plain | +0.0030 | +0.06 | 0.2817 | 0.2698 |
| bm25_nostem | bm25 | -0.0135 | -0.15 | 0.0280 | 0.0977 |

Convex-fusion alpha (tuned on train): {'plain': 0.5}

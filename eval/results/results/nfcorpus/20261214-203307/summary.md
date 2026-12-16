# nfcorpus (test), 323 queries, 3633 docs

| run | nDCG@10 [95% CI] | Recall@10 | Recall@100 | MRR@10 |
|---|---|---|---|---|
| bm25 | 0.3187 [0.2832, 0.3537] | 0.1446 | 0.2469 | 0.5245 |
| pg_or | 0.2371 [0.2054, 0.2687] | 0.1244 | 0.2224 | 0.3795 |
| pg_and | 0.2061 [0.1732, 0.2391] | 0.0897 | 0.1019 | 0.3556 |
| dense_plain | 0.3416 [0.3070, 0.3768] | 0.1694 | 0.3041 | 0.5363 |
| rrf_bm25_plain | 0.3560 [0.3211, 0.3904] | 0.1732 | 0.3162 | 0.5708 |
| rrf_pgor_plain | 0.3300 [0.2946, 0.3654] | 0.1606 | 0.3079 | 0.5335 |
| convex_bm25_plain | 0.3590 [0.3238, 0.3943] | 0.1714 | 0.3134 | 0.5789 |
| dense_nomic_prefix | 0.3479 [0.3127, 0.3842] | 0.1723 | 0.2975 | 0.5340 |
| rrf_bm25_nomic_prefix | 0.3578 [0.3225, 0.3933] | 0.1728 | 0.3100 | 0.5682 |
| rrf_pgor_nomic_prefix | 0.3262 [0.2917, 0.3605] | 0.1621 | 0.2994 | 0.5244 |
| convex_bm25_nomic_prefix | 0.3623 [0.3267, 0.3984] | 0.1729 | 0.3068 | 0.5723 |

Paired tests on nDCG@10 (Holm-adjusted):

| A | B | diff | d | p boot (Holm) | p Wilcoxon (Holm) |
|---|---|---|---|---|---|
| dense_plain | bm25 | +0.0228 | +0.13 | 0.1784 | 0.1809 |
| rrf_bm25_plain | dense_plain | +0.0144 | +0.12 | 0.1939 | 0.1411 |
| rrf_bm25_plain | bm25 | +0.0373 | +0.34 | 0.0020 | 0.0000 |
| convex_bm25_plain | dense_plain | +0.0175 | +0.16 | 0.0530 | 0.0339 |
| convex_bm25_plain | bm25 | +0.0403 | +0.36 | 0.0020 | 0.0000 |
| convex_bm25_plain | rrf_bm25_plain | +0.0030 | +0.06 | 0.7127 | 0.8095 |
| rrf_pgor_plain | dense_plain | -0.0116 | -0.09 | 0.7127 | 0.6962 |
| rrf_pgor_plain | pg_or | +0.0928 | +0.59 | 0.0020 | 0.0000 |
| dense_nomic_prefix | bm25 | +0.0291 | +0.17 | 0.0312 | 0.0475 |
| rrf_bm25_nomic_prefix | dense_nomic_prefix | +0.0099 | +0.09 | 0.7127 | 0.2662 |
| rrf_bm25_nomic_prefix | bm25 | +0.0390 | +0.35 | 0.0020 | 0.0000 |
| convex_bm25_nomic_prefix | dense_nomic_prefix | +0.0144 | +0.16 | 0.0462 | 0.0222 |
| convex_bm25_nomic_prefix | bm25 | +0.0435 | +0.33 | 0.0020 | 0.0000 |
| convex_bm25_nomic_prefix | rrf_bm25_nomic_prefix | +0.0045 | +0.08 | 0.7127 | 0.6962 |
| rrf_pgor_nomic_prefix | dense_nomic_prefix | -0.0217 | -0.16 | 0.0530 | 0.1929 |
| rrf_pgor_nomic_prefix | pg_or | +0.0891 | +0.59 | 0.0020 | 0.0000 |
| dense_nomic_prefix | dense_plain | +0.0063 | +0.07 | 0.7127 | 0.8095 |
| rrf_bm25_nomic_prefix | rrf_bm25_plain | +0.0018 | +0.03 | 0.7127 | 0.8095 |
| pg_or | bm25 | -0.0816 | -0.43 | 0.0020 | 0.0000 |
| pg_or | pg_and | +0.0310 | +0.17 | 0.0336 | 0.0048 |

Convex-fusion alpha (tuned on train): {'plain': 0.5, 'nomic_prefix': 0.6}

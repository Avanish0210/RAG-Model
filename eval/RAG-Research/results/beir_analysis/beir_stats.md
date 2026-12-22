# BEIR baselines: nDCG@10 with 95% CIs and paired comparisons

Runs (commit 35fff4e, nomic-embed-text plain, full corpora, test queries): scifact `20261217-030027`, nfcorpus `20261217-031251`, arguana `20261217-033257`, scidocs `20261217-034109`

| run | scifact | nfcorpus | arguana | scidocs |
|---|---|---|---|---|
| bm25 | 0.679 [0.635, 0.722] | 0.319 [0.284, 0.354] | 0.363 [0.351, 0.375] | 0.156 [0.144, 0.170] |
| dense_plain | 0.702 [0.659, 0.744] | 0.342 [0.307, 0.376] | 0.396 [0.384, 0.408] | 0.200 [0.186, 0.214] |
| rrf_bm25_plain | 0.734 [0.692, 0.774] | 0.356 [0.321, 0.390] | 0.400 [0.389, 0.412] | 0.194 [0.181, 0.208] |
| convex_cv_bm25_plain | 0.742 [0.701, 0.782] | 0.360 [0.326, 0.396] | 0.407 [0.396, 0.419] | 0.205 [0.191, 0.219] |
| pg_rank | 0.598 [0.550, 0.645] | 0.304 [0.270, 0.339] | 0.249 [0.236, 0.263] | 0.123 [0.112, 0.134] |
| pg_or | 0.320 [0.279, 0.362] | 0.237 [0.206, 0.269] | 0.073 [0.064, 0.081] | 0.029 [0.024, 0.034] |

Paired differences (A − B), 95% query-bootstrap CI, Holm over 32 tests, 'matters' = |diff| ≥ 0.01:

| dataset | A | B | n | diff [95% CI] | p Holm | d_z | significant | matters |
|---|---|---|---|---|---|---|---|---|
| scifact | dense_plain | bm25 | 300 | +0.0230 [-0.0114, +0.0564] | 0.6407 | +0.08 | no | yes |
| scifact | rrf_bm25_plain | bm25 | 300 | +0.0547 [+0.0315, +0.0781] | 0.0032 | +0.26 | yes | yes |
| scifact | rrf_bm25_plain | dense_plain | 300 | +0.0317 [+0.0065, +0.0569] | 0.1224 | +0.14 | no | yes |
| scifact | convex_cv_bm25_plain | bm25 | 300 | +0.0629 [+0.0398, +0.0863] | 0.0032 | +0.30 | yes | yes |
| scifact | convex_cv_bm25_plain | dense_plain | 300 | +0.0398 [+0.0174, +0.0623] | 0.0091 | +0.20 | yes | yes |
| scifact | convex_cv_bm25_plain | rrf_bm25_plain | 300 | +0.0081 [-0.0030, +0.0198] | 0.6407 | +0.08 | no | no |
| scifact | pg_rank | bm25 | 300 | -0.0814 [-0.1104, -0.0541] | 0.0032 | -0.33 | yes | yes |
| scifact | pg_or | bm25 | 300 | -0.3590 [-0.4030, -0.3163] | 0.0032 | -0.93 | yes | yes |
| nfcorpus | dense_plain | bm25 | 323 | +0.0228 [+0.0035, +0.0425] | 0.1712 | +0.13 | no | yes |
| nfcorpus | rrf_bm25_plain | bm25 | 323 | +0.0373 [+0.0257, +0.0496] | 0.0032 | +0.34 | yes | yes |
| nfcorpus | rrf_bm25_plain | dense_plain | 323 | +0.0144 [+0.0016, +0.0275] | 0.1712 | +0.12 | no | yes |
| nfcorpus | convex_cv_bm25_plain | bm25 | 323 | +0.0415 [+0.0272, +0.0566] | 0.0032 | +0.31 | yes | yes |
| nfcorpus | convex_cv_bm25_plain | dense_plain | 323 | +0.0187 [+0.0090, +0.0289] | 0.0091 | +0.21 | yes | yes |
| nfcorpus | convex_cv_bm25_plain | rrf_bm25_plain | 323 | +0.0042 [-0.0024, +0.0109] | 0.6407 | +0.07 | no | no |
| nfcorpus | pg_rank | bm25 | 323 | -0.0149 [-0.0273, -0.0020] | 0.1712 | -0.13 | no | yes |
| nfcorpus | pg_or | bm25 | 323 | -0.0816 [-0.1023, -0.0613] | 0.0032 | -0.43 | yes | yes |
| arguana | dense_plain | bm25 | 1401 | +0.0328 [+0.0222, +0.0435] | 0.0032 | +0.16 | yes | yes |
| arguana | rrf_bm25_plain | bm25 | 1401 | +0.0371 [+0.0305, +0.0439] | 0.0032 | +0.29 | yes | yes |
| arguana | rrf_bm25_plain | dense_plain | 1401 | +0.0043 [-0.0027, +0.0112] | 0.6407 | +0.03 | no | no |
| arguana | convex_cv_bm25_plain | bm25 | 1401 | +0.0442 [+0.0359, +0.0528] | 0.0032 | +0.28 | yes | yes |
| arguana | convex_cv_bm25_plain | dense_plain | 1401 | +0.0114 [+0.0063, +0.0166] | 0.0032 | +0.12 | yes | yes |
| arguana | convex_cv_bm25_plain | rrf_bm25_plain | 1401 | +0.0071 [+0.0025, +0.0116] | 0.0220 | +0.08 | yes | no |
| arguana | pg_rank | bm25 | 1401 | -0.1139 [-0.1271, -0.1004] | 0.0032 | -0.44 | yes | yes |
| arguana | pg_or | bm25 | 1401 | -0.2905 [-0.3031, -0.2781] | 0.0032 | -1.22 | yes | yes |
| scidocs | dense_plain | bm25 | 1000 | +0.0437 [+0.0338, +0.0534] | 0.0032 | +0.27 | yes | yes |
| scidocs | rrf_bm25_plain | bm25 | 1000 | +0.0376 [+0.0316, +0.0436] | 0.0032 | +0.39 | yes | yes |
| scidocs | rrf_bm25_plain | dense_plain | 1000 | -0.0060 [-0.0133, +0.0011] | 0.5119 | -0.05 | no | no |
| scidocs | convex_cv_bm25_plain | bm25 | 1000 | +0.0483 [+0.0397, +0.0570] | 0.0032 | +0.35 | yes | yes |
| scidocs | convex_cv_bm25_plain | dense_plain | 1000 | +0.0046 [+0.0013, +0.0081] | 0.0720 | +0.08 | no | no |
| scidocs | convex_cv_bm25_plain | rrf_bm25_plain | 1000 | +0.0107 [+0.0052, +0.0163] | 0.0032 | +0.12 | yes | yes |
| scidocs | pg_rank | bm25 | 1000 | -0.0336 [-0.0408, -0.0263] | 0.0032 | -0.29 | yes | yes |
| scidocs | pg_or | bm25 | 1000 | -0.1279 [-0.1397, -0.1164] | 0.0032 | -0.68 | yes | yes |

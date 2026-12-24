# Reranker check (E21)

## Setup check against BEIR Table 2 (nDCG@10)

| dataset | our BM25 | BEIR BM25 | our BM25 + MiniLM (top-100) | BEIR BM25+CE | diff |
|---|---|---|---|---|---|
| scifact | 0.679 | 0.665 | 0.688 | 0.688 | +0.000 |
| nfcorpus | 0.319 | 0.325 | 0.351 | 0.350 | +0.001 |
| arguana | 0.363 | 0.315 | 0.312 | 0.311 | +0.001 |
| scidocs | 0.156 | 0.158 | 0.165 | 0.166 | -0.001 |

## Rerankers against tuned convex fusion (Holm over 24 tests)

| dataset | run | nDCG@10 | convex_cv | diff [95% CI] | p Holm | d_z | significant | matters |
|---|---|---|---|---|---|---|---|---|
| scifact | rerank_BAAI_bge-reranker-base_bm25_plain | 0.712 | 0.742 | -0.0299 [-0.0552, -0.0047] | 0.1344 | -0.13 | no | yes |
| scifact | rerank_BAAI_bge-reranker-base_convex_cv_plain | 0.716 | 0.742 | -0.0263 [-0.0523, -0.0010] | 0.1800 | -0.12 | no | yes |
| scifact | rerank_BAAI_bge-reranker-base_plain | 0.714 | 0.742 | -0.0278 [-0.0538, -0.0021] | 0.1790 | -0.12 | no | yes |
| scifact | rerank_cross-encoder_ms-marco-MiniLM-L-6-v2_bm25_plain | 0.688 | 0.742 | -0.0539 [-0.0804, -0.0289] | 0.0024 | -0.24 | yes | yes |
| scifact | rerank_cross-encoder_ms-marco-MiniLM-L-6-v2_convex_cv_plain | 0.690 | 0.742 | -0.0522 [-0.0794, -0.0258] | 0.0024 | -0.22 | yes | yes |
| scifact | rerank_cross-encoder_ms-marco-MiniLM-L-6-v2_plain | 0.687 | 0.742 | -0.0552 [-0.0824, -0.0285] | 0.0024 | -0.23 | yes | yes |
| nfcorpus | rerank_BAAI_bge-reranker-base_bm25_plain | 0.316 | 0.360 | -0.0443 [-0.0610, -0.0280] | 0.0024 | -0.29 | yes | yes |
| nfcorpus | rerank_BAAI_bge-reranker-base_convex_cv_plain | 0.310 | 0.360 | -0.0499 [-0.0682, -0.0322] | 0.0024 | -0.30 | yes | yes |
| nfcorpus | rerank_BAAI_bge-reranker-base_plain | 0.315 | 0.360 | -0.0454 [-0.0639, -0.0278] | 0.0024 | -0.27 | yes | yes |
| nfcorpus | rerank_cross-encoder_ms-marco-MiniLM-L-6-v2_bm25_plain | 0.351 | 0.360 | -0.0094 [-0.0215, +0.0027] | 0.3987 | -0.08 | no | no |
| nfcorpus | rerank_cross-encoder_ms-marco-MiniLM-L-6-v2_convex_cv_plain | 0.353 | 0.360 | -0.0071 [-0.0195, +0.0054] | 0.5503 | -0.06 | no | no |
| nfcorpus | rerank_cross-encoder_ms-marco-MiniLM-L-6-v2_plain | 0.354 | 0.360 | -0.0067 [-0.0189, +0.0056] | 0.5503 | -0.06 | no | no |
| arguana | rerank_BAAI_bge-reranker-base_bm25_plain | 0.201 | 0.407 | -0.2056 [-0.2211, -0.1900] | 0.0024 | -0.69 | yes | yes |
| arguana | rerank_BAAI_bge-reranker-base_convex_cv_plain | 0.188 | 0.407 | -0.2189 [-0.2346, -0.2030] | 0.0024 | -0.73 | yes | yes |
| arguana | rerank_BAAI_bge-reranker-base_plain | 0.189 | 0.407 | -0.2181 [-0.2339, -0.2025] | 0.0024 | -0.73 | yes | yes |
| arguana | rerank_cross-encoder_ms-marco-MiniLM-L-6-v2_bm25_plain | 0.312 | 0.407 | -0.0946 [-0.1068, -0.0824] | 0.0024 | -0.41 | yes | yes |
| arguana | rerank_cross-encoder_ms-marco-MiniLM-L-6-v2_convex_cv_plain | 0.308 | 0.407 | -0.0986 [-0.1109, -0.0864] | 0.0024 | -0.42 | yes | yes |
| arguana | rerank_cross-encoder_ms-marco-MiniLM-L-6-v2_plain | 0.308 | 0.407 | -0.0992 [-0.1115, -0.0868] | 0.0024 | -0.42 | yes | yes |
| scidocs | rerank_BAAI_bge-reranker-base_bm25_plain | 0.153 | 0.205 | -0.0514 [-0.0601, -0.0425] | 0.0024 | -0.36 | yes | yes |
| scidocs | rerank_BAAI_bge-reranker-base_convex_cv_plain | 0.158 | 0.205 | -0.0472 [-0.0559, -0.0383] | 0.0024 | -0.33 | yes | yes |
| scidocs | rerank_BAAI_bge-reranker-base_plain | 0.156 | 0.205 | -0.0487 [-0.0576, -0.0398] | 0.0024 | -0.34 | yes | yes |
| scidocs | rerank_cross-encoder_ms-marco-MiniLM-L-6-v2_bm25_plain | 0.165 | 0.205 | -0.0400 [-0.0482, -0.0320] | 0.0024 | -0.31 | yes | yes |
| scidocs | rerank_cross-encoder_ms-marco-MiniLM-L-6-v2_convex_cv_plain | 0.172 | 0.205 | -0.0327 [-0.0407, -0.0250] | 0.0024 | -0.26 | yes | yes |
| scidocs | rerank_cross-encoder_ms-marco-MiniLM-L-6-v2_plain | 0.169 | 0.205 | -0.0360 [-0.0440, -0.0282] | 0.0024 | -0.28 | yes | yes |

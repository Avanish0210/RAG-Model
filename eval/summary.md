# Retrieval benchmark follow-up

Date: 2026-12-16

## Status

| Requested work | Status |
|---|---|
| Existing SciFact/NFCorpus oracle analysis | Complete |
| Ollama GPU check | Complete: GPU use confirmed |
| PostgreSQL ranking ablations | Blocked: PostgreSQL password was not available in `PGPASSWORD` |
| BM25 no-stemming ablations | Complete, without PostgreSQL |
| CUDA cross-encoder reranker | Blocked: CUDA PyTorch installation failed with `MemoryError`; no reranker run |
| ArguAna plain baseline | Complete |
| SCIDOCS plain baseline | Complete |

The worktree was clean before these operations, so there were no pre-existing local changes to commit. The earlier result manifests still record `git_dirty: true` from their original runs.

## Existing result analysis

The oracle is an answer-aware upper bound for choosing dense or BM25 independently per query; it is not an achievable learned-router score.

| Dataset | Dense nDCG@10 | BM25 nDCG@10 | Per-query oracle | Gain over best single | Convex fusion | Oracle headroom over fusion |
|---|---:|---:|---:|---:|---:|---:|
| SciFact (300 queries) | 0.7021 | 0.6791 | 0.7769 | +0.0748 | 0.7450 | +0.0319 |
| NFCorpus (323 queries) | 0.3416 | 0.3187 | 0.3855 | +0.0440 | 0.3590 | +0.0265 |

SciFact: dense wins 75 queries, BM25 wins 59, 166 tie (30 are zero for both); per-query correlation is 0.69. NFCorpus: dense wins 126, BM25 wins 89, 108 tie (74 are zero for both); correlation is 0.84. The answer-aware oracle exceeds convex fusion on 21 SciFact and 57 NFCorpus queries.

- [SciFact oracle output](./results/results/scifact/20261214-174109/oracle.md)
- [NFCorpus oracle output](./results/results/nfcorpus/20261214-203307/oracle.md)

## Runtime and GPU check

`python -m ragbench.smoke` confirmed Ollama was reachable, `nomic-embed-text` returned 768-dimensional vectors, and Ollama reported `0.34 GB in VRAM of 0.34 GB` for the model. The NVIDIA GPU is an RTX 3050 Laptop GPU with 6 GB VRAM (driver 581.86; CUDA driver support 13.0). The optional PostgreSQL check failed because no password was supplied for `localhost:5433/rag_database`.

## No-stemming runs (without PostgreSQL)

Document embeddings were reused from the existing caches. The PostgreSQL `ts_rank`/normalization ablations could not run, so these results isolate only the BM25 stemming setting.

| Dataset | BM25 nDCG@10 | BM25 without stemming | Difference | Dense | RRF dense+BM25 | Convex fusion |
|---|---:|---:|---:|---:|---:|---:|
| SciFact | 0.6791 | 0.6625 | -0.0166 | 0.7021 | 0.7338 | 0.7450 |
| NFCorpus | 0.3187 | 0.3053 | -0.0135 | 0.3416 | 0.3560 | 0.3590 |

On NFCorpus, the no-stemming difference had Holm-adjusted bootstrap p=0.0280 and Wilcoxon p=0.0977. On SciFact, the corresponding adjusted p-values were 0.2508 and 0.3660. Thus removing BM25 stemming did not improve either dataset.

- [SciFact no-stemming run](./results/results/scifact/20261216-184007/summary.md)
- NFCorpus no-stemming run: `C:\Users\LENOVO\Desktop\RAG-Research\results\nfcorpus\20261216-184454\summary.md`

## Additional dataset: ArguAna

The plain variant completed with 8,674 documents and 1,401 test queries. Fusion alpha is 0.5 (untuned; this dataset has no train qrels).

| Run | nDCG@10 [95% CI] | Recall@10 | Recall@100 | MRR@10 |
|---|---:|---:|---:|---:|
| BM25 | 0.3631 [0.3509, 0.3754] | 0.7545 | 0.9665 | 0.2395 |
| Dense plain | 0.3959 [0.3844, 0.4077] | 0.8101 | 0.9893 | 0.2643 |
| RRF dense+BM25 | 0.4002 [0.3887, 0.4117] | 0.8144 | 0.9900 | 0.2681 |
| Convex fusion | 0.4079 [0.3964, 0.4195] | 0.8244 | 0.9907 | 0.2748 |

Paired Holm-adjusted bootstrap p for convex fusion vs dense is 0.0006; vs BM25 is 0.0006. RRF vs convex fusion is also significant (adjusted bootstrap p=0.0014).

- ArguAna output: `C:\Users\LENOVO\Desktop\RAG-Research\results\arguana\20261216-210637\summary.md`

## Additional dataset: SCIDOCS

The plain variant completed with 25,657 documents and 1,000 test queries. Fusion alpha is 0.5 (untuned; this dataset has no train qrels).

| Run | nDCG@10 [95% CI] | Recall@10 | Recall@100 | MRR@10 |
|---|---:|---:|---:|---:|
| BM25 | 0.1565 [0.1438, 0.1695] | 0.1636 | 0.3630 | 0.2730 |
| Dense plain | 0.2002 [0.1862, 0.2142] | 0.2107 | 0.4392 | 0.3403 |
| RRF dense+BM25 | 0.1941 [0.1806, 0.2084] | 0.2019 | 0.4409 | 0.3357 |
| Convex fusion | 0.1969 [0.1833, 0.2110] | 0.2044 | 0.4405 | 0.3415 |

Dense outperformed BM25 (Holm-adjusted bootstrap p=0.0006). Convex fusion did not significantly outperform dense (adjusted bootstrap p=0.3448); RRF did not significantly outperform dense (p=0.2379).

- SCIDOCS output: `C:\Users\LENOVO\Desktop\RAG-Research\results\scidocs\20261216-230037\summary.md`

## Reranker and additional datasets

The official CUDA PyTorch 2.11.0+cu128 wheel for Python 3.13 was downloaded and its size and SHA-256 verified. Pip failed while unpacking the 2.75 GB wheel with `MemoryError`; a `uv` retry terminated abnormally, after which Windows reported that the paging file was too small. `sentence-transformers` was not installed and the cross-encoder was not evaluated. The virtual environment's `torch` package is incomplete and currently fails to import.

The user reports configuring PostgreSQL credentials, but they are not visible to this VS Code process: `PGPASSWORD` is absent from process, user, and machine environment, and the smoke check reports `fe_sendauth: no password supplied`. These PostgreSQL ablations were not run.

## To finish

1. Make the PostgreSQL password available to the VS Code process launching the commands (for example, set `$env:PGPASSWORD` in the same PowerShell session that invokes the commands; do not put the password in this report), then rerun:
   ```powershell
   python -m ragbench.run_baselines --dataset scifact --variants plain --with-pg --pg-ablation --bm25-nostem
   python -m ragbench.run_baselines --dataset nfcorpus --variants plain --with-pg --pg-ablation --bm25-nostem
   ```
2. Restore Windows paging-file headroom, repair the incomplete `eval/.venv` torch installation, install `sentence-transformers`, verify `torch.cuda.is_available()`, then run:
   ```powershell
   python -m ragbench.run_baselines --dataset scifact --variants plain --rerank cross-encoder/ms-marco-MiniLM-L-6-v2 --rerank-depth 50
   ```
3. Optionally add PostgreSQL to the ArguAna/SCIDOCS runs after credentials are available if PG baselines are also desired.

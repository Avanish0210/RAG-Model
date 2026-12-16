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
| ArguAna and SCIDOCS | Not run: the machine reported that its paging file was too small after the install failure |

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

## Reranker and additional datasets

The official CUDA PyTorch 2.11.0+cu128 wheel for Python 3.13 was downloaded and its size and SHA-256 verified. Pip failed while unpacking the 2.75 GB wheel with `MemoryError`; `sentence-transformers` was not installed and the cross-encoder was not evaluated. A `torch` package directory is present in the virtual environment, but the failed install may have left it incomplete; verify it before retrying.

ArguAna and SCIDOCS runs were not started. Windows reported `The paging file is too small for this operation` while checking resources after the PyTorch install failure. No dataset results should be inferred for these runs.

## To finish

1. Restore memory headroom (close heavy applications and/or increase the Windows paging file); verify the `eval/.venv` torch installation state.
2. Set `PGPASSWORD` locally in the environment used to launch the benchmark; do not put the password in this report.
3. Rerun the PostgreSQL ablations:
   ```powershell
   python -m ragbench.run_baselines --dataset scifact --variants plain --with-pg --pg-ablation --bm25-nostem
   python -m ragbench.run_baselines --dataset nfcorpus --variants plain --with-pg --pg-ablation --bm25-nostem
   ```
4. Install a CUDA-enabled PyTorch build and `sentence-transformers`, verify `torch.cuda.is_available()`, then run:
   ```powershell
   python -m ragbench.run_baselines --dataset scifact --variants plain --rerank cross-encoder/ms-marco-MiniLM-L-6-v2 --rerank-depth 50
   ```
5. Run the ArguAna and SCIDOCS commands in [eval/README.md](./README.md), adding PostgreSQL only after the credentials are available. Append their results here.

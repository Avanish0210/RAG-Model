# Retrieval benchmark follow-up

Initial checks: 2026-12-16; remaining runs completed: 2026-12-17

## Status

| Requested work | Status |
|---|---|
| Existing SciFact/NFCorpus oracle analysis | Complete |
| Ollama GPU check | Complete: GPU use confirmed |
| PostgreSQL ranking ablations | Complete |
| BM25 no-stemming ablations | Complete |
| Cross-encoder reranker | Complete on CPU; CUDA inference on the RTX 3050 failed with out-of-memory errors |
| ArguAna plain baseline | Complete |
| SCIDOCS plain baseline | Complete |
| Week 4 PostgreSQL baselines | Complete for SciFact, NFCorpus, ArguAna, and SCIDOCS |
| Full evaluation tests | 37 passed, including PostgreSQL tests |
| Lifecycle build and evaluation | Complete |

The worktree was clean before these operations, so there were no pre-existing local changes to commit. The earlier result manifests still record `git_dirty: true` from their original runs.

## Week 4 PostgreSQL baselines

Runs use the canonical `eval/RAG-Research` data root, cached embeddings, PostgreSQL, and five-fold cross-validated alpha. ArguAna and SCIDOCS have no train split; their CV-alpha rows use out-of-fold evaluation on their test-query pool, not train-set tuning.

| Dataset | BM25 | Dense | `pg_rank` | RRF BM25 | RRF `pg_rank` | Convex BM25 | CV-alpha BM25 |
|---|---:|---:|---:|---:|---:|---:|---:|
| SciFact | 0.6791 | 0.7021 | 0.5977 | 0.7338 | 0.6983 | 0.7450 | 0.7420 |
| NFCorpus | 0.3187 | 0.3416 | 0.3039 | 0.3560 | 0.3487 | 0.3590 | 0.3602 |
| ArguAna | 0.3631 | 0.3959 | 0.2492 | 0.4002 | 0.3532 | 0.4079 | 0.4073 |
| SCIDOCS | 0.1565 | 0.2002 | 0.1229 | 0.1941 | 0.1764 | 0.1969 | 0.2048 |

Values are nDCG@10. `pg_rank` improves substantially over the default PostgreSQL OR leg, but remains below BM25 on all four datasets. CV-alpha is close to the train-tuned convex result on SciFact/NFCorpus; on test-only ArguAna/SCIDOCS it gives out-of-fold scores of 0.4073/0.2048.

| Dataset | Results |
|---|---|
| SciFact | [summary](./RAG-Research/results/scifact/20261217-030027/summary.md) · [manifest](./RAG-Research/results/scifact/20261217-030027/manifest.json) |
| NFCorpus | [summary](./RAG-Research/results/nfcorpus/20261217-031251/summary.md) · [manifest](./RAG-Research/results/nfcorpus/20261217-031251/manifest.json) |
| ArguAna | [summary](./RAG-Research/results/arguana/20261217-033257/summary.md) · [manifest](./RAG-Research/results/arguana/20261217-033257/manifest.json) |
| SCIDOCS | [summary](./RAG-Research/results/scidocs/20261217-034109/summary.md) · [manifest](./RAG-Research/results/scidocs/20261217-034109/manifest.json) |

The manifests record `git_dirty: true` because the lifecycle title list was still being prepared when these runs were launched.

## Lifecycle benchmark

The lifecycle build completed with 179 titles, 36,205 documents, 1,032 queries, and 8 snapshots per requested date range where available. Several listed titles had sparse or zero snapshots. Generated queries were inspected: they are not consistently sensible cloze questions. The built-in generator appears to remove values/number-like spans and may leave blank sentence fragments (for example “the ... are ...”, partial election facts, or prose with missing nouns and values). They should therefore be treated as a weak, heuristic cloze/fragment benchmark rather than natural-language questions.

The all-scope run shows stale versions crowding the top 10 and recency decay strongly improving changed-query Latest@1:

| Method / scope | Changed nDCG@10 | Latest@1 | StaleAbove | StaleRate@10 |
|---|---:|---:|---:|---:|
| BM25 / all | 0.225 | 0.605 | 0.302 | 0.236 |
| Dense / all | 0.196 | 0.432 | 0.401 | 0.233 |
| Convex + recency / all | 0.266 | 0.907 | 0.012 | 0.222 |
| BM25 / active | 0.274 | 0.975 | 0.000 | 0.001 |
| Convex + recency / active | 0.271 | 0.951 | 0.000 | 0.001 |

Recency reduced `StaleAbove` in the all scope from 0.302 for BM25 / 0.401 for dense to 0.012 for convex+recency, but the tuned convex+recency result is sensitive to the heuristic query quality and may overfit the lifecycle split. This supports further investigation of a recency-aware contribution, but not yet a final paper claim. The builder records `SOURCES.json` and Wikipedia attribution metadata.

- [Lifecycle summary](./RAG-Research/results/lifecycle-v0/20261217-155154/lifecycle_summary.md)
- [Lifecycle manifest](./RAG-Research/results/lifecycle-v0/20261217-155154/manifest.json)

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

`python -m ragbench.smoke` confirmed Ollama was reachable, `nomic-embed-text` returned 768-dimensional vectors, and Ollama reported `0.34 GB in VRAM of 0.34 GB` for the model. The NVIDIA GPU is an RTX 3050 Laptop GPU with 6 GB VRAM (driver 581.86; CUDA driver support 13.0). PostgreSQL connectivity and pgvector were verified after configuring the local password file.

## Initial no-stemming runs (without PostgreSQL)

Document embeddings were reused from the existing caches. These initial runs isolated the BM25 stemming setting; PostgreSQL variants were measured separately below.

| Dataset | BM25 nDCG@10 | BM25 without stemming | Difference | Dense | RRF dense+BM25 | Convex fusion |
|---|---:|---:|---:|---:|---:|---:|
| SciFact | 0.6791 | 0.6625 | -0.0166 | 0.7021 | 0.7338 | 0.7450 |
| NFCorpus | 0.3187 | 0.3053 | -0.0135 | 0.3416 | 0.3560 | 0.3590 |

On NFCorpus, the no-stemming difference had Holm-adjusted bootstrap p=0.0280 and Wilcoxon p=0.0977. On SciFact, the corresponding adjusted p-values were 0.2508 and 0.3660. Thus removing BM25 stemming did not improve either dataset.

- [SciFact no-stemming run](./results/results/scifact/20261216-184007/summary.md)
- NFCorpus no-stemming run: `C:\Users\LENOVO\Desktop\RAG-Research\results\nfcorpus\20261216-184454\summary.md`

## PostgreSQL ranking ablations

Both runs used the existing embeddings and added `--with-pg --pg-ablation --bm25-nostem`. `ts_rank` substantially improved over the default `ts_rank_cd` in both datasets, but it did not beat BM25 on SciFact. On NFCorpus, the best PostgreSQL variant was close to BM25, with no statistically significant difference in the paired tests.

| Dataset | Default `ts_rank_cd` | Best `ts_rank_cd` variant | Best `ts_rank` variant | BM25 | BM25 no stem |
|---|---:|---:|---:|---:|---:|
| SciFact | 0.3201 | norm 2: 0.4019 | norm 1: 0.5977 | 0.6791 | 0.6625 |
| NFCorpus | 0.2371 | norm 1: 0.2451 | norm 1: 0.3039 | 0.3187 | 0.3053 |

On SciFact, best `ts_rank` (norm 1) remained 0.0814 below BM25 (Holm-adjusted bootstrap p=0.0023). On NFCorpus, best `ts_rank` (norm 1) was 0.0149 below BM25; that difference was not significant (adjusted bootstrap p=0.1498, Wilcoxon p=0.0598). Removing BM25 stemming did not help either dataset.

- SciFact PostgreSQL ablation: `C:\Users\LENOVO\OneDrive\Documents\RAG Models\standardRag\eval\results\results\scifact\20261217-001028\summary.md`
- NFCorpus PostgreSQL ablation: `C:\Users\LENOVO\Desktop\RAG-Research\results\nfcorpus\20261217-001509\summary.md`

PostgreSQL and pgvector connectivity were confirmed using the local `%APPDATA%\postgresql\pgpass.conf` file; the password was not exposed in command output or this report.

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

## Cross-encoder reranker

Installed CUDA-enabled PyTorch 2.11.0+cu128 and `sentence-transformers` 6.3.0. PyTorch detects the NVIDIA GeForce RTX 3050 6GB GPU. However, cross-encoder inference on CUDA failed with CUDA out-of-memory errors even for batch size 1 and short inputs. The complete baseline was therefore run on CPU with batch size 4 and rerank depth 50; the dataset embeddings were reused.

| Run | nDCG@10 [95% CI] | Recall@10 | Recall@100 | MRR@10 |
|---|---:|---:|---:|---:|
| Rerank cross-encoder/ms-marco-MiniLM-L-6-v2 (CPU) | 0.6945 [0.6505, 0.7368] | 0.8256 | 0.9550 | 0.6619 |

Compared with RRF dense+BM25, reranking was lower by 0.0394 nDCG@10 (Holm-adjusted bootstrap p=0.0200; Wilcoxon p=0.0332). It did not differ significantly from dense alone (difference -0.0077; adjusted bootstrap p=0.5818, Wilcoxon p=0.5605). This CPU result is a baseline only and does not establish GPU performance.

- SciFact reranker output: [summary](./results/results/scifact/20261217-012522/summary.md), [manifest](./results/results/scifact/20261217-012522/manifest.json)

The runner now accepts `--rerank-batch-size` and `--rerank-device` to accommodate constrained hardware; defaults remain batch size 16 and automatic device selection.

## Remaining optional follow-up

The requested runs and CPU reranker baseline are complete. If GPU reranker numbers are required, diagnose the CUDA inference OOM on this Windows/RTX 3050 setup and rerun the SciFact command with `--rerank-device cuda` after it is resolved. PostgreSQL can optionally be added to ArguAna/SCIDOCS if those comparisons are desired.

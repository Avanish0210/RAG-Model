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
| Full evaluation tests | 37 passed on 2026-12-17 incl. PostgreSQL; 2026-12-21: 33 passed, 7 PostgreSQL tests skipped (DB not running) |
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

### Re-run after the nDCG scope fix (2026-12-21)

The 2026-12-17 nDCG@10 values were wrong (they averaged in every query of the other splits as zero, so n was 586/446 instead of 162/109). **Do not cite them.** Latest@1, StaleAbove and StaleRate@10 were unaffected and are identical in the re-run. Tuning was also unaffected (the dilution was a constant). The fix is verified by a hand-computed known-answer test and an independent ranx cross-check with foreign-split qrels (`tests/test_lifecycle.py`).

Test split: 271 queries (162 changed, 109 stable) from **39 articles** (changed) / 28 (stable); hyper-parameters tuned on 636 train queries (split by article). CIs: 95% cluster bootstrap over articles (10k resamples), because queries of one article are not independent.

| Method / scope | Changed nDCG@10 | Latest@1 | StaleAbove | Stable nDCG@10 |
|---|---:|---:|---:|---:|
| BM25 / all | 0.813 [0.773, 0.854] | 0.605 [0.530, 0.684] | 0.302 [0.239, 0.365] | 0.984 |
| Dense / all | 0.708 [0.659, 0.758] | 0.432 [0.354, 0.516] | 0.401 [0.331, 0.470] | 0.959 |
| Convex (alpha 0.1) / all | 0.813 [0.769, 0.857] | 0.568 [0.475, 0.665] | 0.327 [0.248, 0.406] | 0.984 |
| Convex + recency / all | 0.963 [0.940, 0.982] | 0.907 [0.852, 0.956] | 0.012 [0.000, 0.032] | 0.976 |
| BM25 / active | 0.990 [0.980, 0.998] | 0.975 [0.951, 0.994] | 0.000 | 0.991 |
| Dense / active | 0.948 [0.919, 0.974] | 0.889 [0.828, 0.943] | 0.000 | 0.968 |
| Convex + recency / active | 0.981 [0.963, 0.995] | 0.951 [0.903, 0.987] | 0.000 | 0.977 |

Paired tests (cluster sign-flip permutation over articles, Holm over 7 comparisons):

| Comparison | Metric | Diff [95% CI] | p (Holm) |
|---|---|---|---|
| Convex+recency vs convex, all scope | Latest@1 | +0.340 [+0.247, +0.432] | 0.0007 |
| BM25 active vs convex+recency all | Latest@1 | +0.068 [+0.025, +0.122] | 0.028 |
| BM25 active vs dense active | Latest@1 | +0.086 [+0.041, +0.136] | 0.011 |
| Convex+recency vs convex, active scope | changed nDCG@10 | -0.009 [-0.025, +0.000] | 0.99 |
| Convex+recency vs convex, all scope | stable nDCG@10 | -0.008 [-0.018, +0.000] | 0.78 |

Reading:
- Without deactivation, stale wordings outrank the latest in 30-40% of changed queries; recency decay fixes most of that. With deactivation (what the app does), BM25 is better still, and recency adds nothing (slightly negative, not significant).
- **The benchmark is too easy and lexically biased.** Active-scope nDCG@10 is 0.99 and stable nDCG@10 is 0.98: a ceiling, so no method can show a gain. The cloze queries copy the gold sentence: in 50.3% of changed queries the gold covers the query's tokens strictly better than any stale version (median token coverage 1.00 gold vs 0.98 stale). That favours BM25 (tuned convex alpha 0.1 = 90% BM25) and inflates all-scope Latest@1.
- Spot checks show noisy "changed" labels: parser artefacts (italic words dropped), misaligned passages, and rewordings without a fact change.
- Conclusion: v0 supports only "naive re-ingestion causes stale crowding; deactivation or recency removes it". It cannot answer whether anything beats BM25 among active documents. Queries are being rebuilt (see `docs/research_log.md`).

- [Lifecycle summary (re-run)](./RAG-Research/results/lifecycle-v0/20261221-104411/lifecycle_summary.md) · [clustered stats](./RAG-Research/results/lifecycle-v0/20261221-104411/stats_clustered.md) · [manifest](./RAG-Research/results/lifecycle-v0/20261221-104411/manifest.json)
- Superseded: [2026-12-17 run](./RAG-Research/results/lifecycle-v0/20261217-155154/lifecycle_summary.md) (nDCG@10 column invalid)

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

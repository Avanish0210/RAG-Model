# Experiments brief: what we ran, what we found, where the files are

Written 2026-12-25 15:00 IST. Paper: *Tenant Filtering in pgvector 1.0* (authors Avanish Pratap Singh and Dr. S. Devaraju, VIT Bhopal University). The full record of each experiment, with its pre-registration, is in `docs/research_log.md` (entries E1-E36). This brief summarises them in plain words and points to the files.

## 1. Where everything is stored

All paths are inside the project folder `C:\Users\LENOVO\OneDrive\Documents\RAG Models\standardRag`.

| What | Main copy | Backup copy | Size |
|---|---|---|---|
| Results of every run (per-query CSVs, manifests, summaries, analyses) | `eval/RAG-Research/results/` | `research-backup/results/` | 618 MB |
| Run logs and status files | `eval/RAG-Research/logs/` | `research-backup/logs/` | 0.5 MB |
| Datasets (BEIR collections, lifecycle-v0, lifecycle-v1, hand-check sheets) | `eval/RAG-Research/datasets/` | `research-backup/datasets/` | 649 MB |
| Embedding caches (so nothing has to be re-embedded) | `eval/RAG-Research/cache/` | `research-backup/cache/` | 3.8 GB |
| Code (`eval/ragbench`), research log, paper, figures | git repository, branch `research/lifecycle-rerun-2026-12-21` | `research-backup/standardRag-all-branches.bundle` (all commits, refreshed 2026-12-25 14:45) | 64 MB |
| Paper draft | `docs/paper/paper_draft.md`, `paper_draft.html` (figures built in), figures in `docs/paper/figures/` | git bundle | |
| Release package (what would go to Zenodo) | `release-staging/` (rebuilt 2026-12-25, scan found nothing) | rebuilt from the above at any time | 272 MB |
| Original project brief and the AI-filled hand-check files | `research-backup/inputs/`, `eval/RAG-Research/datasets/lifecycle-v1/handcheck/ai_precheck_returned_2026-12-24/` | both places | |

**Check done on 2026-12-25 at 14:45.** Every file in the main results, logs, datasets and cache folders was compared with the backup by name and size. Four result files and 14 log files from today were missing from the backup; they were copied, and now all 362 result files, 100 logs, 47 dataset files and 1,813 cache files match. Every run folder named in the research log or the paper exists. Each run writes to its own time-stamped folder, so no run has overwritten another.

## 2. The experiments

### A. Baselines on four BEIR collections (supporting study)

| Exp. | What | Result | Files |
|---|---|---|---|
| Baselines (final runs 17 Dec, commit 35fff4e) | BM25, dense (nomic-embed-text), RRF and tuned convex fusion on SciFact, NFCorpus, ArguAna, SCIDOCS | Our BM25 matches published BEIR numbers. Tuned convex fusion beats the best single retriever on 3 of 4 collections (+0.011 to +0.040 nDCG@10); RRF never does after Holm correction. The app's default PostgreSQL full-text ranking is far below BM25 (−0.08 to −0.36). | `results/{scifact,nfcorpus,arguana,scidocs}/2026121*-03*` |
| E13 | Confidence intervals and paired tests for those tables | As above, with 95% CIs and Holm correction over 32 tests | `results/beir_analysis/beir_stats.md` |
| E21, E27 | Do off-the-shelf rerankers help? (MiniLM-L6, bge-reranker-base) | Our setup matches BEIR's reranker numbers within 0.001, so it is not a bug. Neither reranker beats tuned fusion (−0.007 to −0.21). Negative result. | `results/*/20261224-*`, `20261225-0*`; `results/rerank_analysis/rerank_stats.md` |

### B. Document versions (lifecycle; supporting, demoted)

| Exp. | What | Result | Files |
|---|---|---|---|
| E1 | Re-run of the lifecycle study after fixing an nDCG bug | Without deactivating old versions, a stale version outranks the current one for 30-40% of changed queries; soft deactivation beats recency decay. The benchmark is at ceiling and partly leaky, so this became a supporting finding (D6). | `results/lifecycle-v0/20261221-104411` |
| E17, E18, E22 | Rebuild the question set (lifecycle-v1) with an LLM, then check it | 499 of 1,032 items passed automatic filters, but an AI pre-check passed only 59 of 100 (target 85%), and stricter filters left only 16 changed test items. Not used; lifecycle stays demoted (D14). | `datasets/lifecycle-v1/` (incl. `handcheck/`) |
| E20, E26 | Re-embedding only changed chunks when a document is re-uploaded | With the app's 800-token chunker, reusing identical chunks saves only 8%; paragraph chunks save 67%. Reusing near-identical chunks costs ≤0.005 nDCG. The chunker matters more than the reuse rule. | `results/reembed/20261224-222742` |

### C. Main study: tenant filtering in pgvector 1.0 (C3)

Setup: seven BEIR collections pooled into 795,048 documents, split into 200 tenants with skewed (Zipf) sizes; PostgreSQL 17.12 with pgvector 1.0.0 in Docker on one laptop. Strategies: exact scan, shared HNSW index (with and without the 1.0 iterative scan), the planner's own choice, per-tenant partitions, per-tenant partial indexes, half-precision exact scan.

| Exp. | What | Result | Run folders (`results/c3/`) |
|---|---|---|---|
| E2, E3 | Design, pre-registration, smoke tests at small scale | Pipeline checked; client timing found unreliable on Windows/Docker, so latency is measured inside the server (D10). Not reportable. | `20261221-130430`, `20261221-132209`; `results/c3_smoke/` |
| E6-E9 | Tuning on separate tuning queries (seed 0) | Partition index threshold τ = 1,000 documents chosen by the pre-declared rule. Not reportable. | `20261222-035732`, `-043212`, `-050759` |
| E11 | Main result, 4 runs, nomic | Forced onto a shared index, the 1.0 default gives tenants under 0.1% only 0.63 recall@10, at 11.5× exact's latency. The planner avoids that for the smallest tenants but loses recall for 0.1-1% tenants. nDCG falls much less than recall (−0.020 vs −0.369). Partitions give recall ≥0.98 below 10% at p95 ≤4.6 ms. | `20261222-093508`, `-155430`, `-203219`, `20261223-010358`; `results/c3_analysis/report/` |
| E12, E15, E16 | Robustness: second embedder (snowflake-arctic), partial indexes, half-precision scan, tenants = datasets | Every main finding holds with the second embedder (smallest tenants 0.56 recall; nDCG harm larger, −0.067). Partial indexes match partitions on recall. Half-precision exact keeps recall 1.0 and is 3-6× faster than exact. | nomic `20261223-073736`, `-094350`, `-121759`, `-144340`, `-193702`; arctic `20261223-214133`, `-233918`, `20261224-020715`, `-042424`, `-055914`; `results/c3_analysis/{robustness,nomic_supp,arctic_zipf,*_dataset}/` |
| E19, E24 | Does a better-built HNSW graph change the findings? | It raises partition recall for the second embedder by about 0.04, but the smallest tenants' loss is unchanged: it is structural. | `20261224-133019`, `-145008`, `-175946`, `-190535`, `-201403` |
| E23, E25, E29 | A size-based rule (exact → half-precision → partitions), fitted on earlier runs and tested on two new held-out runs | The rule serves 94-99% of tenants within 50 ms with full recall; the pre-registered 95% target was missed in one run (falsified). It does not beat partitions-for-all or a published fixed ladder. The planner default serves only 79-86%. | `20261225-071301`, `20261225-084310`; `results/decision_rule/decision_rule.md`; Figure 3 |
| E28, E30 | Concurrent load: 1-16 clients, with and without inserts | Rankings hold at 16 clients (44/44 pairs). Partial indexes reach about half the throughput of partitions. | `results/c3_load/20261225-084906`; `load_stats.md` |
| E31, E32, E33 | Effect of inserts, repeated in random order | A flaw was found: the first write runs inserted copies of the query vectors. Those write results are withdrawn. Corrected run: 50 inserts/s slow partitions and partial indexes by ≤2% and shared-table strategies by 3-13%. | `results/c3_load/20261225-095715` (flawed, kept for the record), `20261225-104650` (corrected) |
| E34 | Recall counting only each tenant's own queries | The smallest tenants get 0.74 (nomic) and 0.66 (arctic) instead of 0.63 and 0.56. The loss is overstated by about 0.1 but stays large. | `results/c3_analysis/own_tenant.md` |
| E35, E36 | A tuned server (3 GB buffers, 64 MB work_mem) | No finding changes. The smallest tenants recover only when both the memory budget and the scan-tuple cap are raised. The tuned planner uses the shared index more often for 0.1-1% tenants. | `20261225-143723`; `results/c3_analysis/tuned_memory.md` |

## 3. What is missing, failed or superseded (nothing was deleted to hide a result)

- **E6:** the first tuning run failed at the index build (Docker shared-memory limit). It wrote no results; its log is `logs/c3_tune_0.failed_shm.log`.
- **E10:** final run 2 was killed by something outside Python after 6 of 13 strategies. Partial runs write no results by design; the log is `logs/c3_final_1.killed_1135.log`. The run was redone from scratch (`20261222-155430`).
- **E20:** a 2-article smoke test of the re-embedding code was deleted before the real run, as stated in the log. It was never a result.
- **E26:** the first two re-embedding attempts crashed. One partial folder remains (`results/reembed/20261224-201936`, cost only) and is superseded by `20261224-222742`.
- **Superseded but kept:** the lifecycle run of 17 Dec (`results/lifecycle-v0/20261217-155154`) has the nDCG bug and is invalid (D4). Early BEIR runs from 14-16 Dec used older code; the paper uses the 17 Dec runs. The flawed write runs (E30 write cells, E31) are withdrawn but kept.
- **Analysis summaries** (for example `robustness.md`, `decision_rule.md`) are rebuilt in place by their scripts from the per-query data; earlier versions are in git history.
- **The AI-filled hand-check files** returned on 24 Dec had only been in the chat. They are now saved in the project folder (see section 1). They are AI output, not human annotation.
- **The database** (container `AIClinic`, schema `c3`) holds only the tables of the last run. It is rebuilt for each run and is not a result; everything needed is in the per-query files.
- **Not stored here on purpose:** the downloaded models (Ollama and Hugging Face caches in the user's home folder). They can be downloaded again by name and version (recorded in each manifest).

## 4. Still to decide or do

- Code licence (not added, as asked). Archive on Zenodo when the authors decide to publish; nothing is uploaded yet.
- Novelty search again on 4 January 2027; submission planned for early March 2027.

# Research log

Working paper: *Fresh, Isolated, and Fused: retrieval over evolving multi-tenant document collections in a local RAG stack* (benchmark + empirical study; no new algorithm claimed).
Venues: IEEE Access / PeerJ CS (IP&M only if C3 and C4 give non-obvious findings). Submission target: early March 2027. Novelty search is due again on 2027-01-04.

Contents: [Decision list](#decision-list) · [Claims to evidence](#claims-to-evidence) · [Reviewer's hit list](#reviewers-hit-list) · [Entries](#entries) (newest first)

Environment for all entries unless stated: Windows 11 laptop (i5-13450HX, 16 threads, 23.7 GB RAM, RTX 3050 6 GB); Python 3.13 venv in `eval/.venv`; Ollama 0.40.23 with `nomic-embed-text:latest` (digest 0a109f42…); Postgres 17.12 + pgvector 1.0.0 in Docker (`pgvector/pgvector:pg17@sha256:5b07d56d…`; container limit 16 CPUs and 11.5 GB RAM; shared_buffers 128 MB, work_mem 4 MB). Seeds are fixed in code (bootstrap seed 0; tenant-split seeds named per run). Results live in `eval/RAG-Research/results/<dataset>/<timestamp>/` with a `manifest.json`. That folder is git-ignored: only small summaries are force-added.

---

## Decision list

| # | Date | Decision | Why | Status |
|---|---|---|---|---|
| D1 | 2026-12-13 | Drop trend forecasting; keep the retrieval question | Forecasting is a different problem | Final |
| D2 | 2026-12-13 | Position as benchmark + empirical study + guidelines. Never claim a new fusion algorithm, "secure", or "production-grade" | Claim discipline | Final |
| D3 | 2026-12-15 | Baselines use exact brute-force dense kNN. pgvector/HNSW is used only in the C3 study | No ANN error in the baselines | Final |
| D4 | 2026-12-21 | The old lifecycle nDCG@10 values are invalid. Use the 2026-12-21 re-run | Scope bug, confirmed fixed by known-answer + ranx tests (E1) | Final |
| D5 | 2026-12-21 | All lifecycle CIs and tests are clustered by article | 162 test queries come from only 39 articles | Final |
| D6 | 2026-12-21 | Lifecycle becomes a supporting finding; C3 is the main study (**confirmed by the user 2026-12-23**) | v0 is at ceiling and lexically leaky (E1). HoH/FRESCO cover the benchmark idea | Final |
| D7 | 2026-12-21 | C3 tenants are synthetic: pooled BEIR corpora split into Zipf-sized tenants, with each query's relevant docs kept in its tenant | No real tenant data. Keeps the qrels valid | Adopted (E2) |
| D8 | 2026-12-21 | C3 runs on pgvector 1.0.0, pinned by image digest. 1.0 turned on HNSW iterative scan by default (`strict_order`) | The default behaviour is what users get. Record it exactly | Adopted |
| D14 | 2026-12-24 | Lifecycle rebuild demoted: no human check; v0 results with caveats plus a negative finding on revision-based questions (E22) | AI pre-check 59/100; stricter filters leave 16 changed test items | Final (reversible) |
| D13 | 2026-12-23 | Second embedder snowflake-arctic-embed 33m with settings copied from nomic (no re-tuning); add partial-index, halfvec (expl.) and dataset-as-tenant arms; lifecycle demoted to a supporting section (D6 confirmed by the user) | A robustness check must not be re-tuned to look good; the arms answer known reviewer objections (R5, partial indexes, Singhal 2026) | Final |
| D12 | 2026-12-22 | Final runs: 2 timing reps and 10 probes per tenant (pre-registered: 3 and 20) | 30 h vs 14 h of laptop time; the comparisons are unchanged, only precision drops | Final |
| D11 | 2026-12-22 | HNSW builds are serial (no parallel maintenance workers) | Docker's default 64 MB /dev/shm cannot hold the parallel build's shared segment; changing the container was not approved | Final unless the container is recreated |
| D10 | 2026-12-21 | C3 latency = server Planning + Execution Time (EXPLAIN ANALYZE, TIMING OFF), not client wall time | The Windows/WSL Docker port relay adds a flat ~44 ms to any request over a few KB (E3) | Final |
| D9 | 2026-12-21 | C3 at two scales: S = 43k pooled BEIR docs (cached) for the pipeline and known-answer checks; L = about 0.8M docs for the reported results | 43k is too small for ANN behaviour to matter. Embedding throughput is 36 docs/s at batch 256, so L needs about 4-6 h of GPU time | Approved by Avanish 2026-12-21 (downloads + GPU time); embedding running |

## Claims to evidence

Status: ✅ supported · ⚠️ partly / fragile · ❌ unsupported or refuted · ⏳ not yet tested.

| # | Claim (draft wording) | Evidence | Status |
|---|---|---|---|
| K1 | Our BM25 matches published BEIR numbers | Week 2 SciFact/NFCorpus runs vs the BEIR paper table (citation to verify) | ✅ |
| K2 | CV-tuned convex fusion beats the best single retriever (dense) on SciFact (+0.040 [+0.017, +0.062]), NFCorpus (+0.019 [+0.009, +0.029]) and ArguAna (+0.011 [+0.006, +0.017]); on SCIDOCS the gain is +0.005, which is negligible and not significant. RRF never beats dense significantly after Holm | `results/beir_analysis/beir_stats.md` (paired query bootstrap, Holm over 32 tests) | ✅ one embedder |
| K3 | The app's default PostgreSQL FTS (OR + ts_rank_cd) is far below BM25 (−0.08 to −0.36 nDCG@10). ts_rank with length normalisation closes 61-82% of that gap but stays significantly below BM25 on 3 of 4 datasets | `results/beir_analysis/beir_stats.md` | ✅ |
| K4 | Oracle per-query routing beats tuned convex fusion by only about 0.03 nDCG@10 | Oracle analysis, SciFact/NFCorpus | ✅ (an upper bound, not a method) |
| K5 | Without deactivation, stale versions outrank the current one in 30-40% of changed queries | lifecycle-v0 re-run: StaleAbove BM25 0.302 [0.239, 0.365], dense 0.401 [0.331, 0.470] | ⚠️ cloze queries, noisy labels |
| K6 | Soft-deactivation beats recency decay; recency adds nothing on top of deactivation | Latest@1 +0.068 [+0.025, +0.122], Holm p=0.028; recency in active scope −0.009 (n.s.) | ⚠️ same caveat |
| K7 | Learned lifecycle-aware fusion beats tuned baselines among active documents | — | ⏳ untestable on v0 (ceiling) |
| K8 | Tenant filtering on a forced shared HNSW loses recall for small tenants with both embedders. pgvector 1.0's default iterative scan recovers only part of it: 0.63 / 0.84 (nomic) and 0.56 / 0.72 (arctic) for tenants under 0.1% / 0.1-1%, at 11.5× / 30.7× exact's median latency for the smallest. The planner's own choice is exact for the smallest tenants but loses recall for 0.1-1% tenants (−0.027 nomic, −0.117 arctic). Per-tenant partitions are the fastest (p95 ≤ 4.6 ms) with recall ≥ 0.98 (nomic) / ≥ 0.92 (arctic) below 10% | E11, E16, `results/c3_analysis/{report,arctic_zipf}/analysis.md` | ✅ two embedders, one machine |
| K9 | With the app's 800-token chunker, exact-hash reuse saves only 8% of embeddings; paragraph chunks save 67%. Near-duplicate reuse at θ 0.9 costs ≤ 0.005 nDCG@10 | E20, E26 | ✅ (one corpus, one embedder) |
| K10 | Off-the-shelf cross-encoders (MiniLM-L6, bge-reranker-base) do not beat tuned convex fusion on the four BEIR collections | Setup matches BEIR within 0.001 (E27); rerankers −0.007 to −0.22 vs convex | ✅ (negative; two models only) |
| K11 | The nDCG@10 drop under the 1.0 default is much smaller than the recall drop (nomic −0.020 vs −0.369; arctic −0.067 vs −0.442 for tenants under 0.1%); the size of the ranking harm depends on the embedder | E11, E16 | ✅ (do not call the harm negligible) |
| K12 | Partial per-tenant HNSW indexes match partitions on recall (within 0.01 everywhere, both models) at ≤ 1.5× their p95 where an index exists | E16, `robustness.md` H7 | ⚠️ H7 falsified on arctic <0.1% latency (0.94 vs 0.32 ms, no index used there) |
| K13 | A half-precision exact scan keeps recall 1.000 and cuts exact latency 3-6×; its p95 stays < 10 ms for tenants up to 1% and reaches 100 ms at about 40-55k documents on this laptop | E16 Q3 and crossover | ⚠️ exploratory arm (added after tuning) |
| K14 | On two held-out runs, size-aware choices and partitions-for-all serve 94-100% of tenants (recall ≥ 0.98, p95 ≤ B); the planner default serves 79-86%; a log-log fitted threshold rule does not beat Singhal's fixed ladder | E29, `decision_rule.md` | ✅ (H15 falsified; 2 runs, 1 embedder) |
| K15 | Strategy latency rankings hold up to 16 concurrent clients (44/44 pairs); 50 corpus-row inserts/s raise read p95 by ≤ 2% for partitions and partial indexes and 3-13% for strategies on the shared table; partial indexes saturate at about half the throughput of partitions | E30 (read-only cells), E33 | ✅ trickle writes only; one laptop; first write runs withdrawn (E32) |
| K16 | A tuned server (shared_buffers 3 GB, work_mem 64 MB, effective_cache_size 8 GB) changes no recall finding or latency ranking; the strict filter's small-tenant loss needs both a larger memory budget and a larger max_scan_tuples, and the tuned planner uses the shared index more often for 0.1-1% tenants | E36, `tuned_memory.md` | Supported (one seed, one model, exploratory) |

## Reviewer's hit list

| # | Likely objection | Our answer / the experiment that answers it | State |
|---|---|---|---|
| R1 | "The lifecycle benchmark duplicates HoH/FRESCO." | Lifecycle demoted to a supporting finding (D6). Cite them as lineage. Our angle is the local app with no version linkage + soft-deactivation | Open: needs related-work text |
| R2 | "Synthetic cloze queries favour BM25; labels are noisy." | Query rebuild with LLM + automatic filters + 100-item human check with kappa (plan in E1) | v1 failed an AI pre-check (59/100) and stricter filters leave 16 changed test items (E22); proposed: demote lifecycle, report as limitation |
| R3 | "Filtered ANN is already studied (Curator, arXiv 2602.11443, Filtered-DiskANN, ACORN)." | Our study is tenant-specific (Zipf sizes), on pgvector 1.0 defaults, and measures task quality (nDCG), not only ANN recall. Partial indexes and partitions are covered; 2602.11443 does not cover iterative scan, tenants, or partitions | Open: E2. **Add (2026-12-23):** Singhal 2026 (zenodo 10.5281/zenodo.24286318) compares shared HNSW, iterative scan, list partitioning and halfvec exact scan in pgvector 0.8.0 on synthetic vectors, recall only. Also Ushno 2026 (zenodo 10.5281/zenodo.24282172, abstract only), Lu et al. 2026 (PACMMOD, 10.1145/3802011) and HoneyBee (Zhong et al. 2026, PACMMOD, 10.1145/3786625). Our differences: real embeddings with relevance labels (nDCG), a Zipf mix of 200 tenants, pgvector 1.0, the planner's own choice, partial indexes, raised scan limits, and statistical tests |
| R4 | "43k documents is too small for ANN conclusions." | Scale L, about 0.8M docs (D9) | Needs approval |
| R5 | "Synthetic tenants are not real tenants." | Three Zipf exponents and 3 seeds. State as a limitation. Also report dataset-as-tenant (a natural domain split) | Planned |
| R6 | "One embedder (nomic) only." | Add a second embedder for the main tables | Open: needs a model download |
| R7 | "No significance testing on BEIR tables." | Add cluster/paired bootstrap + Holm to `run_baselines` outputs for all 4 datasets | Open |
| R8 | "Latency on a laptop in Docker is not reproducible." | Report medians and p95 over repeated warm runs, pin the image digest, publish the scripts, state the hardware | Planned in E2 |
| R9 | "Hash-diff re-embedding is standard practice (indexing APIs)." | Claim only the measurement: cost saved vs quality change under chunk-boundary shift | Open |
| R10 | "The reranker negative result is a setup bug." | Re-check against the published MiniLM result; try bge-reranker-base | Answered (E27): matches BEIR Table 2 within 0.001; bge-reranker-base also loses |

---

## Entries

### E55 and E56 — 2026-12-26 — plans, written before any run of either

Both were asked for by the review of version 5. State of knowledge when writing this: all E52 results are known, including server times per ef, so the E55 predictions are extrapolations from single-client times and not blind guesses. `calib_load choose` has been run (settings only). No load test and no recall with generated questions on the sites has been run, not even a small one. A small technical run of each program will follow this commit.

**E55, many users at once** (`ragbench.calib_load`). 130 web hosts, one table and HNSW index each, three models. pgbench inside the container, closed loop, 1, 8, 16 and 32 clients, 15 s per cell after 3 s warm-up, 3 repetitions in shuffled order. Every host equally likely, 50 evaluation queries per host. Arms: ef 40, ef 320, the one learned value for 0.95 and 0.98, borrowed queries for 0.95 and 0.98. The learned value is the one chosen most often over 5,000 random groups of 40 logged hosts; borrowed is one draw per host (seed 55). For arctic at 0.98 the learned value is 480, above 320, so a loss against 320 is expected there. shared_buffers stays at the default of 128 MB, as in all runs; data come from the operating system's cache. Summary per arm: median over repetitions; ratios over the six cases as geometric means.
- **H49:** at 16 clients the learned value serves at least 1.4 times the queries per second of ef 320 in the geometric mean over the six cases, and more than ef 320 in at least 5 of 6.
- **H50:** at 16 clients it serves at least 1.1 times the queries per second of borrowed queries in the geometric mean.
- **H51:** at 16 clients its 95th percentile latency is at most 0.75 times that of ef 320 in the geometric mean.

**E56, generated questions on Stack Exchange** (`ragbench.calib_segen`). The generator (doc2query, trained on MS MARCO) writes 200 questions per site from 200 random posts. Same split of the queries as E45 seed 1, new index builds, own folder. Scored once with `ragbench.transfer --dir calib_se_gen --draws 200`, 40 logged sites.
- **H52:** generated questions bring at least 95% of the new sites to the target on average over the six cases.
- **H53:** their share is lower than that of borrowed queries on average over the six cases.
- **H54:** they need less mean time than borrowed queries on average over the six cases.
If H52 fails, the paper says that the good result of generated questions on the hosts does not carry over.

### E55 and E56 — 2026-12-26 — results, scored once: all six predictions held

Runs: `calib_se_gen/20261226-182700, -184540, -185736`; `calib_load/` three runs (first 20261226-191930, then -194502, -201321). Small technical runs after the plan was committed: `calib_load_smoke/20261226-182100` (transaction counts were printed and seen), `calib_smoke/20261226-182520`. Data checks: 783,200 rows per generated run, no missing or duplicate rows, 89 sites with all five sources; 72 cells per load run, no failed transactions.

**E55** (`calib_load/summary.md`), geometric mean over six cases, 16 clients:
- **H49 held:** learned value 1.56 times the queries per second of ef 320 (0.81 to 2.69), higher in 5 of 6. The loss is arctic at 0.98 (learned value 480), as expected in the plan.
- **H50 held:** 1.16 times borrowed queries. **H51 held:** p95 0.54 times that of 320.
- 1 / 8 / 32 clients: 1.51 / 1.53 / 1.64 times 320. For nomic at 0.95 the learned value is 40, the default. Largest difference between repetitions 19%, median 4%. For 3 hosts (arctic, 0.98) borrowed queries chose the exact scan; the test used ef 640 for them.

**E56** (`transfer/se_gen.md`, extras in `transfer/generated.md`), 40 logged sites:
- **H52 held:** generated questions 99.2% [98.9, 99.5], worst case 98.4%. **H53 held:** borrowed 100%. **H54 held:** 1.20 against 3.31 ms, ratio 0.36 [0.28, 0.47].
- Learned value 96.5% at 0.97 ms, ef 320 99.3% at 1.63 ms. A second calculation with separate code gave 99.2% (worst 98.6%) and 1.20 ms.
- Descriptive, not predicted: larger half of the tenants 99.1% (sites) and 96.9% (hosts).

### E57 — 2026-12-26 — exploratory: the whole advice as one system; version 6.1

After the review of version 6, on existing runs only. `python -m ragbench.full_rule` -> `results/transfer/full_rule.md`: learned value for new tenants no larger than the largest of 40 random logged ones, generated questions for the others, 200 draws. Hosts 97.9% (worst case 97.4%), 0.87 ms, 12.7% of groups below 95%. Sites 97.1% (96.4%), 1.13 ms, 24.3% of groups below 95%. About 2.5% of the new tenants are larger than the logged ones.
Ten largest hosts, mean of six cases: generated 93.3%, borrowed 97.0%, ef 320 95.0%, learned 83.6%.
Version 6.1 restores two facts in the abstract (320 reaches 99.6% of the hosts; borrowed queries can fail for a very large tenant), adds ef 320 on the sites (99.3%, 1.63 ms) and the marco limits.

### E58 — 2026-12-27 — results: generated questions with 16 clients; paper version 7

Three runs with nothing else running (02:08 to 02:44). `python -m ragbench.calib_load_stats --gen` -> results/calib_load_gen/summary.md. Geometric means over the six cases, 16 clients. Repetitions differ by at most 8% (median 2%).
- **H55 held:** generated / ef 320 = 1.84 times the queries per second (1.18 to 2.52, higher in 6 of 6); p95 0.54 times.
- **H56 held:** generated / borrowed 1.36 (p95 0.68).
- **H57 held:** generated / learned value 1.17 (p95 1.02).
- Learned value / ef 320: 1.58, slower for arctic at 0.98 (0.84). E55 gave 1.56.
- Reach with the settings of this one draw: generated 93.8% (arctic 0.98) to 100% of the hosts, ef 320 97.7% to 100%.

**Paper version 7** (docs/paper/ieee_v7): new title, own section on generated questions (two generators, three corpora), new load test and Fig. 6, 43 predictions of which 6 failed. The table of predictions became a paragraph in Section IX; the full list is in predictions.md.

### E60 — 2026-12-27 — results: generated questions on the constructed tenants

`python -m ragbench.calib_bgen stats` -> results/transfer/bgen.md. 12 runs (3 models, 4 layouts), 95 scored pairs, all policies on the same builds and draws.
- **H62 held:** first generator 97.8% [95.8, 99.4] on average, worst case 96.4%, at least 95% in 6 of 6 cases.
- **H63 held:** second generator 98.0% [96.3, 99.3], worst case 96.5%, 6 of 6.
- **H64 failed, and by a lot:** we predicted at most 0.8 times the mean time of borrowed queries; it is 1.90 times [1.54, 2.29] (4.08 against 2.15 ms), slower in every one of the six cases. The second generator: 1.69 times [1.38, 1.92].
- **H65 held:** arctic 97.5% against 23.2% for stored vectors.
- **H66 held:** pairs above 30,000 documents 96.2%, others 98.2%. Borrowed queries: 90.2% and 99.0%.
- Against ef 320 (98.8%, 2.70 ms) generated questions take 1.51 times the time [0.94, 2.21]. So on this corpus they have no advantage over the fixed value.
- At ef 40 the generated questions report a lower recall than borrowed ones for arctic and nomic (0.891 against 0.907, 0.972 against 0.977) and the same for marco. On the hosts and sites it was the other way round. Here a borrowed query is as much or as little on topic as an own one, because the tenants are random mixes. This is an explanation after the fact.
- Consequence for the paper: the claim that generated questions cost less search time than borrowed ones holds for tenants with a topic of their own (hosts, sites), not for random mixes, and must be limited to that everywhere.

### E59 — 2026-12-27 — results: a second question generator

`python -m ragbench.calib_gen2 stats` -> results/transfer/gen2.md. All 43,800 documents gave a usable question. New builds, both generators scored on the same ones.
- **H58 held:** second generator (SQuAD) on the hosts 96.1% [94.7, 97.4], 0.63 ms; first generator on the same builds 97.7% [96.9, 98.4], 0.71 ms; borrowed 99.7%, 0.87 ms.
- **H59 held:** on the sites 99.7% [99.5, 99.9], 1.39 ms; first 99.3%, 1.19 ms; borrowed 100%, 3.25 ms.
- **H60 held:** at least 95% in 11 of the 12 cases. It misses in the same case as the first, arctic at 0.98 on the hosts, and by more: 90.3% against 94.2%.
- **H61 held:** second minus first -1.5 points [-2.6, -0.5] on the hosts, +0.5 [0.2, 0.8] on the sites.
- Not favourable: for the ten largest hosts 91.7% (first 93.2%, borrowed 96.7%). The interval on the hosts reaches below 95%.

### E60 — 2026-12-26 — generated questions on the constructed tenants: plan, written before any question was generated for them

**Why.** The main advice of version 6.3 (calibrate each tenant on generated questions) was formed after the results on hosts and sites were known. The constructed tenants are the third corpus of the paper and never had this test. They include the largest tenants (up to 205,985 documents) and tenants with mixed topics, where we expect trouble. Checked and not used instead: Amazon Shopping Queries with brands as tenants (only 31 US brands with at least 1,000 products, 12 to 17 of them with 50 queries of their own); English MFAQ with web domains as tenants (223 domains with at least 1,300 distinct answers, but the larger ones we looked at mostly hold machine-made question templates, such as train times); PGTuner (its public code needs its own hnswlib and cuML setup, names no licence, and uses the tenant's query vectors as input). No public query log of a real multi-tenant system was found.

**State of knowledge.** All results of the paper up to version 6.3 are known, also for borrowed and stored queries on these tenants. No result of E58 or E59 has been looked at. 65% of the sampled documents are Quora questions, so a generated question can be close to a paraphrase of its document. That could make generated questions as misleading as stored vectors.

**Design** (`ragbench.calib_bgen`). The four layouts, three models, two targets, query split, borrowed and stored queries of E40 and E49 unchanged. The 95 pairs with at least 50 evaluation queries, new index builds. Both generators read the same 200 random documents per pair. Settings from 50 questions, 200 draws, same rule. Times per tenant and ef come from the earlier runs. The unit is the pair, averaged over the six cases.
- **H62:** the first generator (doc2query) brings at least 95% of the pairs to the target on average over the six cases.
- **H63:** the second generator (SQuAD) does so too.
- **H64:** the first generator takes at most 0.8 times the mean time of borrowed queries.
- **H65:** with arctic, averaged over both targets, the first generator serves at least 20 points more pairs than stored vectors.
- **H66:** the first generator serves fewer of the pairs above 30,000 documents than of the others.
We are not sure of H62 and H63, least for arctic at 0.98. If H62 fails, the paper limits its main advice to tenants like the hosts and sites and says so in the abstract. No other corpus or generator will be tried in its place.

### E58 and E59 — 2026-12-26 — plans, written before any run of either

Both close gaps named by the review of version 6.2. State of knowledge: all results up to E57 are known, including single-client times per ef and the E55 load results, so the E58 predictions are extrapolations. `calib_load choose-gen` has been run (settings only: mean ef 66 / 123 arctic, 47 / 73 nomic, 45 / 74 marco for 0.95 / 0.98; exact scan for one host with arctic and one with nomic at 0.98, run with ef 640). For E59 the model card has been read. The second generator has not been downloaded, and no question of it has been seen.

**E58, generated questions with many users** (`ragbench.calib_load run --gen`). As E55 (130 web hosts, three models, pgbench in the container, 15 s after 3 s warm-up, 3 shuffled repetitions, same summary), with two more arms: settings from one draw of 50 generated questions per host (first generator, seed 58). All arms of E55 are run again, so every comparison is within the same run. Only 16 clients, the main setting of E55, to save time. New index builds.
- **H55:** generated questions serve at least 1.4 times the queries per second of ef 320 in the geometric mean over the six cases, and more than ef 320 in at least 5 of 6.
- **H56:** they serve at least 1.1 times the queries per second of borrowed queries in the geometric mean.
- **H57:** they serve at least 0.9 times the queries per second of the learned value in the geometric mean.

**E59, a second generator** (`ragbench.calib_gen2`). lmqg/t5-base-squad-qag, revision fe86eeb9: T5 base fine-tuned on SQuAD (questions that crowd workers wrote about Wikipedia paragraphs). Its card names no MS MARCO and no Stack Exchange data. We chose it before seeing any output and will try no other. Same 200 documents per tenant as the first generator, greedy decoding, first question of each output; documents without a usable question are dropped and counted, and at least 100 questions per tenant are required. Web hosts and Stack Exchange sites, three models, targets 0.95 and 0.98 (12 cases). New index builds, on which both generators are scored; query split of seed 1. Settings: 200 draws of 50 questions per tenant, same rule as before; scored on the evaluation queries over all tenants. Times are not measured again: they are the medians per tenant and ef of the E52 and E56 runs.
- **H58:** the second generator brings at least 95% of the hosts to the target on average over the six cases.
- **H59:** the same for the sites.
- **H60:** it reaches 95% of the tenants in at least 10 of the 12 cases.
- **H61:** its mean share is within 2 points of that of the first generator on both corpora.
If H58 or H59 fails, the paper says that the advice depends on the generator.

**E57, ranges** (exploratory): generated for all minus the 6.1 advice, bootstrap over tenants: hosts -0.2 points [-1.4, 1.4] at 0.80 times the time [0.70, 0.88]; sites +2.0 points [0.4, 3.9] at 1.06 times [0.87, 1.25]. This agrees with the separate calculation in the review.

**E58, note on one discarded run** (2026-12-26 22:00, before any throughput was looked at): the first marco load run (20261226-214911) was started while the model of E59 was still downloading. From 21:51:03 the question generation ran on the same laptop, so most cells overlap with it. The run is kept in results/calib_load_gen_overlap, is not used, and will be repeated with nothing else running.

### E57 update — 2026-12-26: five complete strategies on the same draws (exploratory), paper 6.2

Prompted by the review of version 6.1, after all results were known. `eval/ragbench/full_rule.py` now uses 2,000 random groups of 40 logged tenants (before: 200) and scores five strategies on the same groups. No new experiment was run. Output: `eval/RAG-Research/results/transfer/full_rule.md`.

| Strategy | Hosts met | ms | Groups < 95% | Sites met | ms | Groups < 95% |
|---|---|---|---|---|---|---|
| Learned value | 97.2% | 0.67 | 18.0% | 96.6% | 0.97 | 36.2% |
| Learned, generated for larger tenants (advice of 6.1) | 97.8% | 0.86 | 12.1% | 97.3% | 1.14 | 22.9% |
| Generated for all | 97.7% | 0.69 | 13.3% | 99.3% | 1.20 | 0.8% |
| Borrowed for all | 99.7% | 0.92 | 0.0% | 100% | 3.31 | 0.0% |
| ef_search 320 for all | 99.6% | 1.24 | 0.0% | 99.3% | 1.63 | 2.5% |

- Correction: paper 6.1 gave 97.1% (1.13 ms) for its advice on the sites, from 200 groups. With 2,000 groups it is 97.3% (1.14 ms). Version 6.2 uses the new values.
- Generated questions for every tenant are at least about as good as the advice of 6.1, so 6.2 changes the advice. Against them: arctic at 0.98 on the hosts (94.0% here, 94.4% in the main analysis), a generator trained on MS MARCO, and a calibration per tenant.
- Related work added: PGTuner (read in full text as arXiv:2508.17886v1; published in Proc. ACM Manag. Data 3(4), doi 10.1145/3749179, checked at Crossref), VDTuner and Oyamada et al. 2020 (cited from PGTuner's description and Crossref data, not read in full). Settings learned from earlier data are therefore not claimed as new.
- The full table of the 31 predictions moved to `docs/paper/ieee_v6/predictions.md`. The paper gives the counts per group and all five failures.

### E54 — 2026-12-26 — exploratory: spread between operators

Asked for by the review of version 5 (its numbers: 17%, 23%, 36%). `python -m ragbench.transfer_spread` -> `results/transfer/spread.md`, 5,000 random groups per case, learned fixed value.

| corpus | rule, 40 logged | mean share | groups below 95% | below 90% | mean ms |
|---|---|---|---|---|---|
| hosts | 5% rule | 97.2% | 17.7% | 2.6% | 0.671 |
| hosts | no miss allowed | 98.6% | 7.7% | 0.5% | 0.825 |
| hosts, second seed | 5% rule | 97.1% | 22.4% | 2.6% | 0.605 |
| hosts, second seed | no miss allowed | 98.5% | 9.1% | 0.6% | 0.876 |
| sites | 5% rule | 96.6% | 36.0% | 4.3% | 0.928 |
| sites | no miss allowed | 98.6% | 11.7% | 1.9% | 1.419 |

### E52 repetition — 2026-12-26 — second seed of the three host runs

Runs `20261226-171554` (marco), `-173149` (arctic), `-174039` (nomic); same documents and embeddings, new split of the questions, new borrowed queries, new index builds. `results/transfer/ms_sites_seed2.md`, `ms_sites_seed2_by_size.md`. Light analysis jobs ran at low priority during these runs, so their times are somewhat less clean than those of the first runs. The scored test remains the first seed.

- 40 logged, mean of six cases: learned fixed 97.2% (worst 96.3%), 0.605 ms; transfer 96.3% (worst 94.3%), 0.531 ms; borrowed 99.5% (99.0%), 1.017 ms; 320 99.6% (98.5%), 1.143 ms; generated 97.8% (93.9%), 0.647 ms; stored 77.5%.
- Learned fixed over borrowed 0.595 [0.363, 0.938], over 320 0.529 [0.517, 0.541], over transfer 1.139 [0.923, 1.331].
- **H42 would have held in this repetition:** the interval lies above 1 in 4 of 6 cases (nomic both, marco 0.95, arctic 0.95). The registered outcome stays "failed"; the paper reports both.
- Transfer is below 95% in one case here (nomic 0.98, 94.3%).
- Size split: learned fixed 85.5%, transfer 86.0%, borrowed 99.5% (worst 99.1%).

### E53 result — 2026-12-26 — H46, H47 and H48 held

`results/calib_analysis/hosts.md` (first repetition, 2,000 draws; its heading line still says "exploratory", which is the text of E51) and `results/transfer/ext.md` (200 draws, first repetition of each case).

- **H46 held:** 180 of 780 host cases are too low at ef 40. Borrowed queries approve 0.0% [0.0, 0.1], stored vectors 89.6% [85.0, 94.2], 50 own queries 3.6%.
- **H47 held:** borrowed approves 11.7% [9.3, 14.4] of the good defaults (own queries 78.8%). At 320 it approves 97.4% of the good cases.
- **Version 4 policies on the hosts, six cases:** borrowed per tenant 6 of 6, worst 99.4%, 0.909 ms; ef 320 6 of 6, worst 98.5%, 1.241 ms (this value was fixed before these data existed, so it is no longer hindsight here); stored x4 6 of 6, worst 95.7%, 0.970 ms; own log (50) 6 of 6, worst 97.0%, 0.688 ms; one pooled borrowed setting only 4 of 6, worst 91.0%; pooled own logs (mean over all queries) 1 of 6, worst 74.6%.
- **How the logs are used matters:** the pooled mean of all tenants' logs fails, while one value chosen so that at most 5% of 40 logged tenants miss the target brings 97.2%.
- **Source bias at ef 40:** stored too high for 100% (arctic), 99.2% (nomic), 100% (marco) of the hosts; borrowed at or below the own recall for 98.5%, 97.7%, 100%; generated questions are close to the own queries (0.963 / 0.960, 0.987 / 0.986, 0.985 / 0.983), too high for 61-64% of the hosts.
- **H48 held:** learned fixed value, mean share: hosts -> sites 93.6% (worst 86.5%), sites -> hosts 98.3%; other model on hosts 93.3% (worst 80.7%), on sites 91.0% (worst 70.5%). The regression is no better under a change of model (90.8%, worst 70.7%; 87.2%, worst 56.8%).
- **Guard by size:** keeps the random split (hosts 97.7%, sites 97.3%) and repairs the size split (hosts 99.4%, sites 100%), where it is the borrowed policy by construction. Mean time in the random split 0.842 ms (hosts) and 1.818 ms (sites) against 0.668 and 0.928 without the guard.
- **log(size) as an input** does not repair the size split (hosts 88.4%, sites 74.8%).

### E53 plan — 2026-12-26 — where a learned setting stops working, and the version 4 check on the new hosts (written before running)

No new database runs, except a second seed of the three host runs (started after the E52 score was known; it is a repetition, reported separately). What I had already seen when writing this: the E52 tables, including the share of hosts that each policy brings to the target.

1. **Version 4 policies and check on the hosts** (`python -m ragbench.calib_final --hosts`, 2,000 draws). The check was exploratory in E51; here it is repeated on data that did not exist then.
   - **H46:** of the defaults (ef 40) that are too low over the six host cases, borrowed queries approve less than 2% and stored vectors more than 50%.
   - **H47:** borrowed queries approve fewer than half of the defaults that are good enough.
2. **Shift map** (`python -m ragbench.transfer_ext`, 40 logged tenants, 200 draws): settings learned on tenants of one corpus and used on the other with the same model, and learned with one model and used with another on the same corpus. The learned methods are those of `transfer.py`, unchanged.
   - **H48:** the learned fixed value brings fewer than 95% of tenants to the target on average in at least one of the two corpus directions, and on average over the model pairs too.
3. **Guard by size** (exploratory, no prediction): tenants larger than the largest logged tenant get borrowed queries, all others the learned value. Evaluated in the random split and in the size split, on both corpora.
4. **log(size) as a further input** of the regression (exploratory): does it repair the size split?

### E52 result — 2026-12-26 — five of six predictions held, H42 failed

Three runs on 130 hosts (`results/calib_ms/20261226-162312` marco, `-164421` arctic, `-165811` nomic), scored once: `results/transfer/ms_sites.md`, `ms_sites_by_size.md`. Data checks: 1,071,496 recall rows per run, no missing values, no duplicates, all five query sources for all 130 hosts. A separate script with its own code and random numbers (60 draws) gives the same shares within 0.5 points.

Mean of six cases, 40 logged tenants:

| policy | tenants meeting target | worst case | mean ms |
|---|---|---|---|
| transfer (regression) | 96.5% | 95.2% | 0.596 |
| split | 96.4% | 95.1% | 0.635 |
| learned fixed | 97.2% | 96.3% | 0.669 |
| generated questions | 97.8% | 94.4% | 0.696 |
| borrowed (version 4) | 99.7% | 99.5% | 0.908 |
| ef 320 | 99.6% | 98.5% | 1.241 |
| stored | 77.7% | 38.7% | 0.369 |
| oracle | 100% | 100% | 0.513 |

- **H40 held:** 96.5% on average, worst 95.2%.
- **H41 held, narrowly for the ratio:** faster than borrowed in 6 of 6, mean ratio 1.545 (needed 1.5).
- **H42 failed:** the interval of the time ratio learned fixed / transfer lies above 1 in 3 of 6 cases (1.14, 1.28, 1.37 at target 0.95; at 0.98 it includes 1 in all three). **As fixed in advance: learning one value from the logs is enough.**
- **H43 held:** generated 97.8% against 99.7%, at least 95% in 5 of 6 cases (worst 94.4%). It is a strong rival that needs no log and no other tenant; the generator was trained on MS MARCO.
- **H44 held:** logs from the smaller half, new tenants from the larger half: transfer 88.6%, learned fixed 86.4%.
- **H45 held:** there borrowed brings 99.5% (worst 99.0%) and beats transfer in 6 of 6; 1.389 ms against 0.627. ef 320: 99.2%, 1.636 ms.

### E52 — 2026-12-26 — Pre-registration: learn the setting from tenants that have a log, use it for tenants that do not (new data downloading, not opened)

**Why.** The reviews' main objection to version 4: fixed ef_search 320 does as well and is faster, though it is known only from the final results. Question: can an operator find a setting for a tenant without a log from the tenants that have one, without hindsight?

**Method, frozen in `ragbench/transfer.py`.** 40 random tenants are "logged", the rest "new"; 200 draws. Every tenant is probed with 50 borrowed queries and 50 stored vectors. On the logged tenants log(1 - recall) from the log is regressed on both probes and log(ef). A safety shift is the smallest for which (misses + 1) / (N + 1) <= 5% on the logged tenants, using leave-one-tenant-out predictions. New tenants are scored on evaluation queries that no policy sees.
- `split` fits on half of the logged tenants and chooses the shift on the other half. Only this form has the usual conformal argument, and only for exchangeable tenants and for recall measured on the log queries. `transfer` has no formal guarantee.
- **The rival to beat is `fixed`: one ef learned from the same logs with the same risk test.** Others: version 4 borrowed, 320, stored, oracle.

**How it was chosen (development, not evidence).** Nine feature sets were compared on the constructed and Stack Exchange tenants, so those results are optimistic. With this file on the 89 sites, 40 logged, mean of six cases: transfer 96.4% (worst 95.3%), 0.782 ms; fixed 96.9%, 0.910 ms; split 96.3%, 0.827 ms; borrowed 100%, 3.314 ms; 320 99.3%, 1.525 ms. With 20 logged tenants split always falls back to the exact scan, because 10 tenants cannot show a 5% risk. With logs only from the 44 smallest sites and new tenants from the 44 largest, every feature set missed the goal often (mean 67-82%), fixed included.

**New data.** MS MARCO v2.1 (train and validation), revision a47ee7aae8d7d466ba15f9f0bfac3b3681087b3a, non-commercial research terms. Real Bing questions. Tenant = web host; documents = its distinct passages; own queries = questions with a passage of that host marked as selected. A host needs at least 1,000 sampled passages and 100 own queries, split in half (at most 200 calibration, 300 evaluation). The sampling rate and the number of hosts are fixed from counts only, before any embedding, to stay near 500,000 documents. Three models, two targets, one seed; a second seed if time allows.
- **Known limits:** a host's passages are only those Bing returned for these questions, not the whole site. The third model was trained on MS MARCO, and the other two may have been. The logs are real questions, but the tenants are still built by us.

**Predictions** (six cases = 3 models x 2 targets, 40 logged tenants; scored once)
- **H40:** transfer brings on average at least 95% of new tenants to the target, and at least 92% in every case.
- **H41:** it is faster than version 4 borrowed in at least 5 of 6 cases, with a mean time ratio of at least 1.5.
- **H42:** it is faster than learned fixed, with the 95% interval of the ratio above 1, in at least 4 of 6 cases. I am least sure of this one; the development gain was 6-33%, and the interval included 1 in one of six cases.
- **H43:** generated questions (`doc2query/msmarco-t5-base-v1`, one per sampled document, used with the version 4 rule) are less strict than borrowed but bring at least 95% of tenants to the target in fewer than 6 of 6 cases. This generator was trained on MS MARCO, which favours it here.
- **H44:** with logs from the smaller half of hosts and new tenants from the larger half, transfer brings fewer than 95% to the target on average.

If H42 fails, the paper says that learning one fixed value from the logs is enough.

**Fixed from counts, before any embedding:** sampling rate 0.2, giving 130 hosts and 543,958 documents (rate 0.25: 160 hosts, 713,554; rate 0.1: 60 hosts, 223,693). Source files checked against their SHA-256.

> **Correction, 2026-12-26, 18:10 IST:** the next line is wrong where it says "before any run on the new data"; the original is kept below. H45 was committed at 12:20 IST. The hosts had been prepared at 11:11, and a small technical run (`results/calib_smoke/20261226-112903`: marco, 4 hosts, among them en.wikipedia.org) had saved results at 11:32. The session record shows that query counts, missing values and the range 0 to 1 were printed from that run, and no recall value or score. No full run had started. The size-split code (`--by-size`) was also committed at 12:20. H40 to H44 were committed at 10:25, before the download finished (10:50). Found by the review of version 5.

**Added while the embeddings were running, before any run on the new data:** the size split of H44 in code (`--by-size`; 40 logged tenants drawn from the smaller half). On the Stack Exchange sites it gives, over six cases: transfer 76.4%, fixed 67.4%, borrowed 100%, ef 320 98.7%. This suggests a division of labour, so one more prediction:
- **H45:** in the size split on the new data, version 4 borrowed brings at least 95% of the new tenants to the target on average over the six cases, and more than transfer in at least 4 of 6. If H44 and H45 both hold, the advice is: learned settings for tenants no larger than the logged ones, borrowed queries for larger tenants.

### E51 result — 2026-12-26 — exploratory

`python -m ragbench.calib_final` -> `calib_analysis/final.md`, `final_policies.csv`, `final_check.csv`; figures `ragbench.paper_figures_v4`. Paper version 4 (`docs/paper/ieee_v4/`, 9 pages).

- **Check, default setting:** 679 of 1,638 cases are too low. Wrongly approved: stored 75.3% [71.1, 79.4], borrowed 0.2% [0.0, 0.3], own log 2.4%. Good ones approved: 95.7%, 17.6%, 71.3%.
- **Sites, all eight steps:** 734 too low; stored approves 85.8%, borrowed under 0.01%.
- **Limits:** very strict (26.8% of good cases rejected at 320, arctic, sites, 0.98). On the constructed tenants borrowed queries approve 320 in 61.6% of the 7 cases where it is too low; these belong to three tenants, two of them with more than 135,000 documents.
- **Averages:** per-tenant borrowed 2.73 ms over the twelve cases (2.80 with 50 draws), margin 4 3.05 ms, fixed 320 unchanged at 2.11 ms. No conclusion changes. Margin over borrowed for marco, constructed: 2.3 and 6.0 times, now consistent with Table V.

### E51 plan — 2026-12-26 — exploratory: can borrowed queries check a given setting? And steadier averages

Prompted by the third review (`docs/paper/independent_review_2026-12-26_v3.md`), which already reported the outcome of its own version of the check, so nothing here is a prediction. No new database runs. Fixed before running `python -m ragbench.calib_final`:

- **Check.** For every scored (run, tenant) and every fixed step, 50 calibration queries of one source (stored, borrowed, own log) approve the step if the one-sided 95% bootstrap lower bound of mean recall reaches the target: the rule of the paper, applied to one step. Truth: the tenant's own evaluation queries. Reported for all eight steps, not only the favorable ones: number of settings that are truly too low, share of them wrongly approved, share of good ones approved. Intervals resample tenants, keeping all rows of a tenant together.
- **Averages.** The same 2,000 draws per tenant for every policy (margins come from the same stored draws, the procedure from the same borrowed draws), 200 draws for pooled settings, instead of 50 and 10. The recorded outcomes of the pre-registered predictions keep their registered 50 draws.

### Review 2 of version 2 and the fixed-setting result — 2026-12-26 — exploratory, against us

The second review (`docs/paper/independent_review_2026-12-26_v2.md`, 6.5/10) points out that ef_search 320 for every tenant meets the goal in all twelve cases. Checked with `python -m ragbench.fixed_ef` -> `calib_analysis/fixed_ef.md`; no new runs.

- **It holds.** Fixed 320: at least 95% of tenants in 12 of 12 cases, worst 96.6% [92.1, 100], mean 2.11 ms over the cases. Per-tenant borrowed: 12 of 12, worst 95.7%, 2.80 ms. Margin 4: 10 of 12, 3.09 ms. Borrowed is faster in 6 of 12 cases and reaches 100% in all six site cases.
- **Leave one model out (my check, also after the results).** The smallest step that suffices for nomic and marco is 240; on arctic it gives 94.7% [89.5, 98.9] on the constructed tenants at 0.98, just short, and 95.5-98.9% elsewhere. With arctic among the two chosen models the value is 320, and it carries over to the third.
- **Consequence for the paper (version 3):** say it in the abstract, contributions, Section V-D, Table V, discussion and conclusion. Borrowed queries are a way to find or check a setting, not a better setting.

### E49 and E50 results — 2026-12-26 — Third model: H35, H36, H37 held, H38 failed (the margin rival does as well); calibration takes 1 to 2 minutes (H39 held)

Runs: `calib/20261226-{021733,023352,024944,030346}`, `calib_se/20261226-{031719,033124}`, `calib_cost/20261226-{034716,035234}`. Analysis `python -m ragbench.calib_e49` -> `calib_analysis/{e49,marco,se_marco,margin_marco}.md`.

- **H35 held.** Sites, ef 40: stored 0.993, own 0.961, borrowed 0.836. Stored above own at 89 of 89 sites, borrowed below own at 89 of 89.
- **H36 held.** Borrowed per tenant meets 0.95 for 97.6% [94.4, 99.9] of constructed pairs and 100% of sites. The first interval includes values below 95%.
- **H37 held.** At 0.98 on the sites: borrowed 100%, stored 34.6%, gap 65.4 points [57.2, 73.7].
- **H38 FAILED.** Stored vectors with margin 4 reach 0.98 at 99.5% of sites, 0.5 points behind borrowed, in 0.32x the time. On this model the simple rival is as good and faster on the sites. On the constructed tenants it is as good (98.8% against 97.6%) but 5.8x slower at 0.98 and 2.4x at 0.95.
- **Constructed tenants, this model:** the effect is small. Stored meets 0.95 for 92.1% against 91.6% by default; borrowed 97.6%. Stored vectors overstate recall in 70% of pairs only (+0.009 on average).
- **One borrowed setting for all:** 100% of sites at both targets (1.09 and 1.73 ms), faster than per-tenant (2.87 and 8.53 ms). Constructed: 91.6% and 81.7%.
- **Price:** on the sites per-tenant borrowed takes 4.3x [2.2, 6.9] the time of own-log settings at 0.95 and 8.1x [4.7, 11.4] at 0.98. That is worse than with arctic.
- **H39 held.** Calibrating all 89 sites with 50 borrowed queries each took 71.7 s (arctic) and 122.3 s (third model) of wall time; median 0.50 and 0.81 s per site, largest site 4.4 and 10.0 s; the exact scans are 55% and 62% of it.
- **What the paper may claim:** stored vectors mislead with all three models on real sites. Per-tenant borrowed is the only log-free policy tested that brings at least 95% of tenants to the target in every one of the 12 combinations; the margin of 4 misses twice, narrowly (93.3% and 93.6%, arctic 0.98). It may not claim that borrowed queries beat a well-chosen margin in general. This 12-way summary was made after the results.

### E50 — 2026-12-26 — Pre-registration: what a complete calibration costs (written while the last E49 run was timing; not run yet)

**Why.** The review's item 5: the paper gives no calibration cost. `ragbench/calib_cost.py` calibrates all 89 sites one after another as an operator would: for each site the exact top 10 of 50 borrowed queries (full-precision scan inside PostgreSQL), then the same queries at all eight settings. Client wall time, no warm-up, one connection. Models: arctic (384-d) and the third model (768-d), one pass each.

- **H39:** calibrating all 89 sites takes less than 5 minutes for each model. Falsified otherwise. From the recorded query times I expect about 1 to 2 minutes, so this is a loose bound; the number itself is the result.

### E49 — 2026-12-26 — Pre-registration: a third embedding model (nothing downloaded or run yet)

**Why.** The review's item 3: only arctic shows a large effect, and both models were trained on Stack Exchange text. The user asked for a third model today. It also tests the margin rival of E48 on a model that had no part in choosing the margin.

**Model, chosen before any result:** `sentence-transformers/msmarco-distilbert-cos-v5`, revision c598d92e340e735b82e5b73d7db135209b57b4b0, 768 dimensions, normalized for cosine. Its model card says it was trained on 500k (query, answer) pairs from MS MARCO Passages; it names no Stack Exchange data. Reasons: published training data, made for search with cosine similarity, small enough for this laptop. It is an older and weaker model than the other two. No other model is tried; if this one goes against us it stays in the paper.

**Setup.** Same raw text (first 8,000 characters), no prefixes, the model's own 512-token limit, half-precision inference on the GPU with sentence-transformers. Everything else equals E40/E44 (constructed tenants, seeds 1 and 2, s 1.0 and 1.2) and E45 (89 sites, seeds 1 and 2): same documents, splits, ladder, policies, scoring. The margin and procedure definitions are those of E48.

**Checked after the download, before any run (2026-12-26).** `model.safetensors` 265,462,608 bytes, SHA-256 3083803a... equals the published value. The model's own limit is 384 tokens, not 512 as written above; we use its own limit, so longer texts are cut there. Speed test on 3,000 documents: 527 per second.

**Hypotheses (third model only).**
- H35: stored vectors overstate recall at ef 40 in at least 90% of sites, and borrowed recall is at or below own recall in at least 80% of sites. Falsified if either fails.
- H36: per-tenant borrowed reaches 0.95 for at least 95% of sites and at least 95% of scored constructed pairs. Falsified if either is below.
- H37: at 0.98, stored vectors reach the target for at least 20 points fewer sites than borrowed queries. Falsified if the gap is smaller.
- H38 (the rival): at 0.98 on the sites, borrowed queries reach the target for at least 2 points more sites than stored vectors with a margin of 4. Falsified otherwise. If it is falsified, the paper says that the margin does as well on this model.

### E48 result — 2026-12-26 — A margin is a serious rival; the procedure works (exploratory)

`python -m ragbench.calib_margin`, output `results/calib_analysis/margin.md`. Share meeting the target / time relative to per-tenant borrowed, arctic:

| Policy | constructed 0.95 | constructed 0.98 | sites 0.95 | sites 0.98 |
|---|---:|---:|---:|---:|
| stored | 0.318 / 0.35 | 0.169 / 0.20 | 0.624 / 0.20 | 0.130 / 0.10 |
| stored x2 | 0.908 / 0.81 | 0.558 / 0.47 | 0.911 / 0.29 | 0.669 / 0.16 |
| stored x3 | 0.984 / 1.08 | 0.802 / 0.94 | 0.967 / 0.38 | 0.880 / 0.22 |
| stored x4 | 0.984 / 1.23 | 0.933 / 0.99 | 0.987 / 0.46 | 0.936 / 0.26 |
| borrowed | 0.975 / 1 | 0.953 / 1 | 1.000 / 1 | 1.000 / 1 |
| procedure, no log | 0.975 / 1.00 | 0.953 / 1.00 | 1.000 / 1.02 | 1.000 / 1.02 |
| procedure, with log | 0.964 / 1.33 | 0.898 / 0.72 | 0.985 / 0.34 | 0.967 / 0.35 |

- **Expectation (a) held, narrowly.** No margin reaches 95% in all four arctic settings; x4 misses at 0.98 (93.3%, 93.6%). On the constructed tenants x4 is not distinguishable from borrowed (-2.0 points [-5.2, +0.9]); on the sites it is 6.4 points [3.0, 10.2] behind but takes a quarter of the time. The rival is good, and the paper must say so.
- **What borrowed queries still offer:** no margin has to be guessed. The needed margin depends on model and target (x1 to x2 for nomic at 0.95, more than x4 for arctic at 0.98), and stored vectors alone do not show which.
- **Expectation (b) held.** Without a log the procedure is almost the same as per-tenant borrowed (it is the maximum of the two choices). **Step 5 is not free:** switching to 50 own queries saves time but lowers the share, on the constructed tenants at 0.98 by 5.5 points [1.7, 9.9]. The paper's advice must say this.

### E48 — 2026-12-26 — Plan: stored vectors plus a safety margin, and the five-step procedure (exploratory, written before the calculation)

**Why.** The second independent review (`docs/paper/independent_review_2026-12-26.md`) asks for a simple rival and for a test of the procedure the paper recommends. No new database runs: same raw files as E46 and E47, all four corpus-model settings, both targets.

**Status: exploratory.** The data have been seen. The reviewer already tried "about three times the stored setting" and found 98.1% / 96.7% at 0.95 and 79.4% / 87.4% at 0.98 (arctic, constructed / sites), so the margin result is partly known. To avoid picking a convenient margin, all margins below are reported in every setting.

**Fixed definitions.**
- *Stored + margin m*, m in {2, 3, 4}: choose ef on 50 stored vectors as in E46, multiply by m, take the first ladder step at or above it; above 640 use the exact half-precision scan.
- *Procedure, no log (steps 1-4)*: G = one ef from pooled borrowed queries (E46). Each tenant keeps G if the lower bound of its own 50 borrowed queries reaches the target at G, otherwise it moves up to the smallest step that does (exact scan if none). This equals max(G, per-tenant borrowed choice).
- *Procedure, with log (steps 1-5)*: as above, but a tenant with at least 50 own calibration queries uses the own-log choice instead.
- 50 draws, same scoring, units and bootstrap as E46/E47. Paired difference and time ratio against per-tenant borrowed.

**Expectations.** (a) No single margin brings at least 95% of tenants to the target in all four arctic settings (two corpora, two targets) at less time than borrowed. If one does, the paper says so. (b) The no-log procedure meets the target for at least as many tenants as per-tenant borrowed, by construction, at no more than 1.25x its time.

### E47 — 2026-12-26 — Result: borrowed queries on real Stack Exchange sites (E45; H31, H32, H33 supported, H34 falsified)

Four runs, all completed: arctic `20261226-000507, -001235`; nomic `20261226-002000, -003327` (`results/calib_se/`). Tables: `results/calib_analysis/{se_arctic,se_nomic}.md` and `*_posthoc.md`. 89 sites, 498,424 question bodies, 1,001 to 43,546 per site, none left out; 300 held-out own queries per site and repetition. CIs over the 89 sites after averaging the two repetitions.

Share of sites whose mean recall@10 on own held-out queries reaches the target (ms = server time per query, median per site, then mean over sites):

| Policy | arctic 0.95 | ms | arctic 0.98 | ms | nomic 0.95 | nomic 0.98 |
|---|---:|---:|---:|---:|---:|---:|
| default ef 40 | 0.624 [0.522, 0.725] | 0.33 | 0.124 | 0.33 | 0.961 | 0.646 |
| stored vectors | 0.624 [0.528, 0.720] | 0.34 | 0.130 | 0.38 | 0.961 | 0.668 |
| own log (50) | 0.984 [0.975, 0.992] | 0.56 | 0.968 | 1.25 | 0.997 | 0.972 |
| borrowed, one ef for all | 0.961 [0.921, 0.994] | 0.63 | 0.957 | 1.03 | 1.000 | 1.000 |
| borrowed, per site | 1.000 [0.999, 1.000] | 1.71 | 1.000 | 3.60 | 1.000 | 1.000 |

- **H31 supported** (1.000 against the 0.95 bar), also by its interval.
- **H32 supported.** Stored vectors reach 0.95 for 37.5 points [27.5, 47.5] fewer sites; at 0.98 the gap is 87.0 points [80.0, 93.1]. Calibrating on stored vectors did no better than the default, because stored vectors overstate recall in every site (mean +0.049).
- **H33 supported.** Borrowed recall at ef 40 is at or below own recall in 98.9% of sites (mean -0.076). Off-topic queries are harder, so the method errs on the safe side.
- **H34 falsified.** Per-site borrowed costs 3.07x [1.97, 4.32] the latency of an own log of 50 queries, not at most 1.5x. Off-topic queries demand more effort than needed. For the 4 site-repetitions above 30,000 documents it falls back to the exact scan about half of the time.
- **nomic**: the default is nearly enough at 0.95 (0.961) but not at 0.98 (0.646); stored vectors do not repair that (0.668), borrowed do (1.000).
- **Post hoc**: a fixed ef 120 gives the same as the borrowed global setting on arctic (0.961, 0.63 ms). The borrowed global setting is a way to find such a value without a log.
- **Together with E46.** The robust finding on made-up and on real tenants is about the query source: stored vectors are unsafe, queries from other tenants are safe but conservative. One ef for everybody chosen on borrowed queries gave 0.874 (constructed tenants, arctic) and 0.961 (real sites, arctic); per-tenant borrowed gave 0.973 and 1.000 at 2.3 to 2.7 times the latency, still under 2 ms on average at 0.95.
- **Limits.** One corpus sample; recall only, no relevance labels; both embedders were trained on such title-body pairs; largest sites left out; OneDrive was syncing in the background during the timing (the arms were interleaved in random order, so ratios are fair, absolute times may be slightly high).

### E46 — 2026-12-25 — Result: which queries to calibrate on (E40; H27, H28, H30 supported, H29 falsified on arctic)

Eight runs, all completed: arctic `20261225-170022, -170803, -171558, -172249`; nomic `20261225-173015, -174523, -180030, -181358` (`results/calib/`). Tables: `results/calib_analysis/{arctic,nomic}.md`. 95 (run, tenant) pairs with at least 50 own evaluation queries, of 440 indexed; the other 345 cannot be scored. Tenants are constructed by us. The four layouts share documents and queries, so the pairs are not fully independent and the intervals are somewhat too narrow.

Arctic, target mean recall@10 0.95 on held-out own queries:

| Policy | share of tenants meeting it | mean recall | ms |
|---|---:|---:|---:|
| default ef 40 | 0.211 [0.126, 0.295] | 0.934 | 0.42 |
| stored vectors | 0.315 [0.242, 0.389] | 0.940 | 0.52 |
| borrowed, one ef for all | 0.874 [0.800, 0.937] | 0.962 | 0.65 |
| borrowed, per tenant | 0.973 [0.941, 0.996] | 0.977 | 1.48 |
| own log (50 queries; 64 pairs) | 0.948 [0.924, 0.969] | 0.972 | 2.55 |
| exact half precision | 1.000 (taken from E43) | 1.000 | 18.4 |

ms = server time per query, median per tenant, then mean over tenants.

- **H27 supported on the point estimate** (0.973 against the 0.95 bar). The interval starts at 0.941, so it is not shown with 95% confidence.
- **H28 supported.** Stored vectors reach the target for 65.8 points [57.5, 73.9] fewer tenants than borrowed queries. Stored vectors overstate recall at ef 40 in every pair (mean +0.049).
- **H29 falsified.** Per-tenant borrowed is 2.27x [1.62, 3.39] SLOWER than one borrowed ef for all, not 0.8x. It meets the target for more tenants (0.973 against 0.874), so it buys safety with time; it does not save time.
- **H30 supported.** Borrowed recall is at or below own recall in 92.6% of pairs (mean -0.026).
- **Target 0.98 (secondary).** Borrowed 0.957, stored 0.163, one borrowed ef 0.347, own log (50) 0.864.
- **nomic: little to solve.** The default ef 40 already meets 0.95 for 97.9% of tenants; borrowed 99.6%, stored 98.6%. The gap borrowed minus stored is 0.010 [0.000, 0.028].
- **Post hoc, against us** (`{arctic,nomic}_posthoc.md`, chosen after seeing the results): simply using ef 120 for every tenant meets 0.95 for 97.9% of arctic tenants at 0.90 ms, as good as per-tenant borrowed and faster. ef 240 gives 94.7% at 0.98 for 1.54 ms against 5.6 ms. Nobody knows the right fixed value in advance without some calibration, but this limits the claim: the choice of calibration queries matters much more than tuning each tenant separately. In the group above 30,000 documents borrowed meets 0.95 for only 87% of the 16 pairs.
- **What the paper may claim from this:** calibrating on stored vectors is unsafe for arctic; queries borrowed from other tenants are a safe substitute here. It may not claim that per-tenant tuning is faster or needed.

### E45 — 2026-12-25 — Pre-registration: borrowed queries on tenants with real owners (Stack Exchange; nothing downloaded or run yet)

Written while the E40 runs are in progress and before any E40 result was analysed. The user approved the download today.

**Why.** In E40 we made the tenants ourselves from pooled collections. Here each tenant is one Stack Exchange site, so owner, topic and relative size are real. Borrowed queries come from other topics (a cooking tenant is calibrated with questions about networking), which is the hard case for the method.

**Data.** Hugging Face `flax-sentence-embeddings/stackexchange_title_body_jsonl`, revision a3d99bf2, from the public dump of June 2021 (CC BY-SA). Its makers kept questions with score >= 0, title and body of at least 20 characters and body of at most 4,096. We use the 89 per-site files up to 135 MB (about 1.6 GB, 4.98 million questions by the README). Left out for size: Stack Overflow and Mathematics. Left out because it mixes sites: the bundle of small sites. So the largest real tenants are missing, and the paper must say so.

**Corpus.** One fixed random 10% of every site (seed 7), about 498,000 documents. One rate for all sites keeps their real size ratios. Document = question body. Sites with fewer than 1,000 sampled documents are left out and counted.

**Queries.** Titles of 500 further questions per site that are NOT in the corpus: a user asks a new question and searches the existing ones. 200 calibration, 300 evaluation. Titles are real user text, but they are not search-box logs. There are no relevance labels, so only recall@10 against exact search is measured, not answer quality.

**Runs.** Same code path, ef ladder, policies and thresholds as E40. arctic (primary) and nomic. Two repetitions (seeds 1, 2: calibration/evaluation split, borrowed draw, index build) on the same corpus. Borrowed queries are drawn from the pooled calibration queries of all other sites, equal numbers per site. The unit is the site: its two repetitions are averaged first, then the bootstrap runs over sites. Every site has enough own queries, so the E40 weakness (small tenants cannot be scored) does not apply.

**Hypotheses (decided on arctic, target 0.95; nomic reported beside it).**
- H31: borrowed meets the target for at least 95% of sites. Falsified below 95%.
- H32: stored meets it for at least 20 percentage points fewer sites than borrowed. Falsified if the gap is smaller.
- H33: borrowed recall at ef 40 is at or below own-query recall in at least 80% of sites. Falsified below 80%.
- H34: the price of borrowing is small: mean over sites of the median latency is at most 1.5x that of own-log (50). Falsified above 1.5x.

**Known limits, written in advance.** One corpus sample, one laptop. Both embedders may have seen Stack Exchange title-body pairs in training; that would make these queries easier for them than unseen text, and it must be checked in their reports and stated.

**Checked before any run of this experiment.** Both embedders were trained on Stack Exchange title-body pairs: the Arctic-Embed report (arXiv 2405.05374) names "StackExchange title-body" among its training sources, and the Nomic Embed report (arXiv 2402.01613) lists "StackExchange Title Body". So these questions are familiar text for both models, and titles may sit closer to stored bodies than unseen text would. That could make stored vectors look better than they would elsewhere, which works against H32. The first download attempt stopped on a network timeout and was resumed; every file is checked against its SHA-256.

### E44 — 2026-12-25 — E40 details fixed before its first reportable run

- Query cap 10,000 per split (Quora test 10,000, ArguAna 984 report queries, and so on). The cap changes the query set, so the tenant layouts differ from the E11 runs with the same seeds. The tenants are still constructed by us from pooled public collections.
- Report queries are split at random 40/60 into a calibration and an evaluation half. Borrowed queries come only from other tenants' calibration half. `ragbench/calib.py` stores recall for every query and ef; `ragbench/calib_policy.py` applies the policies afterwards.
- Each policy's 50 calibration queries are drawn 50 times and the outcome is averaged, so one lucky draw cannot decide a result. The unit for CIs stays the (run, tenant) pair.
- Added baselines, before any result: one ef for all tenants from pooled own logs (what an operator with an overall log does) and from pooled stored vectors.
- Exact half precision counts as recall 1.0 for the policies (E39, E43 measured 1.0000).
- Runs: seeds 1 and 2, s = 1.0 and 1.2, arctic and nomic. Latency for every run, strictly serial, 30 queries per tenant.
- Two timing faults were found and fixed in trial runs (seed 0, six tenants; kept in `results/calib_smoke/`, not results) and in a queue that was stopped before it wrote any result: at high ef_search the planner left the HNSW index, so the index arms now run with sequential scans off; and the query lookup table had no index, which triggered JIT compilation and added about 50 ms to every index timing. The script now indexes that table and stops if JIT appears in an index arm.
- Known weakness: the evaluated tenants are those with at least 50 own evaluation queries, so they are larger than the average tenant. The count excluded is reported.

### E43 — 2026-12-25 16:30 IST — Result: exact against half precision on separate tables (E39; H26 falsified)

Run `results/halfprec/20261225-162551` (nomic, seed 1, s = 1.0; 150 queries per size group, 2 repetitions, 4 arms interleaved per query; tables unlogged, built with CREATE TABLE AS). Table sizes: full 3.35 GB, half 1.30 GB, both columns 4.61 GB.

| Size group | exact p95 ms, full-only table | exact p95 ms, both-columns table | half p95 ms, half-only table | p95 gain of half against exact on its own table |
|---|---:|---:|---:|---:|
| < 0.1% | 3.14 | 3.10 | 0.86 | 3.67x |
| 0.1-1% | 28.17 | 51.63 | 6.56 | 4.29x |
| 1-10% | 200.53 | 423.35 | 168.30 | 1.19x |
| >= 10% (one tenant) | 238.84 | 332.00 | 119.31 | 2.00x |

- **H26 falsified on speed.** Recall is 1.0000 in every group, but the 1-10% p95 gain is 1.19x, not 2x. At the median it is 107.8 against 52.6 ms, about 2.1x.
- **The review was right about the baseline.** Exact on the table that also holds the half-precision column has a p95 2.1x higher for 1-10% tenants. The draft's 3-6x claim for that group compared against this slowed baseline. For tenants below 1% the gain is 3.7-4.3x against a fair baseline.
- Not explained yet: why the both-columns table slows exact for medium tenants but not for the smallest. The plans were stored only as "btree", so parallel workers cannot be checked from this run.

### E42 — 2026-12-25 16:30 IST — Result: prepared statements, latency rerun (E38; H24, H25 supported)

Run `results/prepared/20261225-160805` with commit of E41 (queue `logs/queue_e38_e39.sh`; log `prepared_e38b.log`). Same 1,200 queries, 5 automatic sessions of 240. Recall and plans equal the first run. Ratios are generic / custom p95, CI by bootstrap over tenants.

- **H24 supported.** Shared table, generic plan: HNSW for every query. Recall 1.000 -> 0.702 for tenants under 0.1% and 0.967 -> 0.849 for 0.1-1%; p95 3.3 -> 100.5 ms (30.8x [29.5, 33.0]) and 66.4 -> 83.2 ms. "The planner protects the smallest tenants" holds only for custom plans.
- **H25 supported.** Partial indexes are never used under a generic plan. p95 for 1-10% tenants 1.3 -> 280 ms (213x [106, 225]); recall becomes 1.0 because the scan is exact.
- **Partitions are unaffected**: recall identical, p95 ratio 0.87-1.02.
- **Automatic mode kept custom plans** in all 15 sessions. So here the risk is a forced or otherwise chosen generic plan, not the default.
- Scope: one layout, one embedder, one laptop.

### E41 — 2026-12-25 15:45 IST — E38 first run: recall result, and a latency flaw found before the rerun

Run `results/prepared/20261225-154033-latency-invalid` (nomic, seed 1, s = 1.0; 1,200 queries, 300 per size group; 10,800 rows). Written before the latency rerun was started.

- **Latency from this run is invalid and will not be reported.** The timed statement ran before the plain one, so the first touch of pages from disk was timed. The tables of the three layouts together (about 20 GB database) exceed the container's 11.5 GB of memory. Partition p95 for 0.1-1% tenants reads 101 ms here against 4.6 ms in the main runs. The main study runs each query once just before timing it. The scripts for E38 and E39 now do the same; nothing else changes.
- **Recall and plans do not depend on caching.** Paired by query, clustered by tenant, generic minus custom plan on the shared table: tenants under 0.1% -0.298 [-0.321, -0.277], 0.1-1% -0.118 [-0.145, -0.095], larger groups 0. The generic plan sent every query to the shared HNSW index. This meets the H24 criterion (at least 0.05 in some group).
- **Automatic mode never switched to the generic plan here** in any of 5 sessions per layout (240 queries each): plan shares after the fifth call match the custom plan's. So the loss needs a forced generic plan on these tables. The GitHub benchmark pgvector-tenant-recall reports a switch on its own table; we do not see it on ours.
- Partitions: recall identical under both plans. Partial indexes under the generic plan: never used (B-tree on 100% of queries), recall 1.000. H25 (p95 at least 5x) is decided on the rerun only; the invalid run gave 4.0x.

### E40 — 2026-12-25 — Pre-registration: does the calibration query source decide whether each tenant meets its recall target? (nothing run yet)

**Problem.** Partitions remove the filter problem, but recall inside each partition still depends on ef_search and the embedder. An operator must pick ef_search for tenants that have few or no logged queries. Which queries should be used to pick it?

**Setup.** Per-tenant partitions, pgvector defaults (m = 16, ef_construction = 64), HNSW on tenants with >= 1,000 documents. Embedders: arctic and nomic. BEIR layouts: seeds {1, 2}, s in {1.0, 1.2}, report queries only, with the 1,000-query cap raised so that more tenants have enough own queries. A second corpus with natural owners (Stack Exchange sites) needs a download and waits for the user's yes.

**Policies.** ef ladder {40, 80, 120, 160, 240, 320, 480, 640}; pick the smallest ef whose one-sided 95% bootstrap lower bound of mean recall@10 on 50 calibration queries reaches the target; if none does, use the half-precision exact scan.
- default: ef 40 everywhere.
- stored: the tenant's own stored vectors as queries, self removed (what the pgvector-doctor README example does).
- borrowed: queries of other tenants, run against this tenant.
- borrowed-global: one ef for all tenants, chosen from pooled borrowed queries.
- own-log: the tenant's own queries, disjoint from the evaluation queries (10 and 50).
- exact half precision everywhere; oracle (picks on the evaluation queries; upper bound only).

**Primary outcome.** Share of evaluated tenants whose mean recall@10 on held-out OWN queries is >= 0.95. Secondary: target 0.98; server latency; nDCG@10 where labels exist; calibration time. Only tenants with >= 50 own evaluation queries count in the primary outcome; the number excluded is reported. Tenants are the unit; CIs by bootstrap over tenants; borrowed queries come from the calibration half only.

**Hypotheses (arctic is primary, nomic is reported beside it).**
- H27: borrowed meets the target for at least 95% of tenants. Falsified below 95%.
- H28: stored meets it for at least 20 percentage points fewer tenants than borrowed. Falsified if the gap is smaller.
- H29: borrowed per tenant has median latency <= 0.8x borrowed-global at equal or better target share. If falsified, one global setting is enough, and we say so.
- H30: borrowed recall is at or below own-query recall in at least 80% of tenants, so it errs on the safe side. Falsified below 80%. The natural-owner corpus is the hard test, because borrowed queries there are off-topic.

**Known prior work, checked today.** Loh and Lee (arXiv 2611.07579) already show, for whole indexes, that tuning on data points overstates recall on real queries. RCheck (2608.25185, pgvector) adapts effort per embedding-space group from live queries. VADER (2609.38053) gives declarative recall for filtered search by changing the search algorithm. pgvector-doctor recommends ef_search per filter value. None of the text I read tests per-tenant calibration without a query log, or borrowed queries. The abstracts were read; the full papers must be read before the paper cites them.

### E39 — 2026-12-25 — Pre-registration: exact against half precision on separately built tables (nothing run yet)

Three compact tables from the same rows: full vectors only, half precision only, and both columns. Same queries, strategies interleaved per query in random order, one client.
- H26: against the full-only table, half precision keeps recall@10 >= 0.999 and has p95 at least 2x lower for 1-10% tenants. Falsified otherwise. The review's cross-run estimate is about 1.7x, so failure is a real possibility.
- Also reported: how much slower the exact scan is on the both-columns table than on the full-only table (the suspected cause of the 245 -> 482 ms shift).

### E38 — 2026-12-25 — Pre-registration: prepared statements (nothing run yet)

All earlier runs used a fresh plan per query. Arms on the same tables: custom plan, automatic (PREPARE once per session, then PostgreSQL decides), forced generic plan; for the shared table (B-tree + HNSW), partitions and partial indexes. Plans recorded from EXPLAIN (ANALYZE) EXECUTE. Automatic is repeated over several sessions with different query orders, because the first five calls set the choice.
- H24: on the shared table the generic plan is one plan for every tenant size, and changes recall by at least 0.05 in some size group. Falsified if no group moves by 0.05.
- H25: under a generic plan the per-tenant partial indexes are not used (a parameter cannot prove the index predicate), so p95 for 1-10% tenants rises at least 5x. Falsified otherwise.
- Partitions: we expect recall within 0.01 of the custom plan.

### E37 — 2026-12-25 15:16 IST — Exploratory pilot: query source and recall inside a tenant's own index (tuning data, not reportable)

`ragbench/calib_pilot.py`, seed 0, TUNING queries, 16 tenants of 1,148-7,787 documents, 60 queries per source (8-60 own). Files: `results/calib_pilot/`. Tenant-mean recall@10 at ef_search 40:

| Embedder | tenant's own queries | queries of other tenants | stored documents as queries |
|---|---:|---:|---:|
| arctic | 0.960 | 0.939 | 0.994 |
| nomic | 0.999 | 0.985 | 0.998 |

Arctic tenants below 0.95 at ef 40: 4 of 16 by own queries, 12 by borrowed, 0 by stored. At ef 80 no tenant is below 0.95 by any source. Reading (hypothesis only): stored documents hide the problem and borrowed queries err on the safe side. Limits: few own queries for most tenants, no large tenants, one layout. Nomic shows almost no problem at ef 40, so the effect depends on the embedder.

### E36 — 2026-12-25 14:39 IST — Result: tuned PostgreSQL memory (E35, H22, H23)

Run `results/c3/20261225-143723` (11:39-14:37, settings verified 3GB / 64MB / 8GB before the run and reset to 128MB / 4MB / 4GB afterwards, no failures). Script `ragbench/c3_tuned.py`; output `results/c3_analysis/tuned_memory.md` (force-added). Recall and nDCG paired by tenant against the default-memory runs (CI: bootstrap over tenants); p95 pooled per group, cross-day, descriptive.

- **H22 falsified, on both conditions.** Strict ef 40 recall below 0.1% did not move: 0.697 → 0.694 (−0.003 [−0.007, +0.001]); 0.1-1% −0.002. Its p95 fell from 66.8 to 43.4 ms, so the gap to partitions (4.8 ms) closed from 14× to 9×.
- **The binding limit is the tuple cap, not memory alone.** With 16× the iterative-scan memory budget, recall is unchanged. The max_scan_tuples 100k arm at default memory was also unchanged (0.709 in the same baseline run). Only both together (the mem8 arm) reach 0.91 (0.913 → 0.910 tuned), now at p95 158 ms instead of 307 ms. So two limits bind jointly; neither knob alone fixes the smallest tenants. This corrects the paper's wording that the memory arm "points to the binding limit": the arm raised both limits.
- **H23 supported.** Exact, halfvec, partitions and partial indexes keep recall within 0.005 in every group; no p95 order swap among the 58 strategy pairs that differed ≥ 2× at baseline.
- **Latency.** Shared-index p95 for 0.1% and below improved 35-50% (larger shared_buffers); exact 1-10% −25%, halfvec 1-10% −38%; partitions and partial indexes +0-28% (cross-day noise at a few ms). No ranking changes.
- **Planner exposure grows.** With the tuned cost settings (effective_cache_size 8 GB) the planner sends 898 of 2744 queries in 0.1-1% to the shared index instead of 649 (+38%), and recall there falls 0.007 [0.003, 0.011]. Tuning makes the planner default's exposure worse, not better.
- **Paper.** §4 memory-arm sentence corrected; Threats gains a tuned-server bullet. K16 added.

### E35 — 2026-12-25 11:38 IST — Pre-registration (exploratory): tuned PostgreSQL memory (reviewer weakness W6)

Written before the run. All C3 runs used the server defaults (shared_buffers 128 MB, work_mem 4 MB, effective_cache_size 4 GB). A reviewer may say a tuned server changes the picture. pgvector's iterative scan sizes its memory budget from work_mem (× hnsw.scan_mem_multiplier), so work_mem matters directly for the strict mode.

- **Settings.** `ALTER SYSTEM SET shared_buffers = '3GB', work_mem = '64MB', effective_cache_size = '8GB'`, container restarted, settings verified before the run (and recorded in the manifest); afterwards `ALTER SYSTEM RESET` of the three, restart, verify defaults. Container memory 11.8 GB.
- **Run.** nomic, seed 1, Zipf s 1.0, all 7 collections, report queries, tau 1000, 2 reps, 10 probes: the same tenants and queries as E11 run `20261222-093508` and E15 run `20261223-073736`. Strategies: exact, x_exact_halfvec, hnsw_strict_ef40, planner_default, partition_default, partial_default, x_hnsw_strict_ef40_mst100k_mem8.
- **Comparisons.** Recall and nDCG paired by tenant against the default-memory baseline run with the same strategy (093508 for strict, planner, partition, mem8; 073736 for exact, halfvec, partial). Latency across runs is a cross-day comparison on the same machine, reported descriptively.
- **H22.** With work_mem 64 MB (16× the default budget, 2× the mem8 arm's), strict ef 40 recall for tenants below 0.1% rises to ≥ 0.85 (from 0.63), and its p95 stays ≥ 10× that of partitions in that group. Falsified if recall stays < 0.85 or the p95 gap closes below 10×.
- **H23.** Every strategy that does not use the shared index (exact, halfvec, partition, partial) keeps recall within 0.01 of its baseline in every group, and within each size group the order of p95 between strategies whose baseline p95 differs ≥ 2× is unchanged. Falsified by any recall change > 0.01 or any swap.
- **Planner exposure.** Descriptive: whether the planner's choice of the shared index for 0.1-10% tenants (E11) changes under the tuned cost settings.

### E34 — 2026-12-25 11:33 IST — Analysis: own-tenant-only recall (reviewer weakness W3)

Descriptive re-analysis of existing runs (nomic E11, 4 runs; arctic E16 Zipf, 4 runs); no new runs. Script `ragbench/c3_own.py`; output `results/c3_analysis/own_tenant.md` (force-added). Per (run, tenant) mean recall@10 over own queries only vs over all queries (own + 10 probes), paired on tenant-runs with own queries (227 of 260 below 0.1%), 95% cluster bootstrap.

- **Shared-index strategies look worse with probes.** Strict ef 40 below 0.1%: nomic 0.626 → 0.740 own-only (+0.105 [+0.088, +0.122]); arctic 0.553 → 0.657 (+0.095 [+0.076, +0.113]). 0.1-1%: +0.043 and +0.054. Post-filter (iterative scan off) +0.115 / +0.105 but stays near 0.14. Likely reason: an own query lies near its collection's documents, and a random tenant slice holds some of them, so the graph search reaches tenant rows sooner than for a probe from an unrelated collection.
- **Strategies that do not depend on the shared graph barely move:** planner, partitions, partial indexes ≤ +0.008; exact and halfvec 1.000 either way.
- **Effect on claims.** The direction and order of magnitude of every C3 finding stand (own-only strict recall 0.66-0.74 for the smallest tenants is still far below partitions' 1.000), but the headline loss is overstated by about 0.1 for tenants that only query their own content. Abstract and Threats now give both numbers. K1-type claims keep the all-query numbers as primary because they were pre-registered.

### E33 — 2026-12-25 11:32 IST — Result: write effect with corpus-row inserts (E32, H20, H21)

Run `results/c3_load/20261225-104650` (10:47-11:31, 36 cells in seeded random order, `write_source: docs`, no failures); analysis `c3_load_stats --e31` relabelled to `e32_stats.md` (force-added). Ratios are read p95 with 50 inserts/s over without, 8 clients, pooled over 3 repetitions, 95% block-bootstrap CI.

- **H20 supported.** Partitions 1.00-1.01, partial indexes 1.01-1.02 in every group below 10% (largest upper CI bound 1.03).
- **H21 supported.** No shared-index group improves with writes once the inserts are ordinary corpus rows. The E31 speed-up was caused by the query-copy inserts, as diagnosed in E32.
- **Writes cost the shared table more.** Shared-index strategies: planner 1.03-1.10, strict ef 40 1.07-1.12 (1-10%: 1.12 [1.07, 1.23]); exact scans of the shared table 1.03-1.13, halfvec 1.04-1.11. Partitions and partial indexes are the least affected (≤ 1.04, ≥10% partial included). All effects are small at this write rate (≤ 13%) and do not change any strategy ranking.
- **Run-to-run variation in the planner.** Planner p95 in 1-10% without writes was 91 ms here and 50 ms in E31 on the same tables, so its plan mix varies between runs; within-run ratios are the comparison to trust.
- **Paper.** §6 TODO replaced; K15 updated. E30/E31 write numbers stay withdrawn and are mentioned only as a corrected flaw in the log.

### E32 — 2026-12-25 10:46 IST — E31 result, a flaw in the write workload, and pre-registration of the corrected run

**E31 result** (run `results/c3_load/20261225-095715`, 09:57-10:43, 36 cells, no failures; `e31_stats.md` force-added). With randomized order and 3 repetitions at 8 clients: partitions 0.99-1.02 and partial indexes 1.00-1.08 p95 ratio with/without writes (H18 supported as computed). But the shared-index speed-up persists: planner 0.75 [0.72, 0.78] (0.1-1%), 0.87, 0.93; strict 0.78 [0.72, 0.86] (1-10%), 0.92. **H19 falsified**: order was not the cause.

**Cause found at analysis (a design flaw in E28's write script).** The writer inserted copies of the *held-out query vectors* into the query's own tenant (`write_sql` selected `qv` from `cq`). With about 3,000 inserts per cell over at most 800 queries, most queries soon have exact copies of themselves in their tenant, so HNSW and iterative scans meet matching rows immediately and stop early. This makes reads faster and biases every write-cell latency, including partitions and partial indexes (in an unknown direction). **The write results of E30 (H17) and E31 (H18, H19) are withdrawn.** H16 is unaffected: it uses read-only cells. The paper's write sentences are removed until E32.

**E32 pre-registration (before any E32 cell runs; plumbing smoke `20261225-104454-smoke` checked only that it runs).**
- **Fix.** `c3_load --write-source docs`: inserts copy a random row from `cw`, a fixed sample of 20,000 corpus rows (vector and tenant; 200 tenants represented), not query vectors. Inserted rows are still deleted and the table vacuumed after each write cell.
- **Design.** As E31: 6 strategies × {0, 50 inserts/s} × 3 repetitions at 8 clients, seeded random order (seed 32), 10 s warm-up + 60 s.
- **H20.** Partition and partial-index p95 ratio (writes / none, pooled over repetitions) below 1.25 in every group below 10%; falsified if ≥ 1.5 in any.
- **H21.** No planner_default or hnsw_strict_ef40 group has a ratio whose 95% CI lies entirely below 1. Falsified if any does.
- **Exploratory.** Write cost on the shared-index strategies (we expect ratios ≥ 1 there, from HNSW insert work and lock contention).
- **Limit.** Inserted rows duplicate existing corpus vectors (distance 0 to one existing row each), about 1% of the table per cell; trickle writes only.

### E31 — 2026-12-25 09:57 IST — Pre-registration: write effect with randomized cell order (fixes the E30 confound)

Written after E30 and before any E31 cell runs. E30 ran each strategy's write cells after its read-only cells, and the shared-index strategies got faster with writes, so the write effect is confounded with order.

- **Setup.** Same tables (H-b, schema c3), same harness, `c3_load --clients 8 --write-rates 0,50 --reps 3 --shuffle --seed 31`: 6 strategies × {0, 50 inserts/s} × 3 repetitions = 36 cells of 10 s warm-up + 60 s, in a seeded random order (recorded in the manifest). Inserted rows deleted and the table vacuumed after each write cell, as before.
- **Measure.** Per strategy and size group, ratio of read p95 with writes to without, pooled over the 3 repetitions; 95% CI from a bootstrap over 1-second blocks within cells. Also the per-repetition ratios.
- **H18 (replaces H17's estimate).** For partitions and partial indexes, the p95 ratio is below 1.25 in every group below 10%. Falsified if ≥ 1.5 in any.
- **H19 (the confound).** For planner_default and hnsw_strict_ef40, no group has a p95 ratio whose 95% CI lies entirely below 1 (writes do not make reads faster once order is randomized). Falsified if any does; that would mean something other than order (e.g. the vacuum after a write cell) speeds the shared index.
- **Reporting.** If E31 and E30 disagree on the write effect, E31 is reported as the estimate and E30's write numbers are withdrawn from the paper. H16 (order of strategies under concurrency) is unaffected: it uses read-only cells.

### E30 — 2026-12-25 09:56 IST — Result: concurrent reads and writes (E28, H16, H17)

Run `results/c3_load/20261225-084906` (08:49-09:50, no failures) on the tables of H-b `20261225-084310` (272,117 docs, nomic). Smoke `20261225-084740-smoke` passed first. 48 cells: 6 strategies × clients {1, 4, 8, 16} × inserts {0, 50/s by 2 writer clients}; achieved inserts 3,015-3,308 per cell (about 50/s over warm-up plus 60 s). Analysis `ragbench/c3_load_stats.py`; output `load_stats.md` and `summary.md` (force-added). p95 CIs: 1-second block bootstrap.

- **H16 supported.** 44 strategy pairs differ ≥ 2× in p95 at 1 client; all 44 keep their order at 16 clients, every 95% CI of the 16-client ratio above 1 (smallest: halfvec vs exact in <0.1%, 1.5 [1.4, 1.6]). The single-client rankings in C3 hold under concurrency.
- **H17 supported.** With 50 inserts/s at 8 clients, partition read p95 changes by −2.5% to +2.6% and partial-index p95 by −0.2% to +4.7% (largest CI upper bound +5.6%) in the groups below 10%.
- **Caveat on H17 (found at analysis).** Cell order was fixed: each strategy ran its no-write cells first, then its write cells. The shared-index strategies got *faster* with writes (planner p95 0.68-0.93×, strict 0.74-1.03×), which writes cannot cause; a warmer cache in the second pass is the likely reason. The write effect is therefore confounded with order and may be understated by up to about 25% for strategies that touch the shared HNSW index. Partition and partial cells are less affected (0.97-1.10×). Also, 50 inserts/s for 70 s adds about 1% to the table: this tests steady trickle writes, not bulk loads or index rebuilds. A randomized-order rerun would remove the confound.
- **Tails grow under load where the planner uses the shared index.** p95, no writes, 1 → 16 clients: strict ef 40 in <0.1% 83 → 306 ms; planner 0.1-1% 29 → 89 ms; partitions stay ≤ 6.1 ms in every group; halfvec in 1-10% 49 → 101 ms.
- **Partial indexes scale worse than partitions (new, exploratory).** Saturation throughput (16 clients): partitions 5,183 reads/s, partial indexes 2,834, planner 915, strict 169, halfvec 263, exact 73. Partial-index p95 in 0.1-1% reaches 25.8 ms at 16 clients vs 5.3 ms for partitions. Likely cause (not tested): planning over 46 partial-index predicates on every query. This qualifies K12: partial indexes match partitions on recall and single-client latency, not under concurrency.
- **Throughput flattens from 8 to 16 clients** for every strategy (e.g. partitions 4,048 → 5,183, exact 62 → 73) with 16 vCPUs given to the container while pgbench runs inside it.
- **Paper.** New paragraph in §6, Threats "Hardware and load" bullet revised, K15 added; K12 qualified. Exploratory beyond H16/H17.

### E29 — 2026-12-25 08:48 IST — Result: size-based decision rule on held-out runs (E23, H15)

Held-out runs (nomic, tau 1000, 2 reps, no restarts): H-a `20261225-071301` (seed 3, s 1.1, 7 collections, 795,048 docs; 04:32-07:13) and H-b `20261225-084310` (seed 4, s 1.0, no Quora, 272,117 docs; 07:13-08:43). Thresholds and competitors exactly as fixed in E25. Script `ragbench/decision_rule.py --evaluate`; output `results/decision_rule/decision_rule.md` (force-added).

Share of 200 tenants meeting both constraints (mean recall@10 ≥ 0.98 and p95 ≤ B); fails given as recall / latency.

| B | policy | H-a | H-b |
|---|---|---|---|
| 50 ms | rule R (primary) | **94.0%** (3 / 9) | 99.0% (1 / 1) |
| 50 ms | rule R′ (secondary) | 96.5% (3 / 4) | 99.5% (1 / 0) |
| 50 ms | Singhal ladder | 96.5% (1 / 6) | 99.5% (0 / 1) |
| 50 ms | partitions for all | **97.5%** (5 / 0) | 98.0% (4 / 0) |
| 50 ms | exact for all | 90.5% (0 / 19) | 97.5% (0 / 5) |
| 50 ms | planner default | 79.0% (42 / 25) | 86.0% (28 / 6) |
| 50 ms | oracle | 99.0% | 99.5% |
| 20 ms | R / R′ / Singhal / partitions | 97.5 / 98.0 / 94.0 / 97.5% | 99.5 / 99.5 / 98.5 / 98.0% |
| 100 ms | R / R′ / Singhal / partitions | 95.5 / 97.5 / 98.5 / 97.5% | 99.0 / 99.5 / 100.0 / 98.0% |

- **H15 falsified.** In H-a at 50 ms, R reaches 94.0% (below the 95% target, above the 90% floor) and partitions-for-all beats it by 3.5 points, the Singhal ladder by 2.5. In H-b, R is at 99.0% and no competitor beats it by 2 points. The falsification comes from H-a alone, as the in-sample smoke in E25 predicted.
- **Why R fails.** 9 of its 12 H-a failures are latency, in tenants inside the curved top of the log-log fit (halfvec chosen up to 39,375 docs while it passes 50 ms near 22k). R′, with the empirical thresholds, removes most of them (4 latency fails) and ties the Singhal ladder; it is a post-hoc deviation, so it is reported, not claimed.
- **What the held-out runs do show.** (1) Every size-aware policy and partitions-for-all meet both constraints for 94-100% of tenants; the planner default meets them for only 79% (H-a) and 86% (H-b), mostly on recall (42 and 28 tenants). This is the strongest held-out confirmation of the main C3 finding. (2) Measuring thresholds on the machine does not beat Singhal's fixed ladder here: the extra precision is lost to the curve in latency vs size. (3) Partitions-for-all never fails latency but fails recall for 4-5 tenants; exact-for-all never fails recall but fails latency for 5-37.
- **nDCG.** Mean nDCG@10 change vs exact is within ±0.0002 for every size-aware policy and partitions-for-all; −0.0047 / −0.0037 for the planner default.
- **Paper.** §6 guidance changes from "measure thresholds" to: avoid the planner default for tenant filters; Singhal's ladder or partitions-for-all are adequate; a fitted threshold rule needs a curved (not log-linear) fit to help. H15 reported as falsified in the results and abstract.

### E28 — 2026-12-25 04:40 IST — Pre-registration: concurrent reads and writes (reviewer weakness W2)

Prompted by the reviewer pass (`docs/paper/review_2026-12-25.md`, W2): all C3 latencies are single-client and read-only. Written before any load run; the harness (`ragbench/c3_load.py`) has not been run yet, not even as a smoke test.

- **Setup.** Runs on the tables the last held-out run (E23 H-b, nomic, seed 4, s 1.0, no Quora) leaves in schema c3: shared table with HNSW and halfvec column, LIST partitions, partial indexes; tau 1000, m 16, efc 64. pgbench 17.12 runs inside the container (no port relay). Read transactions: look up one held-out own-tenant query vector by number, then run the C3 SQL of the strategy with that vector as a literal. Up to 200 queries per size group, one pgbench script per group, equal weights.
- **Grid.** Strategies exact, x_exact_halfvec, planner_default, hnsw_strict_ef40 (forced), partition_default, partial_default × read clients {1, 4, 8, 16} × background inserts {0, 50 per second, 2 clients, into the strategy's own table}. 10 s warm-up, 60 s measured per cell. Inserted rows are deleted and the table vacuumed after each write cell.
- **Measures.** Per group: p50 and p95 latency of the read transaction (the vector lookup is included; it is also reported alone), completed reads per second overall, inserts completed.
- **H16 (ordering holds under load).** For each size group, any pair of strategies whose p95 differs by ≥ 2× at 1 client keeps the same order at 16 clients. Falsified by any such swap.
- **H17 (writes).** With 50 inserts per second, partition and partial-index read p95 at 8 clients rises by less than 25% in every group below 10%. Falsified if it rises by ≥ 50% in any of them.
- **Descriptive.** Saturation throughput per strategy; the planner's plan mix is not recorded under load (it was in C3).
- **Claim limit.** One laptop, 16 vCPUs for the container, the same server settings as C3. Exploratory beyond H16/H17.

### E27 — 2026-12-25 04:35 IST — Result: reranker check (E21)

Runs: scifact `20261224-211139`, nfcorpus `20261224-220337`, arguana `20261225-022449`, scidocs `20261225-043007` (depth 100, cuda, batch 32). Analysis `results/rerank_analysis/rerank_stats.md` (force-added).

- **H13 supported: the setup is right.** Our BM25 top-100 + MiniLM-L6 vs BEIR Table 2 BM25+CE: SciFact 0.688 vs 0.688, NFCorpus 0.351 vs 0.350, SCIDOCS 0.165 vs 0.166 (all within 0.001); ArguAna (descriptive) 0.312 vs 0.311. R10 ("the negative result is a setup bug") is answered.
- **H14 falsified.** bge-reranker-base never beats tuned convex fusion. Differences vs convex (any first stage): SciFact −0.026 to −0.030 (not significant after Holm), NFCorpus −0.044 to −0.050, SCIDOCS −0.047 to −0.051, ArguAna −0.206 to −0.219 (all significant, Holm p 0.0024). It beats MiniLM only on SciFact (0.712-0.716 vs 0.687-0.690); on ArguAna, whose queries are whole arguments, it collapses (0.19-0.20).
- **MiniLM** also loses to convex fusion on SciFact (−0.052 to −0.055), ArguAna (−0.095 to −0.099) and SCIDOCS (−0.033 to −0.040), and ties on NFCorpus (−0.007 to −0.009, not significant, below "matters").
- **First stage hardly matters for the reranked result** (within 0.01 across BM25, RRF, convex for each model and collection), so reranking discards most of what the hybrid first stage gained.
- **Reading.** With a strong tuned hybrid first stage (nomic + BM25 convex fusion), these two off-the-shelf cross-encoders of 22M and 278M parameters do not help on these four collections. This is consistent with BEIR, where BM25+CE loses to BM25 on ArguAna and gains little elsewhere. We claim only these two models; larger or domain-tuned rerankers are not tested.
- **Cost.** Reranking time on this laptop GPU: MiniLM about 15-40 min per collection, bge-reranker-base about 35 min (SciFact) to 3 h 40 min (ArguAna). Not a timing study.

### E26 — 2026-12-24 22:45 IST — Result: hash-diff incremental re-embedding (E20)

Run `results/reembed/20261224-222742` (report.md force-added). The first two attempts crashed on articles with one or no snapshots (fixed in 386ea23 and the following commit; nothing about the analysis changed). **Deviation:** 1,060 consecutive pairs, not the 1,253 stated in E20, because 3 articles have no cached snapshots and 13 have one; the pre-registration count was wrong, the data are the same cache.

- **H11 supported, strongly.** Exact-hash reuse: T800 (the app's Spring AI chunker) still embeds 0.920 [0.900, 0.938] of chunks; P 0.331 [0.303, 0.361]. Difference 0.59 ≥ 0.20. With fixed 800-token windows, one early edit shifts every later boundary, so hashing saves only 8%. T256 sits between (0.794).
- **H12 supported.** Near-duplicate reuse at θ = 0.9: P Δ nDCG@10 −0.0017 [−0.0039, +0.0004] (Holm p 0.37), T800 −0.0043 [−0.0085, −0.0006] (Holm p 0.15). Both points within ±0.005, both CIs inside ±0.01. T800's CI excludes zero, so the loss is real but below our "matters" line.
- **Sanity.** Exact-hash reuse gives Δ = 0.0000 for both chunkers.
- **Trade-off curve.** T800: θ 0.95 embeds 0.805 at Δ −0.0003; θ 0.9 0.717 at −0.0043; θ 0.7 0.426 at −0.0117 (matters). P: θ 0.9 embeds 0.210 at −0.0017; θ 0.7 0.152 at −0.0108, with the changed-query subset at −0.0199.
- **Practical reading.** The cheapest change is the chunker, not the reuse threshold: paragraph-aligned chunks with exact hashing (0.33) beat 800-token windows with aggressive near-duplicate reuse (0.43 at θ 0.7, with a real quality loss). Absolute nDCG differs by chunker (P 0.93, T800 0.79) because relevance is defined per chunk; compare chunkers on cost, and reuse rules within a chunker on quality.
- **Claim limit (R9) unchanged.** We claim the measurement, not the technique. One encyclopaedia, snapshots ~7 months apart, one embedder.

### E25 — 2026-12-24 20:20 IST — E23 calibration: thresholds fixed before any held-out run

Computed only from the nomic report runs named in E23 (E11 exact: `20261222-093508`, `-155430`, `-203219`, `20261223-010358`; E15 halfvec: `20261223-073736`, `-094350`, `-121759`, `-144340`). Per (run, tenant) p95 of server latency, 800 points per strategy. Script: `ragbench/decision_rule.py --calibrate` (same code as scratchpad `e23cal.py`).

| | slope | R² | N at 20 ms | N at 50 ms | N at 100 ms |
|---|---|---|---|---|---|
| exact, log-log fit (**primary, as pre-registered**) | 0.748 | 0.959 | 2,846 | 9,683 | 24,453 |
| halfvec, log-log fit (**primary**) | 0.737 | 0.966 | 11,354 | 39,375 | 100,876 |
| exact, smallest calibration tenant over B (secondary) | | | 3,102 | 8,333 | 14,797 |
| halfvec, smallest calibration tenant over B (secondary) | | | 10,350 | 22,187 | 44,407 |

- **Primary rule R (pre-registered, unchanged):** at B = 50 ms, exact below 9,683 documents, halfvec from 9,683 to 39,375, partitions above.
- **Problem seen at calibration, before any held-out run.** The log-log line is curved at the top: in the calibration data halfvec already exceeds 50 ms at 22,187 documents, while the fit puts the limit at 39,375. R will therefore likely fail the latency budget for tenants of about 22k-39k documents. This was not anticipated in E23. R stays the primary test and its result is reported whatever it is.
- **Secondary rule R′ (added now, labelled as a deviation, exploratory):** the same ladder with the empirical thresholds in rows 3-4 (the smallest calibration tenant whose p95 exceeded B). Reported next to R; H15 is decided on R only.
- Competitor thresholds are fixed too: Singhal ladder halfvec below 145,000, partitions above; tau for partitions is 1000 as in all runs, so "partition" for a tenant under 1000 documents means its exact scan inside the partition.
- **In-sample smoke check (seen before the held-out runs, disclosed here).** To test the script, `decision_rule --evaluate` was run on one calibration run (`20261223-073736`, which lacks planner_default). At B = 50 ms: R 94.0% of tenants, R′ 96.5%, Singhal ladder 97.0%, partitions for all 97.0%, exact for all 90.0%, oracle 99.0%. R's failures are 10 latency (tenants in the curved part of the fit) and 2 recall. This is in-sample, so it is no test, but it predicts that H15 will likely be falsified by the Singhal ladder and by partitions-for-all. Nothing in R, R′, the competitors or H15 was changed after seeing it.
- Marker `logs/e23_thresholds.done` created after this entry is committed; the held-out queue starts only after it and after E20/E21.

### E24 — 2026-12-24 20:15 IST — Result (exploratory): index build settings (E19)

Runs (seed 1, report queries, all done 20:14, no restarts): arctic B s1.0 `20261224-133019`, s1.2 `20261224-145008`; nomic B s1.0 `20261224-175946`; arctic A s1.0 `20261224-190535`, s1.2 `20261224-201403`. Baselines (m16/efc64): arctic E16 `20261223-214133`, `20261224-020715`; nomic E11 `20261222-093508`. Recall is against numpy exact, so it is compared across runs; deltas are paired by tenant (same tenants and queries), 95% tenant-bootstrap CI, all queries (own and cross). Latency only within run.

- **H9 supported for B.** Arctic unfiltered recall@10 at ef 40: 0.927 → 0.985 (B), 0.981/0.977 (A). Partition recall in 1-10%: +0.037 [0.030, 0.043] (s1.0) and +0.040 [0.032, 0.047] (s1.2), to 0.962 and 0.964. nDCG@10 there +0.023 and +0.021. Config A gives about half the gain (+0.023, +0.020): node degree matters, not only construction effort.
- **But the arctic gap is not closed.** Partitions with B still sit at 0.96 in 1-10% and 0.90-0.93 in ≥10%, below 0.98. A better graph narrows the gap; it does not remove it. The guidance "check partition recall per embedder" stands.
- **H10 supported.** Strict ef 40 in <0.1%: 0.615 → 0.626 (+0.011 [-0.002, 0.024], s1.0) and 0.536 → 0.543 (s1.2); A +0.022/+0.015. Nomic B goes slightly down (-0.013). The loss for the smallest tenants is structural: a better graph does not help.
- **New nuance.** For 1-10% tenants the strict-filter loss *is* largely graph quality: strict ef 40 +0.100 (arctic, both s) and +0.054 (nomic) with B. So the strict mode's failure has two parts: structural for tiny tenants, graph quality for medium ones. The planner's 1-10% numbers move with it (it uses the shared index there).
- **Cost.** Shared HNSW build 305 s → 1009 s with B (3.3×), 776 s with A; size 1.62 → 1.68 GB (+4%). Partition builds 155 s → 505 s. Nomic B 543 → 1419 s.
- **Latency (within run, p95, arctic B s1.0).** Partition 0.4-1.7 ms in all groups; strict ef 40 93 ms (<0.1%), 74 ms (0.1-1%), 30 ms (1-10%); exact 160 ms in 1-10%. The latency picture is unchanged.
- **Nomic.** With B, nomic partitions reach 0.996-1.000 below 10%; all nomic conclusions hold.
- **Paper.** Report as a sensitivity analysis (exploratory) in §4 and Threats; headline settings stay m16/efc64. Analysis script: scratchpad `e19b.py`, to be moved into `ragbench/c3_sensitivity.py`.

### E23 — 2026-12-24 12:40 IST — Pre-registration: a size-based decision rule, tested on held-out settings

Written before any held-out run exists and before the calibration below is computed. The rule is derived only from runs already analysed (E11, E15, E16); the test runs are new.

- **Rule.** For a latency budget B on server p95 (main B = 50 ms; also 20 and 100 ms reported), per tenant of N documents:
  N < N_exact(B) → exact scan; N_exact(B) ≤ N < N_half(B) → half-precision exact scan; N ≥ N_half(B) → per-tenant HNSW (partition).
- **Calibration (from E11/E15/E16 only).** Fit log p95 against log N per (run, tenant) for exact and halfvec exact, pooled over the nomic report runs (E11 exact, E15 halfvec); N_exact(B) and N_half(B) are where the fitted line reaches B. Thresholds are written into the log before any held-out run starts.
- **Held-out settings (new runs, nomic):** H-a: seed 3, Zipf s = 1.1, all 7 collections. H-b: seed 4, Zipf s = 1.0, the 6 collections without Quora (about 272k documents, so the same shares mean different absolute sizes). Strategies: exact, x_exact_halfvec, partition_default, partial_default, planner_default, hnsw_strict_ef40; tau 1000, 2 reps, 10 probes; queued after E20/E21.
- **Competitors.** (1) Singhal's ladder as we read it: half-precision exact scan up to 145,000 vectors, partitions above. (2) The pgvector 1.0 planner default. (3) Partitions for every tenant. (4) Exact scan for every tenant. (5) A per-tenant oracle (best strategy meeting both constraints; upper bound only).
- **Success per tenant.** Tenant mean recall@10 ≥ 0.98 against exact and p95 ≤ B. Also reported: mean nDCG@10 change vs exact, query-weighted shares.
- **H15.** At B = 50 ms the rule meets both constraints for ≥ 95% of held-out tenants in each held-out run, and for no fewer tenants than any non-oracle competitor. Falsified if it is below 90% in either run, or if any non-oracle competitor beats it by ≥ 2 percentage points.
- **Positioning.** The rule is Singhal's ladder with thresholds measured on the target machine instead of fixed. The test says whether measuring them matters (it should where tenants of roughly N_half to 145k documents exist).
- **Second embedder.** Not tested here: arctic partitions miss 0.98 recall in the 1-10% group at m=16 (E16); E19 decides whether build settings fix that, and the rule is restated after E19 if so.

### E22 — 2026-12-24 13:10 IST — lifecycle-v1 fails an AI pre-check; stricter filters leave too few changed items

**What came back.** The two hand-check files returned on 24 Dec (names ending "_claude", returned within minutes) were filled in by an AI, not by people. **They are not human annotation and are not used for H0.** They are recorded here as an AI pre-check only.

**AI pre-check of the 100 v1 items** (scored by the coordinator; re-scored here from the 100-item file with the same result):
- Items passing every applicable question: **59 / 100** (stable 39 / 50, changed 20 / 50), against the pre-registered 85%.
- "n" answers: Q1 (natural, names its subject) 19, Q2 (answered by current passage) 7, Q3 (old passage gives old or no answer) 8, Q4 (real fact update) 24.
- Main failure modes: changed items where the old passage is silent and information was added (no fact changed); extra precision (52% → 52.2%), spelled-out names, date formats, added detail; questions that do not name their subject ("which election?").
- Agreement between the two AI-filled files: 0.92, item-level kappa 0.84. This is not human agreement and says nothing about H0.
- **Reading:** an AI judge would already fail v1 against the 85% rule. v1 is not sent for human annotation in its current form.

**Stricter deterministic filters** (`eval/ragbench/lifecycle/tighten.py`, no new LLM calls; rules written after looking at the 100 AI-checked items, which are therefore development data and are excluded from any new sample):
- S1: the question names its subject (a distinctive word of the article title).
- S2 (changed): the old passage states a value (the stale-only answer is not "not stated" and is not the new value).
- S3 (changed): a real change: the old value is not "not mentioned", neither value contains the other, the numbers differ, and it is not a precision-only change.

**Result on all 1,032 candidates:** 49 changed and 238 stable items survive. Test split: **16 changed**, 54 stable (dev 6 / 29, train 27 / 155). The new rules drop S1 153, S2 33, S3 26.
- Check against the AI pre-check on the 100 development items: of the changed items the rules keep, 10 of 19 pass the AI pre-check (53%). Stable: 29 of 36 (81%). The rules also drop 10 changed and 10 stable items that the AI pre-check passed. So even the stricter set would likely miss the 85% target on changed items.
- Upper bound without any filter error: if 40% of the 160 v1 changed items are good (the AI pre-check rate), about 64 good changed items exist, about 21 in test.

**Decision (D14, 2026-12-24 12:30 IST, made by the coordinator between the options below; reversible):** demote as recommended; no annotation sheet; the paper says plainly that the 'about a tenth' figure is model output with no human validation and that the human check was not carried out. Original proposal: 16-21 changed test items cannot support H1-H3 (a StaleAbove CI over 16 queries from a handful of articles is too wide to exclude 0.10). Recommend **not** asking anyone to annotate, and demoting the lifecycle part to: (a) the v0 result with its stated caveats (E1, K5, K6), and (b) a short negative finding: of 586 passages that changed between Wikipedia snapshots, an LLM judged only 418 to be fact updates and an AI pre-check accepted 40% of the generated changed items, so fewer than about a fifth of revision-level changes yield a usable "what is the current value" question. The alternative, more articles and snapshots to grow the changed set, costs days of GPU and annotation time for a supporting section. No hand-check sheet for v2 has been generated; the code can write one (blind: no model guesses) if the decision goes the other way.

### E21 — 2026-12-24 12:45 IST — Pre-registration: reranker setup check and a stronger reranker (K10, R10)

- **Already checked (before writing this).** The BEIR paper's BM25+CE row uses the same model we used, cross-encoder/ms-marco-MiniLM-L-6-v2, reranking BM25 top-100 (Thakur et al. 2021, Table 2 and Table 6, read from arXiv 2104.08663v4 p. 7). Its nDCG@10: SciFact 0.688, NFCorpus 0.350, ArguAna 0.311, SCIDOCS 0.166. BM25+CE loses to BM25 on ArguAna in that table. Our earlier K10 number (MiniLM over RRF top-50 on SciFact, 0.695) is in line with 0.688, so the earlier "negative result" looks like a weak model, not a setup bug. Our document text is "title text", as in BEIR.
- **Runs.** The four BEIR collections, test queries, nomic plain, same code path as the K2 runs, no Postgres retriever. Rerankers: MiniLM-L6 (cached) and BAAI/bge-reranker-base (revision 2cfc18c9, MIT licence, 1.1 GB). First stages: BM25, RRF, tuned convex fusion (out-of-fold alpha). Depth 100 for all (BEIR's setting; the old K10 run used 50). Queued after E20, on the GPU.
- **H13 (setup).** BM25 top-100 + MiniLM is within ±0.03 of BEIR's BM25+CE on SciFact, NFCorpus and SCIDOCS. ArguAna is reported descriptively, because our BM25 already differs from BEIR's there (0.363 vs 0.315). Falsified, and a setup bug suspected, if any of the three differs by more than 0.03.
- **H14 (stronger reranker).** bge-reranker-base over convex-fusion top-100 beats convex fusion alone by ≥ 0.01 nDCG@10, significant after Holm (24 tests: 2 models × 3 first stages × 4 collections), on at least 2 of 4 collections. Otherwise K10 stays negative for this application's first stage, and we say so.
- **Analysis.** `python -m ragbench.rerank_stats --runs ...` (paired query bootstrap CIs, paired bootstrap p, Holm, d_z, "matters" = 0.01).

### E20 — 2026-12-24 12:30 IST — Pre-registration: hash-diff incremental re-embedding (K9, R9)

- **Question.** When a document is re-uploaded with edits, how much embedding work does reusing vectors of unchanged chunks save, how much does the chunker's boundary shift erode that, and does reusing vectors of *nearly* unchanged chunks cost retrieval quality?
- **Data.** The cached Wikipedia snapshots behind lifecycle-v0: 179 articles × 8 snapshots about 7 months apart (1,253 consecutive pairs). Real editing, but with long gaps; more frequent re-uploads would change less per upload, so savings here are a lower bound for that pattern.
- **Chunkers.** T800: replica of Spring AI 2.0.0-M2 `TokenTextSplitter` defaults (the app's `IngestionService`), checked line by line against the sources jar in `~/.m2`. T256: the same at 256 tokens. P: the lifecycle paragraph splitter.
- **Rules.** Whole document (re-embed unless the text is identical); exact hash (whitespace-normalised SHA-1); near-duplicate reuse at word-Jaccard θ ∈ {0.95, 0.9, 0.8, 0.7} against the previous snapshot's chunks.
- **Cost measure.** Share of chunks and of cl100k tokens that must be embedded, pooled over pairs, 95% CI by article bootstrap.
- **Quality measure.** Dense nDCG@10 (nomic-embed-text, raw text) over the pooled latest-snapshot chunks of all articles, lifecycle-v0 queries (all splits: nothing is tuned), vectors fresh vs reused under each rule, for P and T800. A chunk is relevant if it contains the gold passage, else the chunk holding ≥ 50% of its words. Paired differences clustered by article; sign-flip p, Holm over the 8 θ × chunker tests; "matters" = |Δ| ≥ 0.005.
- **H11 (boundary shift).** Exact-hash reuse saves at least 0.20 more of the chunks with P than with T800 (pooled share to embed, T800 minus P ≥ 0.20). Falsified if the difference is below 0.10.
- **H12 (near-duplicate reuse).** At θ = 0.9 the nDCG@10 change vs fresh is within ±0.005 for both chunkers, with the CI inside ±0.01. Falsified if either CI's lower bound is below −0.01. Changed-query and stable-query differences reported separately (changed golds are, by construction, chunks that were edited, so this is the stress case).
- **Sanity.** Exact-hash reuse must give Δ ≈ 0 (vectors of whitespace-identical text).
- **Seen before writing this.** A 2-article smoke test to check the code (T800 exact hash still embeds 0.75 of chunks, P 0.32; nDCG Δ 0 on 10 queries). Its output was deleted; it is not part of the result.
- **Run.** Queued to start after the E19 runs finish, so that embedding on the GPU does not disturb their timing. `python -m ragbench.reembed --stage both`.
- **Claim limit (R9).** Hash-diff re-embedding is common practice in indexing pipelines; we claim only the measurement.

### E19 — 2026-12-24 12:15 IST — Pre-registration (exploratory): does a better HNSW graph change the C3 findings?

Prompted by E16 (arctic unfiltered recall 0.92 at ef 40; partitions 0.923 recall in the 1-10% bucket). Because the idea came from results already seen, everything here is **exploratory**: reported as a sensitivity analysis, not as confirmatory tests, and the headline settings stay m=16, efc=64.

- **Question.** Are the arctic shortfalls caused by graph quality (fixable by build settings), and is the strict-filter loss in small tenants structural (not fixable by a better graph)?
- **Configs.** B: m=32, efc=128. A: m=16, efc=200 (separates construction effort from degree). Runs: arctic B at s=1.0 and 1.2, nomic B at s=1.0 (reference), arctic A at s=1.0 and 1.2. Seed 1, report queries, tau=1000, 2 reps, 10 probes, same code path as E16.
- **Strategies.** exact (pairing and latency reference within run), hnsw_off_ef40, hnsw_strict_ef40, hnsw_strict_ef200, planner_default, partition_default, partial_default. The unfiltered reference rows are recorded by every run.
- **H9 (graph quality).** With B, arctic unfiltered recall@10 at ef 40 rises to ≥0.97 and partition_default recall in the 1-10% bucket rises by ≥0.03 over the matching E16 run (same seed and s). Falsified if the partition gain is below 0.02 in both s.
- **H10 (structural).** With B, arctic hnsw_strict_ef40 recall in the <0.1% bucket stays below 0.85 (E16: 0.56-0.62). Falsified if it reaches ≥0.90.
- **Descriptive.** Build time and index size against E16, latency within run, nomic B vs nomic E11/E15 to check the nomic conclusions do not depend on build settings.
- **Comparison rule.** Recall and nDCG may be compared with the matching E16/E11 run (same seed, s, tenants and queries; recall is against numpy exact so it does not depend on run timing). Latency is compared only within run (E15).
- **Expected time.** About 1.5-2 h per run, 8-10 h total, unattended with watchdog and backup.

### E18 — 2026-12-24 — Result: lifecycle-v1 generation yield (automatic filters only)

qwen3:8b generated questions for all 1,032 lifecycle-v0 items. **499 passed** the automatic filters (48%): 160 of 586 changed items (27%) and 339 of 446 stable items (76%).

- Changed items lost most to the change-type gate: the model labelled 147 as rewording and 20 as formatting, i.e. not a fact update. This says lifecycle-v0's "changed" links are often not real fact changes, which supports rebuilding it.
- Other fail reasons (items can fail several): F0 identical or empty values 94, F2 n-gram overlap with gold 150 alone plus 36 combined, F3 gold-only answer check 56 alone plus about 40 combined, F4 stale-only check 6 alone.
- Splits of passing items: train 85 changed / 215 stable, dev 22 / 43, test 53 / 81.
- 15 of the 160 passing changed items (5 in test) are additions (old value "not mentioned"), not updates. Q4 in the hand-check should catch these; if they fail Q4 they are dropped from the changed set.
- Caveat: test has only 53 changed items, so H1-H3 on the changed subset will have wide CIs. Report CIs; do not regenerate to enlarge it after seeing results.
- Hand-check sheet built: 50 changed + 50 stable, second-annotator subset of 50. Sent to the user. H0 (≥85% pass, kappa ≥ 0.6) is decided only from that hand-check.
- Data: eval/RAG-Research/datasets/lifecycle-v1 (gitignored), backed up to research-backup/datasets/lifecycle-v1.

### E17 — 2026-12-24 07:40 IST — Pre-registration: lifecycle query rebuild (lifecycle-v1) and hand-check batch

Written before the full generation run. Only a 12-item smoke test was looked at, to fix the code. It found that the model sometimes reports identical old and new values, so filter F0 was added.

**What.** `python -m ragbench.lifecycle.rebuild_queries --src lifecycle-v0 --out lifecycle-v1` follows the E1 plan:
- Model: qwen3:8b, thinking off, temperature 0, seed 0, JSON output.
- Changed items: the model sees the latest passage and the most recent stale version. It classifies the change (fact_update / rewording / formatting / different_passage). For fact updates it writes one natural question, plus the old and new value.
- Stable items: one natural question answered by the passage.
- Filters, all of which must pass:
  - F0: old and new value given and different.
  - F1: neither value appears in the question.
  - F2: longest shared word n-gram with the gold under 5.
  - F3: answered from the gold alone (it contains the new value, or for stable items it is not "not stated").
  - F4: from the stale passage alone, the answer is the old value or "not stated", and not the new value.
- The corpus, splits (by article) and stale links are unchanged from v0. Only the queries change.

**Hand-check batch.** 100 passing items, 50 changed and 50 stable, at most one per article and kind where possible (seed 0). A hash-chosen 50 of them go to a second annotator for kappa. Questions per item:
- Q1: natural and clear.
- Q2: answered by the current passage.
- Q3 (changed): the old passage gives the old answer or none.
- Q4 (changed): a real fact update.

**H0 as in E1.** At least 85% of items pass every applicable question, and Cohen's kappa ≥ 0.6 on the 50-item overlap (per question, pooled). If H0 fails, lifecycle-v1 is reported as a negative result, not used for H1-H3.

**Expected yield (stated before the run).** The v0 spot checks (E1) found only 1 in 4 changed items to be real fact updates. So we expect most changed items to be filtered out, and the changed set may be small. H1-H3 are run only after H0 holds, and only on the test split.


### E16 — 2026-12-24 07:00 IST — Robustness results (E12): second embedder, partial indexes, halfvec, dataset tenants

All runs finished at 05:59 with no crash or restart; the backup was refreshed at 06:00. Analysis: `python -m ragbench.c3_robust` → `results/c3_analysis/robustness/robustness.md`, plus per-group `analysis.md` / `tests.csv` in `results/c3_analysis/{nomic_supp,arctic_zipf,nomic_dataset,arctic_dataset}`. `c3_stats` now takes `--runs/--model/--tenant-mode/--refs/--cluster`; the E11 numbers are reproduced with `--runs` set to the four E11 runs.

**H6 supported. The C3 pattern is not specific to nomic, and with arctic it is worse.** Arctic, 4 held-out Zipf runs:

| | <0.1% | 0.1-1% | 1-10% |
|---|---|---|---|
| off ef40 recall (under-fill) | 0.027 (0.999) | 0.086 (0.980) | 0.346 (0.919) |
| strict ef40 = 1.0 default, recall | 0.558 (nomic 0.631) | 0.721 (nomic 0.842) | 0.790 (nomic 0.912) |
| strict ef40 nDCG@10 diff vs exact | −0.067 (nomic −0.020) | −0.084 (nomic −0.021) | −0.062 |
| strict ef40 median latency vs exact | 30.7× | 6.2× | 0.01× |
| planner default recall | 1.000 | 0.883 (nomic 0.973), nDCG −0.052 | 0.790 |
| partition recall / nDCG diff | 1.000 / 0 | 0.973 / −0.017 | 0.923 / −0.029 |

- H1, the H2 recall shortfall and H4 all reproduce, each with Holm p at the floor. H3 holds (the nDCG drop is smaller than the recall drop), but the nDCG harm is no longer small: −0.06 to −0.08. **"Recall overstates the harm" stays true in direction, but its size depends on the model.** The K-claim must not say the ranking harm is negligible.
- Under-fill under strict ef40 is driven by the Zipf exponent, not by the model. Per run it is 0.015-0.028 at s = 1.0 and 0.22-0.23 at s = 1.2, for both models. (A thread message on 23 Dec wrongly compared one arctic run with the nomic pooled value. It has been corrected.)
- The exploratory 8× memory arm lifts arctic's smallest tenants to 0.830 recall, but not the 0.1-1% bucket (0.787). It costs 121× exact's latency. It stays exploratory.
- **Partitions are weaker with arctic.** In the 1-10% bucket recall is 0.923 and nDCG −0.029, so the per-partition HNSW at m 16, efc 64, ef 40 is what limits. Unfiltered shared-HNSW recall at ef 40 is 0.917-0.927 for arctic against 0.998 for nomic (dataset run): arctic's vectors are harder for HNSW. The K8 wording "≥0.98" holds for nomic only.

**H7 split.** Partial indexes match partitions on recall within 0.01 in every bucket, for both models (largest gap −0.010, arctic 0.1-1%). Their p95 is within 2× of partitions except arctic <0.1%: 0.94 against 0.32 ms (2.9×). That bucket has no partial index (its tenants are below τ), so the gap is the shared table's B-tree + sort against a seq scan of a tiny partition, a 0.6 ms difference. **By the pre-registered rule H7 is falsified for arctic**, on latency in a bucket where no index is used. Report it so, with the absolute numbers.

**Q3 (exploratory): the halfvec exact scan.** It has recall 1.000 in every bucket and group, and median latency 0.17-0.34× exact on Zipf tenants (0.09-0.23× on dataset tenants). p95 stays under 10 ms for tenants up to 1% (5.8 ms arctic, 9.0 ms nomic). For 1-10% tenants the p95 is 120-146 ms.

**Exact-scan 100 ms crossover (E14).** On each (run, tenant), p95 latency against tenant size:
- Full-precision exact crosses 100 ms between about 12k and 18k documents, for both models (log-log fit 18-24k).
- halfvec exact crosses at about 40-55k (fit 73-101k).
- Singhal reports about 145k vectors for halfvec at 384 dimensions. Our arctic value is 45-55k, at 384 dimensions with 2 parallel workers. The hardware and load differ, so this is a lower figure on a laptop, not a contradiction.

**H8 not supported (descriptive).** Strict ef40 recall on dataset tenants is higher than on Zipf tenants of similar size (0.5-2×) in only 3 of 6 comparable tenants, for both models. ArguAna, SCIDOCS and FiQA are higher (+0.00 to +0.13). NFCorpus is much lower (−0.15 nomic, −0.33 arctic), as are SciFact and TREC-COVID. Topic-coherent tenants do not uniformly help the filtered graph walk; the effect is dataset-specific. With 7 tenants this is descriptive.

**Unfiltered reference (E14).** Recall at ef 40 / 200 is 0.917-0.943 / 0.994-0.995 for arctic and 0.998 / 1.000 for nomic. So for nomic the filtered losses (0.63-0.91) come from filtering, not from the index. For arctic the index itself also loses about 0.07 at ef 40.

**Consequences for the paper.**
- The second embedder strengthens the main finding.
- The guideline must name the model-dependence: partitions are best on latency, but their recall depends on the per-partition HNSW settings.
- Add the halfvec exact scan to the guideline as the exact option for tenants up to about 1% (p95 < 10 ms), in line with Singhal.


### E15 — 2026-12-23 06:50 IST — Observation during supp_nomic run 1: exact search slower than in E11

- `exact` took 2,741 s in supp_nomic run 1 (seed 1, Zipf 1.0). The same seed and data took 1,977 s in E11 run 1, 39% longer. The plans are the same (all B-tree).
- Likely causes: the docs table now also stores the `emb_h` halfvec column, so rows are wider, and the extra docs_p and docs_pi copies compete for the 128 MB shared_buffers and the OS cache.
- **Consequence for analysis:** latency comparisons for the new arms (partial, halfvec) are made only *within* a supp_nomic run, paired against that run's own `exact` and `partition_default`. They are not compared against E11 latencies. Recall and nDCG are deterministic given the index and are unaffected.
- Check when the run finishes: does partition_default's latency also differ from E11? If so, report the cache effect as a limitation (all layouts built in one database, as a deployment would choose one).


### E14 — 2026-12-23 02:45 IST — Additions to E12 before its runs start (reference row, server settings)

These were added after reading Singhal 2026 in full (via the related-work thread). They are **descriptive, not hypothesis tests**.
- **Unfiltered reference.** Every run that builds the shared HNSW now measures unfiltered top-10 recall and latency at ef_search 40 and 200, on up to 500 own-tenant queries, against numpy exact over all docs. Output: `reference_unfiltered.csv`. This shows the index itself is healthy, so the filtered recall losses come from filtering.
  - Smoke check (9k docs): 0.937 at ef 40 and 0.995 at ef 200.
  - The supp_nomic Zipf runs do not build the shared index. The nomic reference comes from the nomic dataset-tenant run.
- **Server settings** now go into every manifest (`server_settings`): max_parallel_workers_per_gather, work_mem, shared_buffers, jit, effective_cache_size, random_page_cost, and the hnsw.* defaults.
  - Values read today: max_parallel_workers_per_gather = 2, work_mem 4MB, shared_buffers 128MB, jit on.
  - The container's configuration has not changed since E2, so the E11 runs ran with these same values. Singhal sets parallel workers to 0; the paper must say ours were 2.
- **Latency** is measured in the server (EXPLAIN ANALYZE planning + execution), not at the client. This is stated in the manifest.
- `x_exact_halfvec` (E12) already covers Singhal's main recommendation. The analysis will add tenant sizes as document counts and the size at which exact search's p95 crosses 100 ms.


### E13 — 2026-12-23 02:30 IST — CIs and paired tests for the BEIR baseline tables (K2, K3)

- `eval/ragbench/beir_stats.py` reads the final baseline runs (commit 35fff4e, full corpora, test queries; nomic plain) and writes `results/beir_analysis/beir_stats.md`.
- Per run: nDCG@10 with a 95% query-bootstrap CI. 8 paired comparisons per dataset, with a paired bootstrap p (10k resamples), Holm over 32 tests and d_z.
- Convex fusion uses the cross-validated alpha only, so no test query tunes its own weight.

**Results.**
- Fusion vs the best single retriever (dense): convex-CV is significant and above the 0.01 threshold on SciFact, NFCorpus and ArguAna. It is not on SCIDOCS (+0.005).
- RRF vs dense: not significant on any dataset after Holm. The SciFact (+0.032) and NFCorpus (+0.014) differences have CIs that exclude 0 before correction but not after.
- Dense vs BM25: significant on ArguAna and SCIDOCS. On SciFact and NFCorpus the difference is above the threshold but not significant.
- K2 and K3 were rewritten accordingly. The old K2 wording ("hybrid beats the best single on SciFact and ArguAna") was too narrow on NFCorpus and too loose about RRF.


### E12 — 2026-12-23 02:15 IST — Pre-registration: second embedder, partial indexes, halfvec exact, dataset-as-tenant

Written before any of these runs. D6 is now confirmed by the user: lifecycle is a supporting section and C3 is the main study.

**Questions.**
- Q1: are the C3 findings (H1-H5) specific to one embedding model?
- Q2: do per-tenant *partial* HNSW indexes (planned in E2, not yet run) match partitions?
- Q3 (exploratory): is an exact scan over half-precision vectors a cheaper exact baseline?
- Q4: do topic-coherent tenants behave differently from the Zipf tenants, which are close to topic-random?

**Second embedder.** `snowflake-arctic-embed:33m` (Ollama digest e8db018629b4).
- It differs from nomic in family, size (33M vs 137M parameters), dimension (384 vs 768) and context (512 tokens).
- Documents are embedded raw. Queries carry the model card's retrieval instruction (variant `arctic`).
- Its cache is separate: `cache/emb/<dataset>/snowflake-arctic-embed_33m/plain`. Nothing is shared with the nomic cache.
- All settings are fixed in advance and copied from nomic: τ = 1,000, m = 16, efc = 64, 2 reps, 10 probes. **No re-tuning.**

**Arms.**
- `partial_default` / `partial_forced`: one table, a B-tree on tenant, and `CREATE INDEX ... USING hnsw ... WHERE tenant = t` for tenants with ≥ τ docs.
- `x_exact_halfvec` is **exploratory**, suggested by the Singhal 2026 preprint (zenodo 10.5281/zenodo.24286318; abstract only). It orders by `emb_h <=> q::halfvec` and returns the full-precision distance.
- `x_hnsw_strict_ef40_mst100k_mem8` is repeated for arctic. It stays exploratory, outside the Holm family.

**Runs.**
1. `supp_nomic`: 4 runs (seeds 1, 2 × Zipf 1.0, 1.2) with exact, x_exact_halfvec, partition_default, partial_default, partial_forced. Then one dataset-as-tenant run (7 tenants, 50 probes) with all strategies.
2. `final_arctic`: the same 4 seeds × Zipf, plus one dataset-as-tenant run.
   - Dropped from the Zipf runs to save about 1 h each, because they added nothing on nomic: hnsw_strict_ef100 (lies between ef 40 and ef 200), hnsw_strict_ef40_mst100k (equal to ef 40), planner_iter_off, and partition_forced (same recall as default, slower).

**Hypotheses.**
- H6 (Q1): with arctic, H1 and H4 hold, and the H2 recall shortfall for tenants under 1% (recall < 0.95) is reproduced. Falsified if strict ef 40 reaches recall ≥ 0.95 in both buckets under 1%.
- H7 (Q2): partial indexes reach recall within 0.01 of partitions in every bucket, with p95 within 2× of partitions. Falsified if either fails in any bucket under 10%.
- Q3 is reported descriptively: recall and the median latency ratio vs exact.
- H8 (Q4): with dataset tenants, strict ef 40 recall is higher than for Zipf tenants of similar size, because in-tenant neighbours are clustered in the graph.
  - Only 7 tenants, so this is **descriptive**, with query-level bootstrap CIs and no Holm.

**Statistics.** As in E11. The ≥10% bucket (≤ 6-8 clusters) is labelled descriptive: an exact sign-flip test cannot go below p = 2/2^k there.

**Order and timing.**
1. Arctic embedding: about 3 h at 4 concurrent requests. BEIR CIs run alongside, since neither is timed.
2. Then supp_nomic, about 12 h.
3. Then final_arctic, about 22 h. Expected finish about 16:00 IST on 24 Dec.

A watchdog relaunches the pipeline if it stops, and the backup is refreshed at the end.


### E11 — 2026-12-23 01:30 IST — C3 final results (held-out queries, 4 runs) and verdicts on H1-H5

**Setup.**
- Runs: seeds {1, 2} × Zipf s {1.0, 1.2}, `--queries report`, τ = 1,000, 2 timing reps, 10 probes per tenant (D12).
- Run directories: `results/c3/20261222-093508`, `20261222-155430`, `20261222-203219`, `20261223-010358`. Each run has 795,048 docs and 200 tenants.
- pgvector 1.0.0 on PG 17.12 (image digest in E2). HNSW m=16, efc=64, nomic-embed-text 0a109f42. Commit at run time: 34e1727.
- Analysis: `eval/ragbench/c3_stats.py` writes `results/c3_analysis/report/analysis.md` and `tests.csv`.
  - CIs: cluster bootstrap over (run, tenant), 5,000 resamples.
  - p-values: cluster sign-flip test with 100k permutations, Holm-corrected over the 168 pre-declared tests.
  - The ≥10% bucket has only 6 (run, tenant) clusters, so its smallest attainable p is 2/64. It can never be significant, and only its CI is reported.

**Main numbers** (recall@10 vs exact; p95 latency; under-filled = share of queries returning fewer rows than min(10, tenant size)):

| strategy | <0.1% recall | p95 ms | under-filled | 0.1-1% recall | p95 ms | 1-10% recall | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| exact (B-tree + sort) | 1.000 | 7.4 | 0 | 1.000 | 33.8 | 1.000 | 245 |
| shared HNSW, iterative scan off, ef 40 | 0.028 | 2.3 | 0.999 | 0.095 | 2.3 | 0.371 | 2.3 |
| shared HNSW, 1.0 default (strict, ef 40) | 0.631 | 77.3 | 0.174 | 0.842 | 63.0 | 0.912 | 11.7 |
| strict, ef 200 | 0.644 | — | — | 0.861 | — | 0.959 | — |
| relaxed, ef 40 | 0.640 | 70.2 | 0.170 | 0.876 | 62.7 | 0.958 | 11.3 |
| *expl.* strict + 100k tuples + 8× scan memory | 0.912 | 334.9 | 0 | 0.907 | 278.6 | 0.913 | 12.0 |
| planner default | 1.000 | 6.3 | 0 | 0.973 | 51.1 | 0.912 | 12.7 |
| partition per tenant, τ = 1,000 | 1.000 | 4.6 | 0 | 0.993 | 4.6 | 0.984 | 2.3 |

**Verdicts.**
- **H1 supported.** Without iterative scan, tenants under 1% get 3-10% of their true top-10, and 98-100% of their queries are under-filled. Holm p = 0.0017, the floor for 168 tests.
- **H2 split.** The latency half holds: for the smallest tenants the 1.0 default is 11.5× slower than exact (median ratio, CI [11.3, 11.8]). The recall half is **falsified**: recall is 0.63 and 0.84 for tenants under 1%, not ≥0.95, and 17% of the smallest tenants' queries are still under-filled. Raising ef_search or using relaxed_order barely helps (+0.01). Scan *memory* is what binds. With work_mem 4 MB × 8 recall reaches 0.91, but p95 rises to 335 ms. That part is exploratory (E8) and needs a pre-registered follow-up before it can be claimed.
- **H3 supported.** The nDCG@10 drop is far smaller than the recall drop: −0.020 vs −0.369 for the smallest bucket (strict ef 40). The missed neighbours are mostly non-relevant. It is still significant and above the 0.005 "matters" threshold in every bucket.
- **H4 supported, for 0.1-1% tenants only.** There the planner sometimes picks HNSW and loses recall (−0.027, Holm p = 0.0017) and nDCG (−0.008) while being slower at p95 than exact (51 vs 34 ms). For tenants under 0.1% it picks exact and is right.
- **H5 (guideline).** A per-tenant partition with HNSW only above 1,000 docs gives recall ≥ 0.98 for every tenant under 10%, with p95 ≤ 4.6 ms in every bucket. It dominates every shared-index setting on both axes, except "off" on latency alone. Its nDCG is within 0.004 of exact everywhere, which is not significant after Holm.

**Caveats.** One embedder, one machine, a 795k-doc scale, and 200 tenants. The ≥10% bucket is untestable (6 clusters). Partitions were sized by a τ rule whose recall floor was mis-specified (E9). The memory finding is exploratory.

**Next.** Update K8. Write the C3 section of `eval/summary.md`. Possibly a pre-registered follow-up on scan memory, and a second embedder.


### E10 — 2026-12-22 11:40 IST — Final run 2 killed mid-run; restarted; watchdog added

- Between 11:32 and 11:38 the final pipeline (PID 20088) and its child `ragbench.c3` process disappeared. Nothing was written to the crash log, there was no Python traceback, and the Docker container stayed up (23 h). So the cause was external to Python, and I could not identify it. The event logs show only routine Windows activity (RestartManager session 11:09–11:12, time-service resync 11:08).
- Run 1 (seed 1, Zipf 1.0) had completed at 09:35 and is unaffected (`results/c3/20261222-093508`).
- Run 2 (seed 2, Zipf 1.0) had finished 6 of 13 strategies. Its partial log is kept as `logs/c3_final_1.killed_1135.log`. Partial runs write no per-query results, so no partial data can leak into the analysis.
- Restarted at 11:38 (PID 32164). Run 2 restarts from scratch.
- Added a watchdog, `<user home>\RAG-Research-backup\watchdog_final.ps1` (later moved into the project folder). Every 2 min it relaunches the pipeline if it is gone before "stage complete" (at most 5 restarts), then backs up all data when the stage is done.
- New ETA for all 4 runs: about 00:30 IST on 23 Dec.
- **Backup I/O vs timing.** None of the backup copies overlapped a timed query that will be reported.
  - The 10:21 copy (375 MB, 10 s) overlapped only the discarded run 2.
  - The full 3.4 GB copy ran 11:38:18–11:38:27, between the stop and the relaunch.
  - The move into `research-backup` (11:42–11:45) overlapped the new run 2's row loading (11:39–11:43), which is not timed. Its first timed query came after the row load (265 s), the HNSW build (523 s) and the partition build (317 s). That is no earlier than 11:57:23, the 11:38:58 launch plus those durations from `c3_final_1.log`, and 12 min after the move ended.


### E9 — 2026-12-22 05:20 IST — Tuning complete; τ chosen by the pre-declared fallback; final runs started

- The tuning stage completed at 05:08.
- The queued final pipeline crashed silently at that point: `json.dumps` cannot serialise numpy bools. It was fixed (cast to Python types), and crashes of detached runs are now written to `logs/c3_pipeline_crash.log`. Relaunched at 05:18 (PID 20088) through WMI, so it is not a child of the chat session.

`partition_default`, seed 0, tuning queries:

| τ | recall <0.1% | 0.1-1% | 1-10% | ≥10% | p95 ms | HNSW partitions |
|---|---:|---:|---:|---:|---:|---:|
| 1,000 | 1.000 | 0.996 | 0.977 | 0.968 | 4.5 | 133 |
| 5,000 | 1.000 | 0.999 | 0.976 | 0.970 | 9.4 | 27 |
| 20,000 | 1.000 | 1.000 | 0.980 | 0.968 | 28.5 | — |

**Outcome.**
- No τ met the 0.99 floor in every bucket, so the pre-declared fallback applied: lowest p95 over all candidates, which gives **τ = 1,000**.
- The floor was unreachable *by design error*. The large tenants are served by a per-partition HNSW at ef_search 40 for every τ, so their ~0.97 recall does not depend on τ at all. The floor should have applied only to the buckets τ affects.
- Applying that corrected reading would still pick τ = 1,000 (0.996 / 1.000 in the small buckets, lowest p95). So the choice is unchanged, but the paper must state the rule as written and the fallback.

The final runs (seeds 1, 2 × Zipf 1.0, 1.2) use τ = 1,000. ETA about 15-16 h.


### E8 — 2026-12-22 04:15 IST — First tuning results (seed 0, tune queries; NOT for reporting) and one exploratory condition

Run `results/c3/20261222-035732`. 795,048 docs, 200 tenants, Zipf 1.0. 3,238 own-tenant + 2,000 probe queries.

**Sanity checks passed.**
- exact SQL nDCG@10 = numpy exact (0.7838 = 0.7838), and exact recall is 1.000 in every bucket.
- Where the planner picked HNSW for 1-10% tenants, its recall equals `hnsw_strict_ef40` exactly (0.885), which is consistent with it using that plan at default settings.

**Observation that motivates an exploratory condition.**
- Under strict_order, recall for tenants under 0.1% is only about 0.71, with 2% under-filled.
- Raising max_scan_tuples from 20k to 100k barely helps (0.711 → 0.720).
- The pgvector README says iterative scans are also capped by `work_mem × hnsw.scan_mem_multiplier` (here 4 MB × 1). Hypothesis: the memory cap, not the tuple cap, binds.
- Added `x_hnsw_strict_ef40_mst100k_mem8` (multiplier 8) to the final runs, before they started. It is labelled exploratory, is not part of the Holm family, and will be reported separately as a diagnosis.

**Not interpreted further until the held-out runs.** Indicative only: the planner (H4) picks HNSW for some 0.1-1% tenants, giving recall 0.979 and p95 50 ms, where exact gives 1.000 and 35 ms.


### E7 — 2026-12-22 02:40 IST — Final-run protocol, fixed before any tuning result was read

**Written while tuning was still running.** I had seen only per-strategy wall times in the log, not recall or latency values.

**τ selection rule** (`c3_pipeline.select_tau`, tested in `tests/test_c3_pipeline.py`):
- Candidates: τ ∈ {1,000, 5,000, 20,000}, taken from the seed-0 tuning runs.
- Keep a τ only if `partition_default` mean recall@10 is ≥ 0.99 in every size bucket.
- Among those, pick the lowest p95 latency over all queries. If two are within 5%, pick the larger τ (fewer indexes).
- If none passes, fall back to the same rule over all candidates, and report that.

**Final runs.** Test-split ("report") queries only. Seeds {1, 2} × Zipf s {1.0, 1.2}, i.e. 4 runs, all 12 strategies, τ = the selected value.

**Deviation from E2 (D12), for time.** Timing reps go from 3 to 2, and probes from 20 to 10 per tenant. At about 15 min per strategy per run, the pre-registered 3 reps and 20 probes would need about 30 h on this laptop; the reduced setting needs about 14 h. Neither change affects which strategies or buckets are compared. Both reduce precision, which the CIs will show.

**Automation.** A second detached pipeline (`--stage final`) waits for the tuning pipeline to exit. It refuses to start unless the tuning stage logged "stage complete".


### E6 — 2026-12-22 — Tuning run failed at the index build; relaunched

- Quora was fully embedded at 23:31 IST (368.6 min). The scale-L pooled corpus has 795,048 docs. Tuning queries: 3,238 own-tenant + 2,000 probes.
- **Failure at 23:48.** The parallel HNSW build asked for a 4.29 GB shared-memory segment, but the container's `/dev/shm` is Docker's default 64 MB (`DiskFull: could not resize shared memory segment`). Loading the rows had worked (292 s).
- **Fix (D11).** Index builds now run with `max_parallel_maintenance_workers = 0` (serial, using backend memory, maintenance_work_mem 4 GB). The container is left unchanged.
  - The alternative, recreating the container with a larger `--shm-size`, would change the user's database container, so it was not done without asking.
  - Effect: a slower build, and build-time numbers are for a serial build. That must be stated if build times are reported.
- Relaunched at 00:25 IST (pipeline PID 23488).


### E5 — 2026-12-21 — Unattended pipeline (session drops)

The chat session dropped twice (08:57 and 12:59 UTC). The laptop did **not** sleep: there are no Kernel-Power sleep events, and the embedder process kept running. The drops are app/connection-side.

Work that must continue overnight now runs as a detached process, `ragbench.c3_pipeline` (started 18:41 IST, PID 35252). It:
- waits for the Quora embedder, and resumes it from its checkpoint if it died;
- keeps Windows awake with SetThreadExecutionState, without changing any power settings;
- runs the tuning stage. On seed 0 with tuning queries only, Zipf s=1.0, that is a shared table + partitions at τ=5,000, then partitions only at τ=1,000 and τ=20,000. It uses 2 timing reps and 10 probes per tenant.
- skips finished steps on re-run.

Status is in `RAG-Research/logs/c3_pipeline_tune.status`.

Added the strict_order ef_search sweep (40/100/200). Index builds now use maintenance_work_mem 4 GB and 7 parallel workers, because the ~795k × 768 vectors are 2.4 GB.

**Caveat.** Tuning-run latencies are taken while nothing else runs *only after* embedding ends. The ranking of settings, not their absolute times, is what tuning uses.


### E4 — 2026-12-21 — Scale-L embedding status; leakage-safe query roles for C3

**Embedding.**
- Done: FiQA (57,638 docs, 27.9 min) and TREC-COVID (171,332 docs, 155 min).
- Quora (522,931 docs) is resuming from its checkpoint at batch 64, at about 21 docs/s, ETA ~6 h.
- Batches of 256 made Ollama's runner fail intermittently (HTTP 400, "tokenize: connection refused"). Each failure cost about 31 s of retries before the batch was split, which dragged Quora to 14 docs/s.
- Embeddings are identical regardless of batch size: same model, same cache layout, normalised.

**Query roles (fixes a leak in the pre-registered protocol as first coded).**
- `c3.py --queries tune|report`. Tuning uses dev queries, else train. Datasets with only a test split (ArguAna, SCIDOCS, TREC-COVID) give a fixed, hash-chosen 30% of their test queries to tuning, and those are never reported.
- At most 1,000 queries per dataset and split (hash subsample, independent of the seed).
- The tenant layout is computed from the qrels of *all* loaded queries, so tune and report runs share the same layout logic.
- Test: `test_query_roles_never_overlap`.

**Data caveat found (state in the paper).**
- Keeping each query with its relevant docs forces large connected components into a single tenant. TREC-COVID's judged docs form **one component of 17,537 docs**, NFCorpus has one of 3,595, and SCIDOCS one of 1,951.
- So TREC-COVID and NFCorpus own-tenant queries always fall in large tenants. Small-tenant evidence comes from probe queries (recall vs exact) and from the other datasets' own-tenant queries.
- Report per-dataset query counts per size bucket.


### E3 — 2026-12-21 — C3 runner built; smoke runs at scale S (NOT reportable)

**Setup.** `eval/ragbench/c3.py`; tests in `eval/tests/test_c3.py`:
- numpy exact top-k vs brute force;
- recall known answers, including ties;
- a Postgres test that the exact SQL has recall 1.0 and every forced plan is the intended one (`hnsw` / `btree` / `seq`), that no row from another tenant is ever returned, and that partition pruning works.

All C3 tests pass. Smoke runs: 43,147 docs, 200 tenants, Zipf s=1.0, seed 0 (the *tuning* seed), 400 sampled queries (160 own-tenant + 240 probes), 3 timing repetitions, HNSW m=16 and ef_construction=64. Runs: `results/c3/20261221-130430` (client timing; invalid) and `results/c3/20261221-132209` (server timing).

**Bug found and fixed (D10).** The first smoke run showed a flat ~44 ms per query for *every* strategy.
- Diagnosis: on this Windows → WSL → Docker port relay, any request whose payload exceeds a few KB costs ~44 ms. `select 1` takes 0.27 ms, while a 9 KB vector literal alone takes 44 ms.
- This is a transport artefact, not Postgres.
- Latency is now Planning + Execution Time from `EXPLAIN (ANALYZE, TIMING OFF)`, and the plan used is recorded per query.
- Limitation to state: client/network time is excluded.

**Smoke picture** (indicative only: tuning seed, 43k docs, small n, and only 1 tenant in the ≥10% bucket):

| Strategy | recall@10, tenants <0.1% | recall@10, 0.1-1% | under-filled (<1%) | p50 ms (<0.1%) | own-tenant nDCG@10 |
|---|---:|---:|---:|---:|---:|
| exact (B-tree + sort) | 1.000 | 1.000 | 0 | 0.45 | 0.7721 |
| shared HNSW, iterative off, ef 40 (pre-1.0 behaviour) | 0.016 | 0.042 | 100% | 0.76 | 0.7068 |
| shared HNSW, iterative off, ef 200 | 0.036 | 0.097 | ~99% | 2.42 | 0.7631 |
| shared HNSW, strict_order (1.0 default), ef 40 | 0.917 | 0.955 | 0 | 37.3 | 0.7725 |
| shared HNSW, relaxed_order | 0.928 | 0.975 | 0 | 37.7 | 0.7732 |
| planner, no forcing | 1.000 | 1.000 | 0 | 0.37 | 0.7721 |
| LIST partition per tenant, HNSW if ≥1,000 docs | 1.000 | 1.000 | 0 | 0.26 | 0.7723 |

**Reading (hypotheses only; nothing here is a result).**
- H1 is strongly supported at S. Without iterative scan, small tenants get almost nothing back, and own-tenant nDCG drops by 0.065.
- H2 is supported at S. The 1.0 default restores ~0.92-0.96 recall with no under-fill, but costs ~60-80x the latency of an exact scan for small tenants.
- H3: own-tenant nDCG barely moves under strict_order (+0.0004), but this rests on 160 queries.
- H4 is *not* supported at S. The planner always chose the B-tree + exact sort, which was the right choice at 43k docs. Scale L is needed: the planner's choice changes with table size.
- `partition_forced` shows ~18 ms on small partitions that have no index. That is `enable_seqscan=off` inflating planning across 200 partitions: a diagnostic artefact, not a strategy to report.
- Dead ends to remember: the ≥10% bucket has one tenant, so its CI is degenerate. The final design must report tenant counts per bucket and use s=1.2 as well.

**What could still be wrong.**
- Docker shares CPU with Ollama embedding (running in parallel during these smoke runs). Latency for the real runs must be measured with nothing else running.
- shared_buffers is 128 MB while the HNSW index is 176 MB, so the index does not fit in shared buffers. At scale L the index will be several GB, so this setting matters and must be stated (planned: also run with shared_buffers set to fit, as a sensitivity check).

**Next.** Embedding scale L (FiQA, TREC-COVID, Quora; approved 2026-12-21, running, ~22 docs/s, ETA a few hours). Then: tune τ, ef_search and max_scan_tuples on seed 0 at scale L; final runs on seeds 1-2 with s ∈ {1.0, 1.2}, nothing else running on the laptop.


### E2 — 2026-12-21 — C3 tenant-filter study: novelty check and pre-registration (nothing run yet)

**Setup.** Commit `fb4027f` + this change. pgvector 1.0.0 (CHANGELOG: released 2026-12-08). Container defaults read from the server: `hnsw.iterative_scan = strict_order`, `hnsw.ef_search = 40`, `hnsw.max_scan_tuples = 20000`, `ivfflat.iterative_scan = off`.

**Novelty check.**
- *Verified:* Amanbayev, Tsan, Dang, Rusu. "Filtered Approximate Nearest Neighbor Search in Vector Databases: System Design and Performance Analysis." arXiv:2602.11443 v1, 11 Feb 2026, cs.DB. No venue yet. Artifacts are at github.com/aabylay/ANN-benchmark-HQ.
  - It covers: FAISS, Milvus and pgvector 0.8.1 (git main) on PG16; HNSW and IVFFlat; scalar range filters at 0.03-50% selectivity on its own MoReVec dataset (768-d gte-base); ef_search and probes sweeps.
  - Its pgvector finding: the planner often picks approximate index scans when an exact scan would give perfect recall at comparable latency.
  - From an agent's reading of the HTML, *not verified by me*: it does **not** cover iterative index scans, tenants or skewed tenant sizes, partial indexes, or partitioning.
- *Verified (pgvector README and CHANGELOG, master):*
  - Iterative index scans arrived in 0.8.0 (2024-10-30). 1.0.0 enables them by default for HNSW.
  - The README itself recommends partial indexes for a few filter values, `PARTITION BY LIST` for many, and partitioning or separate tables for multitenancy.
  - So "use partitions for tenants" is documented advice. Our contribution must be *measuring* it, not recommending it.
- *Verified 2026-12-23 by the related-work thread (DOI resolves):* Curator: Efficient Indexing for Multi-Tenant Vector Databases (Jin et al., arXiv:2401.07119, 2024), a new index structure for multi-tenancy, not a pgvector study. Also unverified: Filtered-DiskANN and ACORN (to check).
- *Gap as it stands:* **[Outdated 2026-12-23: Singhal 2026, Ushno 2026 and Shin 2026 (blog) each cover part of this; see R3 and E12.]** no published measurement, as far as this search shows, of tenant-size-dependent recall, under-fill and **task-level nDCG** across pgvector filtering strategies, including the 1.0 default. This is a thin but real gap. It is publishable only if the measurements are careful and the guidance is concrete.

**Data.**
- Pooled corpus = SciFact + NFCorpus + ArguAna + SCIDOCS (ids prefixed by dataset): 43,147 docs, 3,024 test queries.
- Tenants: `ragbench/tenants.py`. T = 200 tenants with Zipf exponent s ∈ {1.0, 1.2}, seeds {0, 1, 2}. A query and all its relevant docs share a tenant (union-find), and tenants are filled by deficit-weighted sampling. Tested in `tests/test_tenants.py` (5 tests).
- Dry run at s=1.0: tenant sizes range from 34 to 7,001 docs. Tenants by corpus share: 39 under 0.1%, 145 at 0.1-1%, 15 at 1-10%, 1 at 10% or more. Queries: 79 / 926 / 1,654 / 365. At s=1.2: 98 / 87 / 13 / 2 tenants and 162 / 563 / 1,276 / 1,023 queries.
- Scale L (pending approval, D9): add FiQA, TREC-COVID and Quora from the BEIR server, about 0.8M docs.

**Strategies compared (all return the top 10 within the querying tenant):**
1. `exact`: B-tree on tenant_id, then exact distance sort. This is the ground truth and baseline. It is cross-checked against a numpy brute force; agreement must be 1.0.
2. `hnsw_post`: shared HNSW with `iterative_scan = off` (pre-1.0 default behaviour).
3. `hnsw_strict`: shared HNSW with `strict_order` (the 1.0 default). `hnsw_relaxed` uses `relaxed_order`.
4. ef_search ∈ {40, 100, 200} and max_scan_tuples ∈ {20k, 100k}, for 2 and 3.
5. `partial`: per-tenant partial HNSW for tenants above size threshold τ, exact for the rest.
6. `partition`: `PARTITION BY LIST (tenant_id)`, HNSW per partition above τ.
7. `planner`: no forcing, letting Postgres choose. This shows what an unconfigured app gets.

**Questions, hypotheses, falsification.** Fixed now, before any run.
- Q1. Does a shared HNSW without iterative scan lose results for small tenants?
  - H1: for tenants under 1% of the corpus, mean recall@10 vs exact is below 0.9 and more than 10% of queries return fewer than 10 rows.
  - Falsified if recall@10 ≥ 0.95 in every size bucket.
- Q2. Does the 1.0 default (`strict_order`) close that gap, and at what cost?
  - H2: recall@10 ≥ 0.95 in all buckets, but the p95 latency for the smallest bucket is higher than `exact`.
  - Falsified if `strict_order` is both ≥ 0.95 recall and no slower than exact in every bucket. That would mean the default is simply fine, which is itself a reportable result.
- Q3. Do ANN misses matter for the task?
  - H3: the nDCG@10 drop vs exact is smaller than the recall@10 drop, because missed neighbours are mostly non-relevant.
  - Reported as a paired difference with CIs. Either sign is a finding.
- Q4. Does the planner choose well?
  - H4: for small tenants the planner picks the HNSW index although exact is at least as fast with recall 1.0, replicating 2602.11443 in the tenant setting.
  - Falsified if the plan chosen is never dominated (on both recall and latency) by another plan.
- Q5. Does a size-aware configuration (exact below τ, index above τ) match the best single strategy on recall at lower p95 latency?
  - Framed as a guideline, not a method.
  - Falsified if no τ beats the best fixed strategy on the dev split.

**Metrics.** recall@10 against exact filtered kNN (all tenants, using probe queries); under-fill rate (rows < 10); nDCG@10 with the original qrels (own-tenant queries); latency p50/p95 per query (3 warm repetitions, median of repetitions); index build time and size. Everything is reported by size bucket.

**Leakage and tuning.** ef_search, max_scan_tuples and τ are tuned on split seed 0 using its train/dev queries (the BEIR train split where it exists, otherwise a fixed 30% of queries per dataset). Results are reported on seeds 1 and 2 using test queries only. Nothing is tuned on a reporting seed.

**Statistics.** Per-query values; cluster bootstrap over tenants (10k resamples); paired cluster sign-flip tests vs `exact` and vs `hnsw_strict`; Holm over the pre-declared family (strategies × buckets × {recall, nDCG}); effect sizes as mean differences and d_z. Latency comparisons use ratios of medians with bootstrap CIs. "Significant" and "matters" are separated: a recall loss under 0.01 or a latency difference under 1 ms is called negligible regardless of p.

**What could go wrong (to check before trusting numbers).**
- Docker on WSL adds latency noise.
- Cold vs warm buffers: shared_buffers is only 128 MB. Report the setting and pre-warm.
- The planner may ignore forced plans. Verify each condition with `EXPLAIN (ANALYZE, BUFFERS)` on a sample.
- At 43k docs, exact scans are fast enough that H2 and H4 may be trivially true, so scale L is needed before drawing conclusions.

**Next step.** Implement `ragbench/c3/` (load embeddings into pgvector, the strategies, the probe-query runner, EXPLAIN checks) with a known-answer test against numpy. Run scale S end to end. Scale L only after approval.

---

### E1 — 2026-12-21 — Lifecycle re-run after the nDCG fix; Step 0 review

**Question.** Are the corrected lifecycle numbers usable, and can v0 answer "does anything beat BM25 among active documents?"

**Setup.** Commit `d957f9f` + per-query output (committed in `fb4027f`; the run manifest says `git_dirty` because of that change only). nomic-embed-text, convex alpha and recency hyper-parameters tuned on 636 train queries (split by article). Test: 271 queries (162 changed / 109 stable) from 39 / 28 articles. Run: `eval/RAG-Research/results/lifecycle-v0/20261221-104411`.

**Checks.**
- Known-answer test (hand-computed nDCG 0.5, StaleAbove 1, StaleRate 0.2).
- Independent `ranx` cross-check with 50 foreign-split qrels.
- 40/40 tests pass, including Postgres.

**Result** (95% CIs, cluster bootstrap over articles):

| Method / scope | Changed nDCG@10 | Latest@1 | StaleAbove |
|---|---:|---:|---:|
| BM25 / all | 0.813 [0.773, 0.854] | 0.605 [0.530, 0.684] | 0.302 [0.239, 0.365] |
| Dense / all | 0.708 [0.659, 0.758] | 0.432 [0.354, 0.516] | 0.401 [0.331, 0.470] |
| Convex+recency / all | 0.963 [0.940, 0.982] | 0.907 [0.852, 0.956] | 0.012 [0.000, 0.032] |
| BM25 / active | 0.990 [0.980, 0.998] | 0.975 [0.951, 0.994] | 0 |
| Convex+recency / active | 0.981 [0.963, 0.995] | 0.951 [0.903, 0.987] | 0 |

Holm-corrected paired tests (cluster sign-flip permutation, 7 comparisons):
- Recency vs none, all scope, Latest@1: +0.340 (p=0.0007, d_z 0.71).
- BM25-active vs convex+recency-all, Latest@1: +0.068 [+0.025, +0.122] (p=0.028).
- Recency within active, nDCG@10: −0.009 (p=0.99).

**Interpretation.**
- v0 cannot test the decisive question:
  - Ceiling: active nDCG is 0.99.
  - Lexical leakage: in 50.3% of changed queries the gold covers the query tokens strictly better than every stale version. This explains the tuned convex alpha of 0.1.
  - Label noise: 4 spot checks found 1 real fact update, 1 parser artefact, 1 misaligned passage and 1 rewording.
- C2 trap: changed-query golds are recent passages by construction. Age features in a learned model would learn the construction.
- Novelty (web search; TemporalWiki verified. **Update 2026-12-23:** HoH is confirmed as ACL 2025 long papers (10.18653/v1/2025.acl-long.301), FRESCO as Findings of EMNLP 2026, VersionRAG as arXiv only. 'EvolvingQA, arXiv 2311.08106' is Kim et al. 2024, "Carpe diem: On the Evaluation of World Knowledge in Lifelong Language Models", NAACL 2024, 10.18653/v1/2024.naacl-long.302, not read in full):
  - HoH (arXiv 2503.04800; possibly ACL 2025) and FRESCO (arXiv 2604.14227) already build outdated-information retrieval benchmarks from Wikipedia revisions.
  - VersionRAG (arXiv 2510.08109) covers versioned documents.
  - TemporalWiki (Jang et al., EMNLP 2022, doi 10.18653/v1/2022.emnlp-main.418) is the lineage.

**Decision.** D4, D5, D6.

**Next step.** C3 (E2). The lifecycle query rebuild stays planned at lower priority. Its pre-registered plan:
- Generation: qwen3:8b, thinking off, temperature 0, sees both stale and latest. It first classifies the change (fact update / rewording / formatting artefact / different passage), then writes one natural question for fact updates.
- Filters: no old or new value in the question; longest shared n-gram with the gold under 5; answerable from the gold; answer from the stale passage is the old value or "not stated".
- Human check: 100 items (50 changed, 50 stable). A second annotator labels 50 for kappa.
- Hypotheses:
  - H0: at least 85% of items pass the human check and kappa ≥ 0.6.
  - H1: all-scope StaleAbove ≥ 0.15 with the CI excluding 0.10.
  - H2: the active-scope ceiling breaks (BM25 nDCG < 0.9) and dense/convex ≥ BM25.
  - H3: learned fusion without absolute-age features beats the best tuned baseline among active docs by ≥ 0.02 nDCG@10 (Holm p < 0.05, temporal split). Otherwise we report the null.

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
| D6 | 2026-12-21 | **Working assumption (not yet confirmed by Avanish):** lifecycle becomes a supporting finding. C3 is the next main experiment | v0 is at ceiling and lexically leaky (E1). HoH/FRESCO cover the benchmark idea | Awaiting confirmation |
| D7 | 2026-12-21 | C3 tenants are synthetic: pooled BEIR corpora split into Zipf-sized tenants, with each query's relevant docs kept in its tenant | No real tenant data. Keeps the qrels valid | Adopted (E2) |
| D8 | 2026-12-21 | C3 runs on pgvector 1.0.0, pinned by image digest. 1.0 turned on HNSW iterative scan by default (`strict_order`) | The default behaviour is what users get. Record it exactly | Adopted |
| D9 | 2026-12-21 | C3 at two scales: S = 43k pooled BEIR docs (cached) for the pipeline and known-answer checks; L = about 0.8M docs for the reported results | 43k is too small for ANN behaviour to matter. Embedding throughput is 36 docs/s at batch 256, so L needs about 4-6 h of GPU time | L needs approval for dataset downloads and GPU time |

## Claims to evidence

Status: ✅ supported · ⚠️ partly / fragile · ❌ unsupported or refuted · ⏳ not yet tested.

| # | Claim (draft wording) | Evidence | Status |
|---|---|---|---|
| K1 | Our BM25 matches published BEIR numbers | Week 2 SciFact/NFCorpus runs vs the BEIR paper table (citation to verify) | ✅ |
| K2 | Hybrid (RRF/convex) beats the best single retriever on SciFact and ArguAna; gains on NFCorpus and SCIDOCS are negligible | `eval/summary.md` Week 4 table. Paired tests exist for SciFact; **CIs are needed for all four** | ⚠️ |
| K3 | The app's default PostgreSQL FTS (OR + ts_rank_cd) is far below BM25. ts_rank with length normalisation closes most of the gap | Week 3/4 runs on 4 datasets | ⚠️ needs CIs |
| K4 | Oracle per-query routing beats tuned convex fusion by only about 0.03 nDCG@10 | Oracle analysis, SciFact/NFCorpus | ✅ (an upper bound, not a method) |
| K5 | Without deactivation, stale versions outrank the current one in 30-40% of changed queries | lifecycle-v0 re-run: StaleAbove BM25 0.302 [0.239, 0.365], dense 0.401 [0.331, 0.470] | ⚠️ cloze queries, noisy labels |
| K6 | Soft-deactivation beats recency decay; recency adds nothing on top of deactivation | Latest@1 +0.068 [+0.025, +0.122], Holm p=0.028; recency in active scope −0.009 (n.s.) | ⚠️ same caveat |
| K7 | Learned lifecycle-aware fusion beats tuned baselines among active documents | — | ⏳ untestable on v0 (ceiling) |
| K8 | Tenant filtering on shared HNSW loses recall for small tenants; pgvector 1.0 iterative scan changes this at a latency cost | — | ⏳ E2 pre-registered |
| K9 | Hash-diff incremental re-embedding saves X% embedding cost at ≤Y nDCG change | — | ⏳ |
| K10 | Cross-encoder reranking does not help on SciFact | MiniLM-L6, depth 50: 0.695 vs RRF 0.734 | ❌ for now: one weak model; the setup must be checked first |

## Reviewer's hit list

| # | Likely objection | Our answer / the experiment that answers it | State |
|---|---|---|---|
| R1 | "The lifecycle benchmark duplicates HoH/FRESCO." | Lifecycle demoted to a supporting finding (D6). Cite them as lineage. Our angle is the local app with no version linkage + soft-deactivation | Open: needs related-work text |
| R2 | "Synthetic cloze queries favour BM25; labels are noisy." | Query rebuild with LLM + automatic filters + 100-item human check with kappa (plan in E1) | Open |
| R3 | "Filtered ANN is already studied (Curator, arXiv 2602.11443, Filtered-DiskANN, ACORN)." | Our study is tenant-specific (Zipf sizes), on pgvector 1.0 defaults, and measures task quality (nDCG), not only ANN recall. Partial indexes and partitions are covered; 2602.11443 does not cover iterative scan, tenants, or partitions | Open: E2 |
| R4 | "43k documents is too small for ANN conclusions." | Scale L, about 0.8M docs (D9) | Needs approval |
| R5 | "Synthetic tenants are not real tenants." | Three Zipf exponents and 3 seeds. State as a limitation. Also report dataset-as-tenant (a natural domain split) | Planned |
| R6 | "One embedder (nomic) only." | Add a second embedder for the main tables | Open: needs a model download |
| R7 | "No significance testing on BEIR tables." | Add cluster/paired bootstrap + Holm to `run_baselines` outputs for all 4 datasets | Open |
| R8 | "Latency on a laptop in Docker is not reproducible." | Report medians and p95 over repeated warm runs, pin the image digest, publish the scripts, state the hardware | Planned in E2 |
| R9 | "Hash-diff re-embedding is standard practice (indexing APIs)." | Claim only the measurement: cost saved vs quality change under chunk-boundary shift | Open |
| R10 | "The reranker negative result is a setup bug." | Re-check against the published MiniLM result; try bge-reranker-base | Open |

---

## Entries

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
- *Unverified (search result only):* Curator: Efficient Indexing for Multi-Tenant Vector Databases (Jin et al., arXiv:2401.07119, 2024), a new index structure for multi-tenancy, not a pgvector study. Also unverified: Filtered-DiskANN and ACORN (to check).
- *Gap as it stands:* no published measurement, as far as this search shows, of tenant-size-dependent recall, under-fill and **task-level nDCG** across pgvector filtering strategies, including the 1.0 default. This is a thin but real gap. It is publishable only if the measurements are careful and the guidance is concrete.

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
- Novelty (web search; HoH and FRESCO **unverified**, TemporalWiki verified):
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

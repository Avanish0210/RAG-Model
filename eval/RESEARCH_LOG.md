# Research log

Running log of decisions, evidence and open risks. Newest first. Numbers point to result folders under `RAG-Research/results/`.

---

## 2026-12-21 — Step 0 review, lifecycle re-run, query-rebuild plan

### State found

| Item | State |
|---|---|
| `fix/lifecycle-ndcg-scope` | Already merged into `main` (d957f9f). No local branch left. |
| `fix/keyword-ts-rank` | Already merged (7b61d3e, PR #5). The context pack said it was open; it is not. |
| Tests | 31 passed, 7 skipped (Postgres tests: `BENCH_TEST_PG_DSN` not set, Docker daemon not running). Now 33 passed with 2 new tests. |
| Ollama models | `qwen3:8b` (5.2 GB), `qwen2.5vl:3b`, `qwen3-vl:2b-instruct`, `nomic-embed-text`. No reranker or second embedder. |
| Wikipedia snapshot cache | Present (`RAG-Research/cache/wiki_snapshots`), so the benchmark can be rebuilt offline. |
| Uncommitted | `.env.example` (yours, untouched). |

### Done today

1. **Known-answer tests for lifecycle metrics** (`tests/test_lifecycle.py`): a hand-computed case (gold at rank 3 gives nDCG 0.5, StaleAbove 1, StaleRate 0.2) and an independent `ranx` cross-check with 50 foreign-split qrels. Both pass, so the scope fix is correct.
2. **Runner writes `per_query.csv`**, so paired tests are possible.
3. **`ragbench/lifecycle/stats_lifecycle.py`**: cluster bootstrap CIs over *articles* and a cluster sign-flip permutation test with Holm correction. Per-query bootstrap would overstate precision, because the 162 changed test queries come from only 39 articles.
4. **Re-ran lifecycle-v0** → `results/lifecycle-v0/20261221-104411` (manifest included). `summary.md` is updated, and the old nDCG values are marked invalid.

### Re-run results (test, 162 changed / 109 stable queries, 39 / 28 articles)

| Method / scope | Changed nDCG@10 | Latest@1 | StaleAbove |
|---|---:|---:|---:|
| BM25 / all | 0.813 [0.773, 0.854] | 0.605 [0.530, 0.684] | 0.302 [0.239, 0.365] |
| Dense / all | 0.708 [0.659, 0.758] | 0.432 [0.354, 0.516] | 0.401 [0.331, 0.470] |
| Convex+recency / all | 0.963 [0.940, 0.982] | 0.907 [0.852, 0.956] | 0.012 [0.000, 0.032] |
| BM25 / active | 0.990 [0.980, 0.998] | 0.975 [0.951, 0.994] | 0 |
| Convex+recency / active | 0.981 [0.963, 0.995] | 0.951 [0.903, 0.987] | 0 |

Holm-corrected paired tests: recency vs no recency in the all scope gives Latest@1 +0.340 (p=0.0007). BM25-active vs convex+recency-all gives +0.068 [+0.025, +0.122] (p=0.028). Recency within the active scope gives -0.009 (n.s.).

### Diagnosis: v0 cannot answer the decisive question

- **Ceiling.** Active nDCG@10 is 0.99 and stable nDCG@10 is 0.98. No method can show a gain over BM25 here, so the step 2 question ("does anything beat BM25 among active docs?") is untestable on v0.
- **Lexical leakage.** Cloze queries copy the gold sentence. In 50.3% of changed queries the gold passage covers the query tokens strictly better than every stale version. This explains why tuned convex alpha is 0.1 (90% BM25) and why BM25 leads.
- **Label noise.** Spot checks of 4 random changed items: 1 parser artefact (italic words stripped, no content change), 1 misaligned passage (the "stale" text is a different paragraph), 1 rewording with no fact change, and 1 real fact update. That is a sample of 4, not an estimate, but it is enough to say the labels need validation.
- **Construction bias (affects C2).** Changed-query golds are by construction passages with a recent `first_seen`. A learned model given `first_seen`/age features could learn the benchmark's construction, not a real signal. Any C2 experiment must either exclude age features in the active scope or show the effect on a benchmark built differently.

### Novelty check (web search 2026-12-21; titles and venues still need verifying by you)

The lifecycle benchmark idea is **largely already done**:
- HoH: "A Dynamic Benchmark for Evaluating the Impact of Outdated Information on Retrieval-Augmented Generation", arXiv 2503.04800, apparently ACL 2025 (2025.acl-long.301, **unverified**). It builds from Wikipedia snapshots, uses diff + LLM verification of factual changes, and has a search engine holding current and outdated docs.
- FRESCO: re-rankers vs historical Wikipedia revisions with recency-seeking queries, arXiv 2604.14227 (**unverified** details).
- VersionRAG: version-aware RAG for evolving documents, arXiv 2510.08109 (**unverified** details).
- TemporalWiki (Jang et al., EMNLP 2022, doi 10.18653/v1/2022.emnlp-main.418): verified via ACL Anthology. Snapshot diffs, but for LM training rather than retrieval.
- EvolvingQA, arXiv 2311.08106 (**unverified** details).

C3 overlaps with "Filtered Approximate Nearest Neighbor Search in Vector Databases: System Design and Performance Analysis", arXiv 2602.11443 (FAISS/Milvus/pgvector; reports pgvector planner misestimates and IVFFlat vs HNSW at low selectivity; **unverified** details). There is also an open-source pgvector-filterbench tool. A tenant-specific study (skewed tenant sizes, iterative scan modes, partial indexes and partitions, recall vs latency vs tenant share) is still open as far as this search shows, but the margin is thinner than assumed.

C4 (hash-diff incremental re-embedding) is standard practice in indexing frameworks (for example LangChain's indexing API record manager; **verify** before citing). Its contribution can only be measurement (cost saved vs retrieval change when chunk boundaries shift), not the mechanism.

### Decision proposed (needs your call): reposition lifecycle

Keep the lifecycle work as a *supporting* finding, not a headline contribution:
"In a local app without version linkage, naive re-ingestion puts stale text above current text in 30-40% of changed queries. Soft-deactivation removes this. Recency decay recovers most of it when versions cannot be linked." Cite HoH/FRESCO as the benchmark lineage.
The paper's weight then moves to C3 (tenant filtering on pgvector, measured carefully) + C5 (baselines, including the PG FTS finding) + C4 as a measured cost study.

### Query-rebuild plan (pre-registered; not run yet)

**Question.** With natural, validated questions, does v0's picture survive: (a) stale crowding without deactivation, and (b) BM25 ≥ dense/hybrid among active docs?

**Generator.** `qwen3:8b` via Ollama (best installed; fits the 6 GB GPU with partial offload), thinking off, JSON output, temperature 0, fixed seed. For each candidate pair it sees *both* the stale and the latest passage:
1. Classify the change: `fact_update` / `rewording` / `formatting_artifact` / `different_passage`. Only `fact_update` items continue.
2. Write one natural question whose answer is the new value. The question must not contain the old or new value, and must not copy 5 or more consecutive words from either passage.
Stable controls get the same question prompt on unchanged passages.

**Automatic filters** (each item must pass all):
- No answer leakage: neither the old nor the new value tokens appear in the question (string check).
- Overlap cap: longest common word n-gram with the gold is under 5.
- Answerable from gold: a separate call answers from the latest passage only, and the answer must contain the new value.
- Change-sensitive: answering from the stale passage must give the old value, or "not stated" (otherwise the question does not discriminate versions).

**Human validation.** A stratified random sample of 100 items (50 changed, 50 stable) from the test split. Labels: natural? answerable from gold? leaks answer? change-sensitive? (changed items). You label all 100. A second person labels 50 for Cohen's kappa. I can pre-label, but I am not an independent annotator, so my labels cannot count toward agreement.

**Hypotheses and falsification**
- H0 (validity gate): at least 85% of auto-accepted items pass all human checks, and kappa is at least 0.6. If this fails, fix the generator before running any retrieval.
- H1: stale crowding is real, not a cloze artefact. BM25 and dense all-scope StaleAbove are at least 0.15 with the CI excluding 0.10. Falsified if StaleAbove falls under 0.10. In that case the lifecycle story shrinks to a footnote.
- H2: the lexical advantage was an artefact. On natural questions, the active-scope ceiling breaks (BM25 nDCG@10 < 0.9), and dense or convex ≥ BM25 on active Latest@1. Falsified if BM25 still leads by a CI-excluded margin.
- H3 (step 2, decisive): a learned fusion model (lifecycle features without absolute age, tuned on train articles, temporal split by revision date) beats the best tuned baseline among active documents by at least 0.02 nDCG@10 (Holm p < 0.05, cluster bootstrap). Otherwise we report the null result.

**Scale and cost.** About 1,500 to 2,000 candidates from the cached snapshots (raise the per-article caps), 3 LLM calls each. Estimated 3 to 5 hours on your GPU, so run it overnight. Temporal split: train on articles and revisions up to 2025-06, test after (to be fixed in code before generation).

**Hit list seed (reviewer objections):** see the Step 0 review in the thread.

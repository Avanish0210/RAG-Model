
---

## 5 Supporting studies

These two studies come from the same application and the same harness. They fix the retrieval baselines that the tenant study assumes, and they test one design choice for documents that change. Both are smaller in scope than Sections 3-4, and we report them with their limits.

### 5.1 Retrieval baselines

On four BEIR collections we compare BM25, dense retrieval with nomic-embed-text (exact search, no ANN error), reciprocal rank fusion, and a convex combination of normalised scores whose weight is chosen by cross-validation on training queries only. We also measure the full-text search the application shipped with: PostgreSQL `ts_rank_cd` over an OR query, and `ts_rank` with length normalisation (Table 6). Our BM25 reproduces the published BEIR values (K1).

| Run | SciFact | NFCorpus | ArguAna | SCIDOCS |
|---|---:|---:|---:|---:|
| BM25 | 0.679 | 0.319 | 0.363 | 0.156 |
| Dense (nomic) | 0.702 | 0.342 | 0.396 | 0.200 |
| RRF | 0.734 | 0.356 | 0.400 | 0.194 |
| Convex, weight by CV | **0.742** | **0.360** | **0.407** | **0.205** |
| PostgreSQL ts_rank, normalised | 0.598 | 0.304 | 0.249 | 0.123 |
| PostgreSQL OR + ts_rank_cd | 0.320 | 0.237 | 0.073 | 0.029 |

*Table 6. nDCG@10 on BEIR test queries (`results/beir_analysis/beir_stats.md`, E13). 95% query-bootstrap CIs are in the results file.*

Convex fusion beats the best single retriever (dense) significantly, and by more than 0.01, on SciFact (+0.040 [+0.017, +0.062]), NFCorpus (+0.019) and ArguAna (+0.011). On SCIDOCS the gain is +0.005, neither significant nor large enough to matter. RRF never beats dense significantly after Holm correction over 32 tests. The application's default full-text search is far below BM25 (−0.08 to −0.36). Length normalisation closes 61-82% of that gap but stays significantly below BM25 on three of four collections (K2, K3). Practically: the fused baseline is the right one, and a PostgreSQL-only lexical retriever needs care before it is used as the lexical side of the fusion.

### 5.2 Outdated document versions

The application re-ingests documents when they change but stores no link between versions. We built a test collection from Wikipedia revisions (lifecycle-v0): 1,032 query items over the current and older versions of popular articles, with changed items whose answer lies in the newest version. We compare keeping every version against soft-deactivating superseded ones, with and without recency decay. CIs are clustered by article because 162 test queries come from 39 articles (D5).

Without deactivation, a stale version outranks the current one for 30% (BM25) to 40% (dense) of changed queries (StaleAbove 0.302 [0.239, 0.365] and 0.401 [0.331, 0.470]). Recency decay over all versions recovers much of this (+0.340 Latest@1, Holm p = 0.0007). Searching active versions only does better still: BM25 over active versions beats tuned fusion with recency over all versions by +0.068 Latest@1 [+0.025, +0.122] (Holm p = 0.028). Within active versions, adding recency changes nothing (−0.009 nDCG@10, not significant) (E1, K5, K6).

These results carry two caveats, which is why we keep them as a supporting finding. The v0 queries are cloze-style and lexically leaky: in half of the changed queries the current passage covers the query's words strictly better than every stale one. And the active-version scores are at ceiling (BM25 nDCG@10 0.99), so v0 cannot say whether any method beats BM25 among active documents.

We tried to rebuild the queries to remove both problems (lifecycle-v1, E17, E18, E22). A local LLM (qwen3:8b) classified each change between an old and the current passage and wrote one natural question per fact update, and automatic filters removed questions that leaked the answer, copied the gold passage, or could not be answered from it. Of 586 changed passages, the model labelled 418 as fact updates and 160 yielded a question that passed the filters. An automatic pre-check of a 100-item sample, done with an AI model and not by people, accepted only 20 of 50 changed items: many "updates" were added detail, extra precision or format changes, and some questions did not name their subject. Stricter filters left 49 changed items, 16 of them in the test split, too few to test whether the rebuilt queries change the conclusions above. We therefore did not carry out the pre-registered human check (100 items, two annotators, kappa), and we report no results on the rebuilt queries.

The attempt gives one negative finding, with a strong caveat. By this pipeline, only about a tenth of the passages that changed between Wikipedia snapshots (roughly 64 of 586, if the pre-check acceptance rate holds for all 160 candidates) yield a usable question of the form "what is the current value of X". This figure rests entirely on model output and automatic filters, with no human validation. It suggests that revision-based benchmarks of outdated information need careful filtering of what counts as a change of fact.

---

## 6 Discussion and guidance

**Choose by tenant size, and do not rely on the planner default for tenant filters.** Our results support a simple rule for a shared PostgreSQL table. Figure 1 summarizes recall by tenant size and Figure 2 latency against tenant size.

![Figure 1. Recall@10 against exact search by tenant-size group, for the shared index with post-filtering and with the pgvector 1.0 iterative scan (forced), the planner default and per-tenant partitions. Mean of per-tenant means over four runs per embedder. Solid lines use all queries, dashed lines only each tenant's own queries.](figures/fig1_recall_by_size.png)

![Figure 2. Per-tenant p95 server latency against tenant size in held-out run H-a (one point per tenant and strategy; dotted lines at 20, 50 and 100 ms).](figures/fig2_latency_vs_size.png)

| Tenant size (share of corpus here) | What to use | Evidence |
|---|---|---|
| Up to a few thousand documents (< 0.1%-1%) | Exact scan, or half-precision exact scan; the planner already chooses exact for the smallest tenants | Recall 1.0; p95 under 10 ms with halfvec up to 1% (Table 4) |
| Up to the size where the exact scan reaches the latency budget (here about 12-18k documents for 100 ms, 40-55k with halfvec) | Half-precision exact scan | Recall 1.0; median latency 0.17-0.34× exact |
| Above that | Per-tenant partitions, or per-tenant partial indexes when the schema cannot be partitioned | Recall ≥ 0.92 (≥ 0.98 nomic), p95 a few ms (Section 4.4) |
| Never, for small tenants | A forced shared index under the 1.0 default | Recall 0.56-0.63, 11-31× exact median latency, up to 23% of queries short at s = 1.2 |

This agrees with Singhal's ladder (exact, then half precision, then partitioning), with two refinements. First, the half-precision scan reached 100 ms at about 40,000-55,000 documents on our laptop, about a third of the 145,000 vectors Singhal reports, so the limit depends on the hardware; in our held-out test, however, this difference did not change which tenants were served (see below). Second, the exposure under the defaults is not where one might expect. The planner protects the smallest tenants; it is the 0.1-10% tenants that it sends to the shared index.

**A held-out test of the rule (pre-registered, E23-E25, E29).** We fitted the size limits of the exact and half-precision scans on earlier runs (a straight line in log latency against log size), fixed them, and applied the resulting ladder to two new runs with different seeds, Zipf exponents and collections (795,048 and 272,117 documents). A tenant counts as served if its mean recall@10 is at least 0.98 and its p95 latency is within the budget. At a 50 ms budget the fitted rule served 94.0% and 99.0% of the 200 tenants (Figure 3). Partitions for every tenant served 97.5% and 98.0%, and Singhal's fixed ladder 96.5% and 99.5%. Our pre-registered hypothesis that the fitted rule would serve at least 95% and match every competitor is therefore falsified. Most of its failures are latency failures for tenants of about 22,000-39,000 documents, where latency grows faster than the straight-line fit predicts, so the fit sets the half-precision limit too high. Thresholds read directly from the calibration data (a change we made after calibration, so exploratory) served 96.5% and 99.5%, the same as Singhal's ladder. The pgvector 1.0 planner default served only 79.0% and 86.0%, failing mostly on recall. The practical conclusion is that any size-aware choice, or partitions for all tenants, is adequate here, that measuring the limits on one's own machine did not improve on Singhal's fixed ladder, and that leaving the choice to the planner is the option to avoid.

![Figure 3. Share of the 200 tenants meeting both recall@10 ≥ 0.98 and p95 ≤ 50 ms under each policy, in the two held-out runs. The dotted line marks the pre-registered 95% target.](figures/fig3_decision_rule.png)

**Recall is the wrong headline number for users, but not a harmless one.** The nDCG@10 loss is a small fraction of the recall loss with both embedders, because many of the missed neighbours are unjudged documents and small tenants leave few competitors. But the loss was four times larger with the second embedder and reached −0.084 for 0.1-1% tenants. An operator cannot know in advance which regime their embedder is in, so the recall loss is a reasonable warning even though it overstates the harm.

**Partition recall depends on the embedder's fit to HNSW.** With arctic, the unfiltered shared index reaches 0.92 recall at ef_search 40, and per-tenant partitions inherit that limit (0.923 in the medium group). Partitions solve the filtering problem, not the approximation problem. A sensitivity run with a denser graph (m = 32, ef_construction = 128; exploratory, E24) raised arctic's unfiltered recall at ef_search 40 from 0.93 to 0.99 and partition recall in the 1-10% group by 0.037-0.040 (paired by tenant, 95% CI lower bound 0.030), to 0.96. Raising ef_construction alone to 200 gave about half of that gain. The gap below 0.98 narrows but does not close, so partition recall must still be checked per embedder; the cost is a 3.3-fold longer build for a 4% larger index. The same run separates two causes of the strict filter's loss. For the smallest tenants the denser graph changed recall by +0.011 (CI includes zero; nomic −0.013), so that loss is structural. For 1-10% tenants it rose by 0.10 (arctic) and 0.05 (nomic), so there the loss is mostly graph quality.

**The rankings hold under concurrent reads and light writes (pre-registered, E28, E30, E32-E33).** On the 272,117-document held-out tables we ran each strategy with 1, 4, 8 and 16 concurrent clients. All 44 strategy pairs whose p95 latency differed at least two-fold with one client kept their order at 16 clients. With 50 inserts per second of ordinary corpus rows at 8 clients (three repetitions in random order, E32-E33), read p95 rose by at most 2% for partitions and partial indexes and by 3-13% for the strategies that read the shared table, without changing any ranking. Under load, the shared index's tails grew fastest: the strict filter's p95 for the smallest tenants rose from 83 to 306 ms and the planner's for 0.1-1% tenants from 29 to 89 ms, while partitions stayed at or below 6.1 ms in every group. One result changes the guidance. Partial indexes matched partitions on recall and single-client latency, but at 16 clients they served 2,834 reads per second against 5,183 for partitions, and their p95 for 0.1-1% tenants was 25.8 ms against 5.3 ms. We did not isolate the cause; planning over many partial-index predicates is a plausible one. Where the schema allows it, partitions are the safer choice.

**The binding limit of the iterative scan is memory, not ef_search or the tuple budget.** Raising ef_search to 200 or switching to relaxed order adds at most 0.03 recall for small tenants, and raising max_scan_tuples five-fold adds less than 0.01. Raising the scan's memory budget eight-fold lifts the smallest tenants to 0.91 recall (nomic), at 45 times exact's p95. The default limits are a sensible trade-off for large tenants and a poor one for small tenants, which should not be using the shared index at all.

---

## 7 Threats to validity

- **Hardware and load.** One laptop. The main runs issue one query at a time; the load test (Section 6) adds up to 16 clients and a trickle of 50 inserts per second, but no bulk loads, index rebuilds or long-running write mixes. Latency is measured in the server and is not end-to-end. Absolute latencies and the size limits in Section 6 will differ on other machines; the comparisons between strategies within a run are the robust result.
- **Server settings.** The main runs use PostgreSQL's default memory settings. One exploratory run with a tuned server (shared_buffers 3 GB, work_mem 64 MB, effective_cache_size 8 GB; nomic, one seed) changed no recall by more than 0.008 and swapped no latency ranking among strategies that differed at least twofold (E36). The strict filter's p95 for the smallest tenants fell by a third, which narrows its gap to partitions from 14 to 9 times, but its recall did not change. The tuned planner sent 38% more 0.1-1% queries to the shared index, so tuning makes the planner default's exposure larger, not smaller.
- **Tenant composition.** Zipf tenants are topic-random slices. The dataset-as-tenant split shows mixed, dataset-specific differences (Section 4.5), but has only 7 tenants. Real tenants may also differ in query mix. Most queries against small tenants are probe queries from other tenants' collections. Restricted to each tenant's own queries, recall under a forced shared index is higher for the smallest tenants: 0.74 against 0.63 (nomic) and 0.66 against 0.55 (arctic) for the strict filter below 0.1%, both computed with the same per-tenant averaging. That is a paired difference of about +0.10 (95% CI lower bound +0.08). The loss stays large, and the planner, partitions and partial indexes change by at most 0.008 (E34, `own_tenant.md`). The headline numbers therefore overstate the shared index's loss for tenants that only query their own content, though not its order of magnitude.
- **Embedders.** Two embedders from different families reproduce every main finding, but the size of the ranking harm and the partitions' recall differ between them. Neither should be read as general.
- **Index settings.** The main runs use m = 16 and ef_construction = 64, the pgvector defaults, built serially. A denser graph (E24) raises partition and medium-tenant recall by 0.04-0.10 but leaves the smallest tenants' strict-filter loss, the latency picture and every ordering between strategies unchanged; it was run with one seed and is exploratory.
- **Fewer repetitions than planned.** 2 timing repetitions and 10 probes per tenant instead of the pre-registered 3 and 20, for time (D12). This widens the CIs but does not change which strategies are compared.
- **The τ rule.** Mis-specified, as described in Section 3.4. The fallback selected the same value as the corrected rule would.
- **Exploratory arms.** The scan-memory, half-precision and index-settings arms were added after earlier results were seen and are labelled exploratory throughout.
- **nDCG ceiling.** Exact search reaches nDCG@10 = 0.965 in the smallest group, which limits how much ranking quality can be lost there.
- **Lifecycle study.** Built from one encyclopaedia's revisions with cloze-style queries that are lexically leaky and at ceiling among active versions. The rebuilt queries were not validated by people, and the pre-registered human check was not carried out because too few changed items survived (Section 5.2).

---

## 8 Conclusion

When tenants of very different sizes share one pgvector table, the pgvector 1.0 default is a poor choice for small tenants if the shared index is forced on them, and the planner's own choice exposes mid-sized tenants instead. Exact scans, half-precision exact scans, per-tenant partitions and per-tenant partial indexes each give recall of 0.92 or better at a few milliseconds in the size range where they fit. Recall overstates the damage to ranking quality, by an amount that depends on the embedding model. On two held-out runs, any size-aware policy or partitions for every tenant served 94-100% of tenants within a 50 ms budget, while the planner default served 79-86%. A threshold rule fitted on this machine did not beat a published fixed ladder. The strategies keep their order under 16 concurrent clients and light writes, and partitions scale better than partial indexes. We release the harness, the tenant splits and the per-query results so that the size limits can be re-measured on other hardware.

---

## Data and code availability

The harness is in `eval/ragbench`. For C3 it comprises `c3.py`, `c3_pipeline.py`, `c3_stats.py`, `c3_robust.py`, `c3_own.py`, `c3_load.py`, `c3_load_stats.py`, `decision_rule.py`, `c3_figures.py` and `tenants.py`. For every run we release the per-query CSVs and a manifest recording the commit, model digests, container image digest and server settings. The release package is built by `ragbench/release.py`, which also scans it for secrets and personal data. BEIR collections are not redistributed; the scripts download them from their original sources under their own licences. Derived Wikipedia text (lifecycle study) is CC BY-SA 4.0. The data and code will be archived on Zenodo with a DOI before submission. **[TODO: Zenodo DOI. Code licence: author decision pending, none added yet.]**

## References

See `references.md` (24 verified entries) plus the software citations below.

- pgvector: open-source vector similarity search for Postgres, version 1.0.0. https://github.com/pgvector/pgvector (accessed 2026-12-25).
- PostgreSQL Global Development Group. PostgreSQL 17 documentation, including pgbench. https://www.postgresql.org/docs/17/ (accessed 2026-12-25).

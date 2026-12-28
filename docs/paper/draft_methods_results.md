# Draft: Methods and Results (tenant filtering in pgvector)

Status: second draft, 2026-12-24, with the robustness runs (E16) filled in. Every number cites its source in the research log (`docs/research_log.md`, entries E#) or a results file. Citations use keys from the related-work document; anything not read in full is marked there.

---

## 3 Experimental setup

### 3.1 Question

When many tenants share one PostgreSQL table and every query is restricted to one tenant, how much retrieval quality and latency does each filtering strategy that pgvector ships with deliver? How does the answer change with tenant size? We compare the strategies at equal settings and report both index fidelity (recall@10 against exact search within the tenant) and task quality (nDCG@10 against human relevance labels).

### 3.2 Corpus and queries

We pool seven BEIR collections into one table of 795,048 documents (Table 1). They are SciFact, NFCorpus, ArguAna, SCIDOCS, FiQA-2018, TREC-COVID and Quora. Every document keeps its source and its relevance labels.

| Collection | Documents | Held-out queries used |
|---|---:|---:|
| SciFact | 5,183 | 300 |
| NFCorpus | 3,633 | 323 |
| ArguAna | 8,674 | 704 |
| SCIDOCS | 25,657 | 707 |
| FiQA-2018 | 57,638 | 648 |
| TREC-COVID | 171,332 | 34 |
| Quora | 522,931 | 1,000 |
| **Total** | **795,048** | **3,716** |

*Table 1. Pooled corpus. A collection's queries come from its test split, capped at 1,000 by a fixed hash order. Collections with a dev or train split use it for tuning. Collections with only a test split hold out a fixed, hash-chosen 30% of test queries for tuning, and those queries are never reported (E2, E4).*

We embed documents and queries with nomic-embed-text v1.5 (137M parameters, 768 dimensions; Ollama 0.40.23, model digest 0a109f42). Text is embedded raw, without task prefixes, matching the application this study is drawn from (E4). Vectors are unit-normalised, and similarity is cosine. A second embedder, snowflake-arctic-embed 33M (384 dimensions, Ollama digest e8db018629b4), repeats the study with every setting copied from the nomic runs and no re-tuning (E12). Its documents are embedded raw and its queries carry the model's retrieval instruction.

### 3.3 Tenants

We assign documents to 200 tenants whose sizes follow a Zipf law with exponent s ∈ {1.0, 1.2}. A query must be able to find its relevant documents inside its own tenant. So each query and its judged documents are first joined into connected components with union-find. Whole components are then placed into tenants, filling each tenant's target size by largest deficit (`eval/ragbench/tenants.py`, E2). Each query is assigned to the tenant that holds its relevant documents.

At s = 1.0 tenant sizes range from 668 to 134,609 documents (median 1,326). At s = 1.2 they range from 355 to 204,746 (median 803). We report results by tenant share of the corpus, in four groups:

| Group | Share of corpus | Documents per tenant |
|---|---|---|
| tiny | < 0.1% | < 795 |
| small | 0.1-1% | 795-7,950 |
| medium | 1-10% | 7,950-79,505 |
| large | ≥ 10% | ≥ 79,505 |

The component constraint has a side effect. TREC-COVID's judged documents form one component of 17,537 documents, so its queries always land in medium or large tenants (E3).

Because tenants are filled by size rather than topic, a tenant is close to a random slice of the corpus. A separate split makes each source collection one tenant, so tenants are topic-coherent. It has 7 tenants of 3,633 to 522,931 documents, with 50 probe queries each (E12).

### 3.4 Strategies

All strategies return the top 10 documents of the query's tenant by cosine distance. Table 2 lists them.

| Strategy | Layout | What the query does |
|---|---|---|
| exact | shared table, B-tree on tenant | B-tree lookup of the tenant's rows, then a full sort by distance. Forced by ordering on `distance + 0` |
| shared HNSW, iterative scan off (ef 40, 200) | shared table, one HNSW index | HNSW search, then the tenant filter on its output (post-filtering) |
| shared HNSW, strict order (ef 40, 100, 200) | as above | iterative scan in strict distance order (the pgvector 1.0 default at ef 40) |
| shared HNSW, relaxed order (ef 40) | as above | iterative scan in relaxed order |
| shared HNSW, strict, max_scan_tuples 100k | as above | larger tuple budget for the iterative scan |
| planner default | shared table, B-tree + HNSW | PostgreSQL chooses the plan; all settings at their defaults |
| planner, iterative scan off | as above | as above, with iterative scan off (the pre-1.0 default) |
| partition | LIST partition per tenant | HNSW only on partitions with ≥ τ documents; smaller partitions are scanned |
| partial index | shared table, B-tree + one partial HNSW per tenant with ≥ τ documents | `WHERE tenant = t` partial indexes; smaller tenants use the B-tree and an exact sort |
| *exploratory:* 8× scan memory | shared HNSW | strict order, 100k tuples, `hnsw.scan_mem_multiplier = 8` |
| *exploratory:* halfvec exact | shared table | exact scan ordered by a half-precision (`halfvec`) copy of the vectors; returns full-precision distances |

*Table 2. Strategies. "Forced" strategies disable sequential and bitmap scans so that the intended index is used. We check the plan of every query (§3.6).*

All HNSW indexes use m = 16 and ef_construction = 64, and are built serially. τ was chosen on tuning data only: among τ ∈ {1,000, 5,000, 20,000}, the declared rule picks the lowest p95 latency subject to recall ≥ 0.99 in every group. No τ met that floor, because large tenants sit near 0.97 whatever τ is. So the declared fallback (lowest p95) applied, which selects τ = 1,000. The floor was mis-specified: the large group does not depend on τ. Restricting the floor to the groups τ affects selects the same value (E9).

### 3.5 Measures

- **recall@10:** overlap with the exact top 10 of the same tenant, computed independently in NumPy. Distance ties are matched by distance, not by id (`recall_vs_exact`).
- **Under-fill:** the share of queries that return fewer than min(10, tenant size) rows.
- **nDCG@10:** computed on own-tenant queries only, against the BEIR relevance labels.
- **Latency:** PostgreSQL planning plus execution time from `EXPLAIN (ANALYZE, TIMING OFF)`, measured in the server, as the median of two repetitions after a warm-up pass. We report p50 and p95 per group. We measure in the server because the Windows-to-WSL port relay adds about 44 ms to any request over about 4 KB, which would mask every difference (E3, D10).

Each tenant also receives 10 probe queries drawn from the held-out set, so that recall is measured in every tenant, including tenants with no queries of their own.

### 3.6 Validity checks

- The SQL exact strategy reproduces the NumPy exact nDCG@10 to four decimals in every run (e.g. 0.7366 = 0.7366), with recall 1.000 in every group (E8, E11).
- Every query's executed plan is recorded. Forced strategies used the intended index on 100% of queries.
- A test suite checks that no strategy ever returns another tenant's document, that forced plans are as intended, and that partition and partial-index layouts use their index only where one exists (`eval/tests/test_c3.py`).
- In every run that builds the shared HNSW, an unfiltered top-10 search on 500 queries is measured against NumPy exact search over all documents, as a check on the index itself (E14). Recall at ef_search 40 is 0.998 for nomic and 0.917-0.943 for arctic (0.994-1.000 at ef 200).

### 3.7 Design and statistics

Settings and the τ rule were fixed on seed 0 with tuning queries (E7, E9). The reported results use held-out queries only, in four runs per configuration: seeds {1, 2} × Zipf s {1.0, 1.2}. Each run rebuilds the tables and indexes from scratch. The partial-index and half-precision arms for nomic come from four further runs with the same seeds; because those runs hold more data in the same database, their latencies are compared only with the exact and partition strategies measured in the same runs (E15).

We compare each strategy with exact search, and with the pgvector 1.0 default, per size group. The tests are paired: the same query, tenant and run under both strategies.
- **Confidence intervals:** cluster bootstrap over (run, tenant) pairs, 5,000 resamples.
- **p-values:** cluster sign-flip permutation test, 100,000 permutations, Holm-corrected over all 168 pre-declared tests. Exploratory strategies are excluded from that family.
- **Effect size:** we report d_z.
- **What counts as mattering:** a recall difference of at least 0.01, or an nDCG@10 difference of at least 0.005.
- **The large group:** it has at most 6 clusters, so an exact test cannot fall below p = 2/2⁶. We report it descriptively.
- **Dataset-as-tenant runs:** 7 tenants, so we bootstrap over queries and report them descriptively, without tests.

Hardware: one laptop, with an Intel Core i5-13450HX and 24 GB RAM. PostgreSQL 17.12 with pgvector 1.0.0 runs in Docker 29.8.2 (16 CPUs and 11.5 GB available to the container). Settings: shared_buffers 128 MB, work_mem 4 MB, max_parallel_workers_per_gather 2, jit on. One query runs at a time, with nothing else running (E14).

---

## 4 Results

### 4.1 Forced shared index: filtering loses most neighbours for small tenants

Table 3 gives recall, under-fill and latency per group for the main strategies. It pools the four held-out runs (`results/c3_analysis/report/analysis.md`).

| Strategy | Tiny: recall | p95 ms | under-fill | Small: recall | p95 ms | Medium: recall | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| exact | 1.000 | 7.4 | 0 | 1.000 | 33.8 | 1.000 | 245 |
| shared HNSW, iterative scan off (ef 40) | 0.028 | 2.3 | 0.999 | 0.095 | 2.3 | 0.371 | 2.3 |
| shared HNSW, strict order (ef 40) = 1.0 default | 0.631 | 77.3 | 0.174 | 0.842 | 63.0 | 0.912 | 11.7 |
| shared HNSW, strict order (ef 200) | 0.644 | — | — | 0.861 | — | 0.959 | — |
| shared HNSW, relaxed order (ef 40) | 0.640 | 70.2 | 0.170 | 0.876 | 62.7 | 0.958 | 11.3 |
| planner default | 1.000 | 6.3 | 0 | 0.973 | 51.1 | 0.912 | 12.7 |
| partition (τ = 1,000) | 1.000 | 4.6 | 0 | 0.993 | 4.6 | 0.984 | 2.3 |
| *expl.* strict, 100k tuples, 8× memory | 0.912 | 334.9 | 0 | 0.907 | 278.6 | 0.913 | 12.0 |

*Table 3. Held-out queries, 4 runs, 3,192 / 9,135 / 6,510 queries in the tiny / small / medium groups. Recall is against exact search within the tenant. All differences from exact are significant after Holm (p = 0.0017, the smallest attainable) except where the difference is 0.*

Without iterative scan, post-filtering the HNSW output returns almost nothing for small tenants. The tiny group gets 2.8% of its true top 10, and 99.9% of its queries come back short. The small group gets 9.5%.

pgvector 1.0's default (strict order, ef_search 40) recovers part of this. The tiny group's recall rises to 0.631, and its under-fill falls to 17%. That is far from complete. Raising ef_search to 200, or switching to relaxed order, adds at most 0.03 for tenants under 1%. The scan is limited elsewhere: raising max_scan_tuples from 20,000 to 100,000 moves recall by less than 0.01 (E8).

The exploratory arm that raises both of the iterative scan's limits shows what binds. With max_scan_tuples at 100,000 and the memory budget (work_mem × hnsw.scan_mem_multiplier) eight times the default, the tiny group's recall rises to 0.912 and under-fill disappears. Either limit alone does not help: the tuple cap alone gives 0.709 in the same run, and a tuned server with 16 times the memory budget but the default tuple cap gives 0.694 (E36). But p95 latency rises to 335 ms, 45 times that of exact search. This arm was added after the tuning runs (E8), and we report it as exploratory.

The forced 1.0 default is also slow for small tenants. Its median latency is 11.5 times exact for the tiny group (95% CI [11.3, 11.8]) and 4.3 times for the small group. An exact scan of a few thousand rows is cheaper than an iterative graph walk that must discard most of the nodes it visits.

### 4.2 Recall overstates the loss in ranking quality

nDCG@10 falls far less than recall. Under the 1.0 default the tiny group loses 0.369 recall but only 0.020 nDCG@10 (95% CI [−0.031, −0.011]). The small group loses 0.158 recall and 0.021 nDCG@10. The missed neighbours are mostly documents without a relevance label.

The nDCG losses are still significant, and above the 0.005 threshold in every group. Relaxed order at ef 40 brings the nDCG loss below that threshold for tiny and small tenants (−0.002 and −0.001, not significant), even though recall stays at 0.64 and 0.88. Strict order at ef 200 does so for small tenants (−0.004), but not for tiny ones (−0.006).

One caveat limits this result. Within a small tenant few documents compete, so exact search already reaches nDCG@10 = 0.965 in the tiny group. A ceiling of that height leaves little room to lose.

### 4.3 The planner's own choice: right for tiny tenants, wrong for mid-sized ones

Left to its defaults, PostgreSQL chooses the B-tree and an exact sort for every tiny tenant. That gives recall 1.000 at a p95 of 6.3 ms. In the small group it chooses the HNSW index for 18-37% of queries, depending on the run, and 25% overall (2,276 of 9,135).

When it does, recall falls to 0.973 overall (−0.027, Holm p = 0.0017) and nDCG@10 by 0.008. p95 latency also rises, to 51 ms against 34 ms for exact. For medium tenants the planner always picks HNSW and gets 0.912 recall, identical to the forced default. This reproduces the finding of Amanbayev et al. (2026), that the pgvector planner picks an approximate plan where exact would be both perfect and fast enough, in the multi-tenant setting and on pgvector 1.0.

Forced and planner-chosen results must not be confused. The 0.63 recall for tiny tenants (§4.1) arises only when the shared index is forced, and the planner avoids it. The exposure under default settings lies in the small and medium groups.

### 4.4 Per-tenant partitions dominate

A LIST partition per tenant, with HNSW only on partitions of at least 1,000 documents, reaches recall ≥ 0.984 in every group below 10%. Its p95 is ≤ 4.6 ms in every group. Its nDCG@10 is within 0.004 of exact everywhere, which is not significant after Holm.

Against the 1.0 default it is better on both axes in every group. Against exact search it trades at most 0.016 recall below 10% for latency up to 100 times lower in the medium group (p95 2.3 ms against 245 ms). The pgvector documentation recommends partitioning for multi-tenancy. Our results quantify that advice and show where it matters most.

**Partial indexes match partitions on recall.** One shared table with a partial HNSW index per tenant (`WHERE tenant = t`, for tenants of at least 1,000 documents) reaches the partitions' recall within 0.01 in every group, with both embedders (largest gap −0.010, arctic small group). With nomic its p95 is 1.3-1.5× that of partitions (6.7 against 4.7 ms for tiny and small tenants). With arctic the ratio is at most 1.5× where a partial index exists. In the tiny group it is 2.9× (0.94 against 0.32 ms), where no partial index exists and the gap is the shared table's B-tree lookup against a scan of a small partition. By our pre-registered rule (p95 within 2× in every group), this falsifies the hypothesis for arctic, by 0.6 ms (E16, H7). Partial indexes are an option when the schema cannot be partitioned, at a latency cost below one millisecond.

**A half-precision exact scan is the cheapest way to stay exact** (exploratory). Ordering by a `halfvec` copy of the vectors and returning full-precision distances kept recall at 1.000 in every group and run. It cut the median latency of exact search to 0.17-0.34 times (Table 4). Its p95 stays under 10 ms for tenants up to 1% of the corpus (5.8 ms arctic, 9.0 ms nomic).

| Group | nomic exact p95 | nomic halfvec p95 | arctic exact p95 | arctic halfvec p95 |
|---|---:|---:|---:|---:|
| tiny (< 0.1%) | 7.4 | 2.7 | 3.3 | 0.7 |
| small (0.1-1%) | 42.8 | 9.0 | 29.6 | 5.8 |
| medium (1-10%) | 482 | 146 | 403 | 120 |

*Table 4. p95 latency in ms, exact against half-precision exact, measured in the same runs (E15, E16). Recall is 1.000 for both.*

Plotting each tenant's p95 against its size, a full-precision exact scan reaches 100 ms at about 12,000-18,000 documents, for both embedders. The half-precision scan reaches it at about 40,000-55,000. Singhal (2026) reports about 145,000 vectors for a half-precision scan at 384 dimensions. Our lower figure comes from a laptop with two parallel workers, so the size limit should be measured on the target hardware.

### 4.5 Topic-coherent tenants and a second embedder

**A second embedder reproduces every main finding, and makes the losses larger** (Table 5). With snowflake-arctic-embed, post-filtering again returns almost nothing for small tenants (recall 0.027 and 0.086). The 1.0 default again falls short, at 0.558 and 0.721, against 0.631 and 0.842 with nomic. The planner again chooses exact search for every tiny tenant. In the small group it picks the shared index for 45% of queries and loses 0.117 recall. All of these differences are significant after Holm.

| Arctic, 4 runs | Tiny: recall | nDCG diff | Small: recall | nDCG diff | Medium: recall | nDCG diff |
|---|---:|---:|---:|---:|---:|---:|
| shared HNSW, iterative scan off | 0.027 | — | 0.086 | — | 0.346 | — |
| strict order (ef 40) = 1.0 default | 0.558 | −0.067 | 0.721 | −0.084 | 0.790 | −0.062 |
| relaxed order (ef 40) | 0.580 | +0.001 | 0.807 | −0.003 | 0.890 | −0.012 |
| planner default | 1.000 | 0 | 0.883 | −0.052 | 0.790 | −0.062 |
| partition (τ = 1,000) | 1.000 | 0 | 0.973 | −0.017 | 0.923 | −0.029 |
| partial index | 1.000 | 0 | 0.963 | −0.019 | 0.923 | −0.029 |

*Table 5. Second embedder. nDCG diff is against exact search, on own-tenant queries.*

Two results change with the embedder.
- **The ranking harm is larger.** Under the 1.0 default the nDCG@10 loss is −0.067 to −0.084, about four times nomic's. It is still far smaller than the recall loss (−0.442 for tiny tenants), so recall still overstates the harm. But the harm cannot be called negligible, and its size depends on the model.
- **Partitions are less accurate.** For medium tenants the partitions' recall is 0.923 and their nDCG loss is −0.029. The unfiltered reference shows why: the shared HNSW reaches 0.92 recall at ef 40 on arctic's vectors even with no filter, against 0.998 on nomic's. The per-partition index, built with the same m = 16 and ef_construction = 64, inherits that weakness. Partitions fix the filtering problem, but their recall then depends on how well the index fits the embeddings.

Under-fill under the 1.0 default is the same for both models when matched run for run: 1.5-3% of tiny-tenant queries at Zipf s = 1.0 and 22-23% at s = 1.2. It depends on how small the smallest tenants are, not on the embedder. The exploratory 8× memory arm lifts arctic's tiny group to 0.830 recall, but not its small group (0.787), at 121 times exact's median latency.

**Topic-coherent tenants do not help uniformly** (descriptive, 7 tenants). When each collection is its own tenant, the 1.0 default's recall is higher than for Zipf tenants of similar size (0.5-2×) in only three of six comparable tenants, with both embedders. ArguAna, SCIDOCS and FiQA gain up to 0.13. NFCorpus, SciFact and TREC-COVID lose, NFCorpus by 0.15 (nomic) and 0.33 (arctic). The effect of tenant coherence is dataset-specific, so random-slice tenants are not a systematically optimistic or pessimistic stand-in.

### 4.6 Large tenants (descriptive)

Tenants of at least 10% of the corpus number one or two per run, six (run, tenant) clusters in total. Recall under the 1.0 default is 0.920, and under partitions 0.963. With six clusters these differences cannot be tested. With arctic the values are 0.866 (partial index) and 0.869 (partition).

---

## Threats to validity (draft list)

- **Hardware and load:** one machine, one query at a time, no concurrent writes or updates. Results are latency in the server, not end-to-end.
- **Tenant composition:** the Zipf tenants are topic-random. The dataset-as-tenant split gives mixed, dataset-specific differences (§4.5), but it has only 7 tenants.
- **Embedders:** two embedders from different families. Both reproduce the main findings, but the size of the ranking harm and the partitions' recall differ between them, so neither should be read as general.
- **Index settings:** every HNSW index uses m = 16 and ef_construction = 64. Higher values would likely raise the partitions' recall with arctic. We did not tune them, so that the comparison stays at the defaults users get.
- **Fewer repetitions than planned:** 2 timing repetitions and 10 probes per tenant instead of the pre-registered 3 and 20, for time (D12). This widens the CIs but does not change which strategies are compared.
- **The τ rule:** mis-specified, as described in §3.4. The fallback selected the same value as the corrected rule would.
- **Exploratory arms:** the scan-memory and halfvec arms were added after the tuning results and are labelled exploratory throughout.

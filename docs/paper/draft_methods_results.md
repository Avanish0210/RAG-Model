# Draft: Methods and Results (tenant filtering in pgvector)

Status: first draft, 2026-12-23. Every number cites its source in the research log (`docs/research_log.md`, entries E#) or a results file. Bracketed items marked **[pending E12]** are filled in when the second-embedder and partial-index runs finish. Citations use keys from the related-work document; anything not read in full is marked there.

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

We embed documents and queries with nomic-embed-text v1.5 (137M parameters, 768 dimensions; Ollama 0.40.23, model digest 0a109f42). Text is embedded raw, without task prefixes, matching the application this study is drawn from (E4). Vectors are unit-normalised, and similarity is cosine. A second embedder, snowflake-arctic-embed 33M (384 dimensions), repeats the study with all settings fixed in advance **[pending E12]**.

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

Because tenants are filled by size rather than topic, a tenant is close to a random slice of the corpus. A separate split makes each source collection one tenant, so tenants are topic-coherent **[pending E12]**.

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
| partial index | shared table, B-tree + one partial HNSW per tenant with ≥ τ documents | `WHERE tenant = t` partial indexes **[pending E12]** |
| *exploratory:* 8× scan memory | shared HNSW | strict order, 100k tuples, `hnsw.scan_mem_multiplier = 8` |
| *exploratory:* halfvec exact | shared table | exact scan ordered by a half-precision copy of the vectors **[pending E12]** |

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
- An unfiltered top-10 search on the shared HNSW is measured in each run as a reference for index health **[pending E12]**.

### 3.7 Design and statistics

Settings and the τ rule were fixed on seed 0 with tuning queries (E7, E9). The reported results use held-out queries only, in four runs: seeds {1, 2} × Zipf s {1.0, 1.2}. Each run rebuilds the tables and indexes from scratch.

We compare each strategy with exact search, and with the pgvector 1.0 default, per size group. The tests are paired: the same query, tenant and run under both strategies.
- **Confidence intervals:** cluster bootstrap over (run, tenant) pairs, 5,000 resamples.
- **p-values:** cluster sign-flip permutation test, 100,000 permutations, Holm-corrected over all 168 pre-declared tests. Exploratory strategies are excluded from that family.
- **Effect size:** we report d_z.
- **What counts as mattering:** a recall difference of at least 0.01, or an nDCG@10 difference of at least 0.005.
- **The large group:** it has at most 6 clusters, so an exact test cannot fall below p = 2/2⁶. We report it descriptively.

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

The exploratory 8× memory arm points to the binding limit. Multiplying the iterative scan's memory budget (work_mem × hnsw.scan_mem_multiplier) by eight lifts the tiny group's recall to 0.912 and removes under-fill. But p95 latency rises to 335 ms, 45 times that of exact search. This arm was added after the tuning runs (E8), and we report it as exploratory.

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

Partial indexes **[pending E12: H7]**. Half-precision exact scan **[pending E12]**.

### 4.5 Topic-coherent tenants and a second embedder

**[pending E12: H6, H8; unfiltered reference row]**

### 4.6 Large tenants (descriptive)

Tenants of at least 10% of the corpus number one or two per run, six (run, tenant) clusters in total. Recall under the 1.0 default is 0.920, and under partitions 0.963. With six clusters these differences cannot be tested. They behave like unfiltered HNSW searches at ef_search 40.

---

## Threats to validity (draft list)

- **Hardware and load:** one machine, one query at a time, no concurrent writes or updates. Results are latency in the server, not end-to-end.
- **Tenant composition:** the Zipf tenants are topic-random. This is addressed in part by the dataset-as-tenant split **[pending E12]**.
- **Embedders:** one embedder so far. A second is **[pending E12]**.
- **Fewer repetitions than planned:** 2 timing repetitions and 10 probes per tenant instead of the pre-registered 3 and 20, for time (D12). This widens the CIs but does not change which strategies are compared.
- **The τ rule:** mis-specified, as described in §3.4. The fallback selected the same value as the corrected rule would.
- **Exploratory arms:** the scan-memory and halfvec arms were added after the tuning results and are labelled exploratory throughout.

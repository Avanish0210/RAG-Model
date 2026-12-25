# Tenant Filtering in pgvector 1.0: Recall, Ranking Quality and Latency across Skewed Tenant Sizes

**Avanish Pratap Singh**¹ and **S. Devaraju**¹

¹ School of Computing Science Engineering and Artificial Intelligence (SCAI), VIT Bhopal University, Bhopal, Madhya Pradesh, India
Emails: avanish.23mim10017@vitbhopal.ac.in (corresponding author), pc.mim@vitbhopal.ac.in

*Working title in the research log: "Fresh, Isolated, and Fused". The title above follows D6: the tenant-filter study is the main contribution, and the other parts support it.*

Status: full draft, revised 2026-12-25 (held-out rule, load test, own-tenant recall, figures). Sections 3 and 4 come from `draft_methods_results.md` (second draft). Every number cites a research-log entry (E#) or a results file. References are verified in `references.md`; items marked "not read in full" there must be checked against the paper before submission. Open items are marked **[TODO]** or **[Author decision]**.

---

## Abstract

Many retrieval-augmented applications keep every customer's documents in one PostgreSQL table and restrict each vector search to one tenant. pgvector, the most widely used vector extension for PostgreSQL, offers several ways to do this, and its version 1.0 changed the default to an iterative index scan. We measure what each option delivers when tenant sizes are skewed, as they usually are.

We pool seven BEIR collections into 795,048 documents, split them into 200 tenants with Zipf-distributed sizes, and compare exact search, a shared HNSW index with and without iterative scan, the planner's own choice, per-tenant partitions and per-tenant partial indexes. We report recall against exact search, nDCG@10 against human relevance labels, and server-side latency, with clustered bootstrap confidence intervals and Holm-corrected paired tests, for two embedding models.

Forced onto a shared index, the pgvector 1.0 default recovers only part of what post-filtering loses. Tenants under 0.1% of the corpus get 0.63 recall@10 (0.56 with the second model; 0.74 and 0.66 when only each tenant's own queries are counted), at 11 to 31 times the median latency of an exact scan. Left alone, the planner scans the smallest tenants exactly but sends 0.1-1% tenants to the shared index for a quarter to half of their queries, losing 0.03 to 0.12 recall. Recall overstates the harm to ranking: nDCG@10 falls by 0.020 with one model and 0.067 with the other. Partitions and partial indexes reach recall of 0.92 or higher in every group below 10% of the corpus, at p95 latency of a few milliseconds, and a half-precision exact scan keeps recall at 1.0 while cutting exact latency three- to six-fold. A size-based rule fitted on earlier runs and tested on two held-out runs serves 94-99% of tenants within a 50 ms budget; it does not beat partitions for every tenant or a published fixed ladder, while the planner default serves only 79-86%. The latency rankings hold with up to 16 concurrent clients and light inserts, although partial indexes then deliver about half the throughput of partitions. We release the harness and all per-query results. A denser HNSW graph narrows the partitions' remaining gap with the second model but does not change the smallest tenants' loss under the strict filter, which is structural.

---

## 1 Introduction

Applications that answer questions over private documents often serve many customers from one database. In PostgreSQL with the pgvector extension, the simplest design stores every tenant's chunks in one table with a tenant column, builds one approximate nearest-neighbour index over all of them, and adds `WHERE tenant = $1` to every query. The filter is not optional: a query must never see another tenant's documents. The question is what the filter costs.

A graph index such as HNSW is built without knowledge of the filter. If the index returns its 40 nearest candidates and the filter then keeps only the current tenant's, a tenant that holds 0.1% of the corpus keeps almost none. pgvector 0.8 added iterative index scans to continue the search until enough rows pass the filter, and pgvector 1.0 turned this on by default. The pgvector documentation also suggests partitioning or partial indexes for filters with few distinct values. Users therefore face a real choice, and the right answer depends on how large each tenant is.

Earlier work measured parts of this. Singhal (2026) compares post-filtering, iterative scan, list partitioning and a half-precision exact scan in pgvector 0.8 on synthetic vectors. Amanbayev et al. (2026) show that the pgvector planner often picks an approximate plan where an exact one would serve. Lu et al. (2026) study filtered search inside a PostgreSQL-compatible system. None of these uses real text with relevance labels, a skewed mix of many tenants in one index, or the pgvector 1.0 defaults (Section 2).

This paper asks: when hundreds of tenants of very different sizes share one pgvector table, how much retrieval quality and latency does each filtering strategy deliver, and how does the answer depend on tenant size? We make four contributions. We claim no new index or algorithm.

1. **A measured comparison on real retrieval data.** Eight strategies on 795,048 BEIR documents in 200 Zipf-sized tenants, on pgvector 1.0.0, with held-out queries, two embedding models, clustered confidence intervals and corrected paired tests (Sections 3-4).
2. **Ranking quality beside recall.** We report nDCG@10 against human labels as well as recall against exact search. Under the 1.0 default the recall loss for the smallest tenants is 0.37 to 0.44, but the nDCG@10 loss is 0.020 to 0.067, and its size depends on the embedder (Section 4.2).
3. **Where the default exposes users.** The planner protects the smallest tenants by scanning them exactly. The exposure lies in tenants of 0.1-10% of the corpus, which the planner sends to the shared index (Section 4.3).
4. **Size-aware guidance**, tested against the advice already in the pgvector documentation and in Singhal (2026): partitions or partial indexes, with an exact or half-precision scan for small tenants, tested on two held-out runs; the test falsifies our hypothesis that measured limits beat a fixed ladder (Sections 4.4 and 6).

Two smaller studies support these. Tuned hybrid fusion beats dense and lexical retrieval on four BEIR collections, which fixes the baselines the application uses, and a study of outdated document versions shows when deactivating superseded text matters (Section 5).

---

## 2 Related work

### 2.1 Filtered vector search

Combining a filter with approximate search is hard because a graph index such as HNSW (Malkov and Yashunin 2020) is built without knowledge of the filter. One line of work changes the index. Filtered-DiskANN builds label-aware graphs and keeps recall above 90% for very rare labels (Gollapudi et al. 2023). ACORN keeps the index independent of the predicate by searching the subgraph of matching nodes (Patel et al. 2024). We propose no index. We study what users of an existing database extension get from the options it ships with.

A second line measures and compares existing methods. A survey classifies filtered-search algorithms (Lin et al. 2025), and a unified benchmark compares them by recall and throughput (Shi et al. 2025). Inside a PostgreSQL-compatible database, page accesses and filter checks change which algorithm wins compared with library benchmarks (Lu et al. 2026). The pgvector planner often chooses an approximate plan where an exact plan would give perfect recall at similar latency (Amanbayev et al. 2026). These two studies use synthetic bitmaps or scalar ranges as filters. Neither considers tenants, partial indexes or partitions.

### 2.2 Multi-tenant and access-controlled search

Tenant filters differ from general filters: every query carries one, and tenants differ greatly in size. Curator targets this case with a clustering tree shared by all tenants, reaching the memory use of a shared index with latency close to per-tenant indexes (Jin et al. 2024; Jin et al. 2026). HoneyBee partitions by role on pgvector, trading storage for latency against row-level security (Zhong et al. 2026). Both contribute new designs, and neither reports ranking quality.

The closest study to ours is a preprint by Singhal (2026). It compares post-filtered HNSW, iterative scan, list partitioning and half-precision exact scans in pgvector 0.8.0 on synthetic 384-dimensional vectors, and recommends an exact scan first, then half precision, then partitioning for tenants past about 145,000 vectors. It reports recall only, and the author calls the recall values directional. Ushno (2026) compares FAISS, pgvector and Qdrant on 58,999 vectors with random labels and finds that the pgvector planner switches to exact search near 1% selectivity (abstract only). We differ in data (real text embeddings with human relevance labels), tenant mix (200 Zipf-sized tenants in one index), version (pgvector 1.0 and its new default), measures (nDCG@10 as well as recall), strategies (the planner's own choice, partial indexes, raised scan limits) and statistics (clustered confidence intervals and corrected tests). Our guidance is a test and refinement of Singhal's ladder, not a new idea.

Filtering correctly does not settle confidentiality. Permitted results can still reveal information about restricted vectors (Zhao 2026). We measure retrieval quality and cost, and make no security claim.

### 2.3 Approximation error and ranking quality

Lost neighbours do not always mean lost relevant documents. Across BEIR, HNSW costs at most 0.015 nDCG@10 against exact search, and almost nothing on most collections (Lin 2025). Recall can also overstate the effect of approximation on downstream tasks (Dimitropoulos and Mamoulis 2026). Both results concern unfiltered search. We test whether they hold when each query is restricted to one tenant, where recall losses are far larger.

### 2.4 Hybrid retrieval and outdated documents

Reciprocal rank fusion (Cormack et al. 2009) and convex combinations of lexical and dense scores are the standard hybrid baselines, and BEIR (Thakur et al. 2021) is the standard zero-shot benchmark for them. Outdated text harms retrieval-augmented generation even when the current text is also available. HoH builds a benchmark from Wikipedia snapshots and finds that one added outdated passage sharply lowers answer quality (Ouyang et al. 2025). FRESCO shows that many re-ranker errors come from preferring obsolete passages (An et al. 2026). VersionRAG models version lineage explicitly (Stuhlmann et al. 2025), and TemporalWiki and EvolvingQA study knowledge that changes over time (Jang et al. 2022; Kim et al. 2024). Section 5 adds a small comparison in an application that stores no version links: deactivating superseded versions against recency decay.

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

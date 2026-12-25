# Tenant Filtering in pgvector 1.0: Recall, Ranking Quality and Latency across Skewed Tenant Sizes

**Avanish Pratap Singh**¹ and **S. Devaraju**¹ **[TODO: confirm supervisor's name spelling, "Devaraju"]**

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


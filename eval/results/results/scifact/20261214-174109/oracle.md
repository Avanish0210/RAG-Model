# Oracle headroom: dense_plain vs bm25 (nDCG@10, 300 queries)

- dense_plain: 0.7021   bm25: 0.6791
- per-query oracle choice (best of the two): 0.7769  (+0.0748 over the best single retriever)
- dense_plain wins on 75 queries, bm25 on 59, ties 166 (both zero on 30); per-query correlation 0.69
- convex_bm25_plain: 0.7450; oracle headroom over it: +0.0319 (4.1% of the oracle); fusion beats the oracle on 21 queries

Oracle = upper bound for choosing one retriever per query using knowledge of the answers; a real router will reach only part of it.

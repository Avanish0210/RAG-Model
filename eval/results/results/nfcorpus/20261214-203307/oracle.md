# Oracle headroom: dense_plain vs bm25 (nDCG@10, 323 queries)

- dense_plain: 0.3416   bm25: 0.3187
- per-query oracle choice (best of the two): 0.3855  (+0.0440 over the best single retriever)
- dense_plain wins on 126 queries, bm25 on 89, ties 108 (both zero on 74); per-query correlation 0.84
- convex_bm25_plain: 0.3590; oracle headroom over it: +0.0265 (6.9% of the oracle); fusion beats the oracle on 57 queries

Oracle = upper bound for choosing one retriever per query using knowledge of the answers; a real router will reach only part of it.

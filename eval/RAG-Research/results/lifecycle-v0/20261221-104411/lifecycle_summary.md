# lifecycle-v0 (test, 271 queries; tuned on 636 train queries)

Docs: 36205 (12565 active). Chosen hyper-parameters: `{'convex_alpha_plain': 0.1, 'recency_dense_plain': {'alpha': 0.8, 'half_life_days': 730}, 'recency_convex_plain': {'alpha': 0.7, 'half_life_days': 365}}`

## Scope: all

| method | n(ch) | nDCG@10 changed | Latest@1 | StaleAbove | StaleRate@10 | n(st) | nDCG@10 stable |
|---|---|---|---|---|---|---|---|
| bm25 | 162 | 0.813 | 0.605 | 0.302 | 0.236 | 109 | 0.984 |
| dense_plain | 162 | 0.708 | 0.432 | 0.401 | 0.233 | 109 | 0.959 |
| rrf_plain | 162 | 0.780 | 0.525 | 0.364 | 0.235 | 109 | 0.970 |
| convex_plain | 162 | 0.813 | 0.568 | 0.327 | 0.238 | 109 | 0.984 |
| dense_plain+recency | 162 | 0.883 | 0.759 | 0.062 | 0.225 | 109 | 0.949 |
| convex_plain+recency | 162 | 0.963 | 0.907 | 0.012 | 0.222 | 109 | 0.976 |

## Scope: active

| method | n(ch) | nDCG@10 changed | Latest@1 | StaleAbove | StaleRate@10 | n(st) | nDCG@10 stable |
|---|---|---|---|---|---|---|---|
| bm25 | 162 | 0.990 | 0.975 | 0.000 | 0.001 | 109 | 0.991 |
| dense_plain | 162 | 0.948 | 0.889 | 0.000 | 0.001 | 109 | 0.968 |
| rrf_plain | 162 | 0.976 | 0.938 | 0.000 | 0.001 | 109 | 0.977 |
| convex_plain | 162 | 0.990 | 0.975 | 0.000 | 0.001 | 109 | 0.991 |
| dense_plain+recency | 162 | 0.951 | 0.889 | 0.000 | 0.001 | 109 | 0.957 |
| convex_plain+recency | 162 | 0.981 | 0.951 | 0.000 | 0.001 | 109 | 0.977 |

# E28 analysis (H16, H17)

Run `20261225-084906`. p95 in ms; 95% CIs from a 1-second block bootstrap (2000 resamples).

## H16: pairs with >= 2x p95 difference at 1 client, checked at 16 clients (no writes)

| group | faster | slower | ratio at 1 client | ratio at 16 [95% CI] | order kept |
|---|---|---|---|---|---|
| <0.1% | x_exact_halfvec | exact | 2.2 | 1.5 [1.4, 1.6] | yes |
| <0.1% | exact | hnsw_strict_ef40 | 24.6 | 48.2 [45.9, 50.0] | yes |
| <0.1% | partition_default | exact | 3.0 | 2.5 [2.4, 2.6] | yes |
| <0.1% | x_exact_halfvec | hnsw_strict_ef40 | 53.7 | 73.7 [68.6, 79.0] | yes |
| <0.1% | planner_default | hnsw_strict_ef40 | 30.8 | 39.9 [38.5, 40.8] | yes |
| <0.1% | partition_default | planner_default | 2.4 | 3.0 [2.9, 3.1] | yes |
| <0.1% | partition_default | hnsw_strict_ef40 | 72.6 | 119.8 [115.5, 123.0] | yes |
| <0.1% | partial_default | hnsw_strict_ef40 | 38.7 | 29.4 [28.5, 30.1] | yes |
| 0.1-1% | x_exact_halfvec | exact | 3.5 | 3.3 [3.2, 3.5] | yes |
| 0.1-1% | exact | hnsw_strict_ef40 | 3.0 | 5.6 [5.4, 6.0] | yes |
| 0.1-1% | partition_default | exact | 9.4 | 8.1 [7.7, 8.3] | yes |
| 0.1-1% | partial_default | exact | 4.4 | 1.6 [1.6, 1.7] | yes |
| 0.1-1% | x_exact_halfvec | planner_default | 4.6 | 7.0 [6.8, 7.2] | yes |
| 0.1-1% | x_exact_halfvec | hnsw_strict_ef40 | 10.5 | 18.7 [18.0, 19.6] | yes |
| 0.1-1% | partition_default | x_exact_halfvec | 2.7 | 2.4 [2.3, 2.5] | yes |
| 0.1-1% | planner_default | hnsw_strict_ef40 | 2.3 | 2.7 [2.6, 2.8] | yes |
| 0.1-1% | partition_default | planner_default | 12.4 | 16.9 [16.7, 17.2] | yes |
| 0.1-1% | partial_default | planner_default | 5.7 | 3.5 [3.4, 3.5] | yes |
| 0.1-1% | partition_default | hnsw_strict_ef40 | 28.2 | 45.4 [44.1, 46.9] | yes |
| 0.1-1% | partial_default | hnsw_strict_ef40 | 13.0 | 9.3 [9.0, 9.6] | yes |
| 0.1-1% | partition_default | partial_default | 2.2 | 4.9 [4.8, 5.0] | yes |
| 1-10% | x_exact_halfvec | exact | 3.4 | 3.5 [3.4, 3.6] | yes |
| 1-10% | planner_default | exact | 6.4 | 4.4 [4.2, 4.5] | yes |
| 1-10% | hnsw_strict_ef40 | exact | 6.0 | 4.0 [3.8, 4.2] | yes |
| 1-10% | partition_default | exact | 69.3 | 59.6 [58.4, 60.8] | yes |
| 1-10% | partial_default | exact | 66.5 | 76.6 [74.7, 78.5] | yes |
| 1-10% | partition_default | x_exact_halfvec | 20.4 | 17.0 [16.6, 17.4] | yes |
| 1-10% | partial_default | x_exact_halfvec | 19.6 | 21.8 [21.3, 22.5] | yes |
| 1-10% | partition_default | planner_default | 10.8 | 13.7 [13.4, 14.0] | yes |
| 1-10% | partial_default | planner_default | 10.3 | 17.5 [17.1, 18.0] | yes |
| 1-10% | partition_default | hnsw_strict_ef40 | 11.6 | 15.0 [14.4, 15.5] | yes |
| 1-10% | partial_default | hnsw_strict_ef40 | 11.2 | 19.2 [18.5, 19.9] | yes |
| >=10% | x_exact_halfvec | exact | 3.7 | 3.3 [3.3, 3.4] | yes |
| >=10% | planner_default | exact | 56.3 | 45.4 [44.8, 46.0] | yes |
| >=10% | hnsw_strict_ef40 | exact | 53.6 | 39.8 [38.0, 41.1] | yes |
| >=10% | partition_default | exact | 127.5 | 124.8 [123.3, 126.3] | yes |
| >=10% | partial_default | exact | 107.8 | 145.0 [142.6, 147.3] | yes |
| >=10% | planner_default | x_exact_halfvec | 15.2 | 13.6 [13.4, 13.8] | yes |
| >=10% | hnsw_strict_ef40 | x_exact_halfvec | 14.5 | 11.9 [11.4, 12.3] | yes |
| >=10% | partition_default | x_exact_halfvec | 34.5 | 37.4 [36.9, 37.8] | yes |
| >=10% | partial_default | x_exact_halfvec | 29.2 | 43.5 [42.7, 44.1] | yes |
| >=10% | partition_default | planner_default | 2.3 | 2.7 [2.7, 2.8] | yes |
| >=10% | partition_default | hnsw_strict_ef40 | 2.4 | 3.1 [3.0, 3.3] | yes |
| >=10% | partial_default | hnsw_strict_ef40 | 2.0 | 3.6 [3.5, 3.8] | yes |

Pairs: 44; swaps: 0. H16 supported.

## H17: read p95 at 8 clients, 50 inserts/s vs none

| strategy | group | p95 no writes | p95 with writes | change [95% CI] |
|---|---|---|---|---|
| partition_default | <0.1% | 1.74 | 1.79 | +2.6% [+1.9%, +3.2%] |
| partition_default | 0.1-1% | 3.19 | 3.25 | +2.0% [+0.9%, +3.1%] |
| partition_default | 1-10% | 3.49 | 3.41 | -2.5% [-3.5%, -1.5%] |
| partial_default | <0.1% | 4.28 | 4.49 | +4.7% [+3.8%, +5.6%] |
| partial_default | 0.1-1% | 9.47 | 9.82 | +3.6% [+2.4%, +4.9%] |
| partial_default | 1-10% | 3.40 | 3.39 | -0.2% [-1.3%, +0.7%] |

Largest rise +4.7%: H17 supported.

## Descriptive: write effect on p95 for every strategy (ratio with/without writes)

| strategy | clients | <0.1% | 0.1-1% | 1-10% | >=10% |
|---|---|---|---|---|---|
| exact | 1 | 1.01 | 1.00 | 1.01 | 0.99 |
| exact | 8 | 1.07 | 1.12 | 1.09 | 1.10 |
| exact | 16 | 1.35 | 1.14 | 1.10 | 1.00 |
| x_exact_halfvec | 1 | 1.02 | 1.08 | 1.07 | 1.09 |
| x_exact_halfvec | 8 | 1.05 | 1.13 | 1.06 | 1.04 |
| x_exact_halfvec | 16 | 1.10 | 1.17 | 1.08 | 1.04 |
| planner_default | 1 | 1.03 | 0.68 | 0.81 | 0.84 |
| planner_default | 8 | 1.03 | 0.71 | 0.85 | 0.93 |
| planner_default | 16 | 1.15 | 0.73 | 0.86 | 0.93 |
| hnsw_strict_ef40 | 1 | 0.95 | 0.95 | 0.74 | 0.82 |
| hnsw_strict_ef40 | 8 | 0.99 | 1.03 | 0.86 | 0.86 |
| hnsw_strict_ef40 | 16 | 0.91 | 0.90 | 0.76 | 0.88 |
| partition_default | 1 | 1.03 | 1.03 | 0.98 | 0.97 |
| partition_default | 8 | 1.03 | 1.02 | 0.97 | 1.00 |
| partition_default | 16 | 1.10 | 1.04 | 1.02 | 1.06 |
| partial_default | 1 | 1.07 | 1.03 | 0.98 | 0.90 |
| partial_default | 8 | 1.05 | 1.04 | 1.00 | 0.93 |
| partial_default | 16 | 1.04 | 1.04 | 0.94 | 0.88 |

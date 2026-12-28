# E31 analysis (H18, H19): write effect, randomized order

Run `20261225-095715`. Ratio of read p95 with 50 inserts/s to without, 8 clients, pooled over 3 repetitions; 95% CI from a 1-second block bootstrap within each cell (blocks resampled per cell, then pooled).

| strategy | group | p95 no writes | p95 writes | ratio [95% CI] | per-rep ratios |
|---|---|---|---|---|---|
| exact | <0.1% | 5.68 | 5.92 | 1.04 [1.03, 1.05] | 1.05, 1.02, 1.06 |
| exact | 0.1-1% | 26.44 | 29.62 | 1.12 [1.08, 1.16] | 1.13, 1.09, 1.17 |
| exact | 1-10% | 232.69 | 244.28 | 1.05 [1.03, 1.07] | 1.06, 1.04, 1.08 |
| exact | >=10% | 476.54 | 502.39 | 1.05 [1.04, 1.06] | 1.05, 1.04, 1.08 |
| x_exact_halfvec | <0.1% | 2.28 | 2.37 | 1.04 [1.02, 1.06] | 1.01, 1.09, 1.02 |
| x_exact_halfvec | 0.1-1% | 8.04 | 9.48 | 1.18 [1.15, 1.21] | 1.17, 1.24, 1.13 |
| x_exact_halfvec | 1-10% | 63.50 | 72.11 | 1.14 [1.11, 1.17] | 1.08, 1.24, 1.11 |
| x_exact_halfvec | >=10% | 162.51 | 172.95 | 1.06 [1.05, 1.07] | 1.06, 1.10, 1.04 |
| planner_default | <0.1% | 4.88 | 5.04 | 1.03 [1.03, 1.04] | 1.02, 1.05, 1.03 |
| planner_default | 0.1-1% | 45.86 | 34.51 | 0.75 [0.72, 0.78] | 0.89, 0.68, 0.69 |
| planner_default | 1-10% | 50.47 | 43.86 | 0.87 [0.84, 0.90] | 0.87, 0.85, 0.89 |
| planner_default | >=10% | 9.20 | 8.52 | 0.93 [0.91, 0.94] | 0.93, 0.92, 0.93 |
| hnsw_strict_ef40 | <0.1% | 153.58 | 152.75 | 0.99 [0.98, 1.01] | 1.02, 0.96, 0.99 |
| hnsw_strict_ef40 | 0.1-1% | 126.86 | 125.47 | 0.99 [0.98, 1.00] | 1.01, 0.99, 0.97 |
| hnsw_strict_ef40 | 1-10% | 57.07 | 44.62 | 0.78 [0.72, 0.86] | 0.80, 0.89, 0.72 |
| hnsw_strict_ef40 | >=10% | 9.94 | 9.14 | 0.92 [0.89, 0.95] | 0.94, 0.91, 0.91 |
| partition_default | <0.1% | 1.77 | 1.80 | 1.02 [1.01, 1.03] | 1.01, 1.01, 1.05 |
| partition_default | 0.1-1% | 3.07 | 3.11 | 1.01 [1.01, 1.02] | 1.01, 1.00, 1.04 |
| partition_default | 1-10% | 3.34 | 3.34 | 1.00 [0.99, 1.01] | 0.99, 0.98, 1.03 |
| partition_default | >=10% | 3.79 | 3.74 | 0.99 [0.98, 1.00] | 0.96, 0.98, 1.01 |
| partial_default | <0.1% | 4.26 | 4.62 | 1.08 [1.08, 1.09] | 1.06, 1.06, 1.12 |
| partial_default | 0.1-1% | 8.70 | 9.41 | 1.08 [1.07, 1.09] | 1.05, 1.03, 1.15 |
| partial_default | 1-10% | 3.20 | 3.28 | 1.02 [1.02, 1.03] | 1.02, 1.03, 1.01 |
| partial_default | >=10% | 3.60 | 3.60 | 1.00 [1.00, 1.01] | 1.00, 1.04, 0.96 |

H18: largest partition/partial ratio below 10% = 1.08 -> supported
H19: shared-index groups with CI entirely below 1 = 5 -> falsified


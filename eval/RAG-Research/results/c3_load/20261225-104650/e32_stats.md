# E32 analysis (H20, H21): write effect, corpus-row inserts, randomized order

Run `20261225-104650`. Ratio of read p95 with 50 inserts/s to without, 8 clients, pooled over 3 repetitions; 95% CI from a 1-second block bootstrap within each cell (blocks resampled per cell, then pooled).

| strategy | group | p95 no writes | p95 writes | ratio [95% CI] | per-rep ratios |
|---|---|---|---|---|---|
| exact | <0.1% | 5.71 | 5.88 | 1.03 [1.01, 1.05] | 1.03, 1.02, 1.04 |
| exact | 0.1-1% | 28.37 | 32.17 | 1.13 [1.09, 1.17] | 1.07, 1.04, 1.24 |
| exact | 1-10% | 240.33 | 259.52 | 1.08 [1.06, 1.09] | 1.09, 1.07, 1.09 |
| exact | >=10% | 481.21 | 514.51 | 1.07 [1.05, 1.08] | 1.05, 1.04, 1.08 |
| x_exact_halfvec | <0.1% | 2.23 | 2.35 | 1.05 [1.04, 1.07] | 1.07, 1.07, 1.03 |
| x_exact_halfvec | 0.1-1% | 8.38 | 9.29 | 1.11 [1.08, 1.14] | 1.10, 1.14, 1.10 |
| x_exact_halfvec | 1-10% | 66.77 | 73.49 | 1.10 [1.06, 1.14] | 1.08, 1.15, 1.08 |
| x_exact_halfvec | >=10% | 162.35 | 168.23 | 1.04 [1.03, 1.04] | 1.04, 1.04, 1.03 |
| planner_default | <0.1% | 4.96 | 5.21 | 1.05 [1.04, 1.06] | 1.04, 1.06, 1.05 |
| planner_default | 0.1-1% | 43.61 | 46.78 | 1.07 [1.03, 1.12] | 1.39, 1.08, 0.80 |
| planner_default | 1-10% | 91.21 | 93.81 | 1.03 [1.00, 1.07] | 0.97, 1.07, 1.08 |
| planner_default | >=10% | 9.46 | 10.39 | 1.10 [1.09, 1.12] | 1.07, 1.17, 1.08 |
| hnsw_strict_ef40 | <0.1% | 153.86 | 165.16 | 1.07 [1.06, 1.09] | 1.06, 1.08, 1.09 |
| hnsw_strict_ef40 | 0.1-1% | 121.27 | 129.79 | 1.07 [1.05, 1.09] | 1.07, 1.07, 1.08 |
| hnsw_strict_ef40 | 1-10% | 87.80 | 98.65 | 1.12 [1.07, 1.23] | 1.15, 1.20, 1.08 |
| hnsw_strict_ef40 | >=10% | 9.83 | 10.87 | 1.11 [1.07, 1.14] | 1.08, 1.09, 1.15 |
| partition_default | <0.1% | 1.76 | 1.77 | 1.00 [1.00, 1.01] | 0.98, 1.03, 1.00 |
| partition_default | 0.1-1% | 3.09 | 3.11 | 1.01 [1.00, 1.01] | 0.96, 1.05, 1.01 |
| partition_default | 1-10% | 3.42 | 3.41 | 1.00 [0.99, 1.00] | 0.94, 1.04, 1.01 |
| partition_default | >=10% | 3.70 | 3.70 | 1.00 [0.99, 1.01] | 0.94, 1.05, 1.02 |
| partial_default | <0.1% | 4.27 | 4.33 | 1.01 [1.01, 1.02] | 0.99, 1.02, 1.03 |
| partial_default | 0.1-1% | 8.93 | 9.09 | 1.02 [1.01, 1.02] | 0.99, 1.03, 1.03 |
| partial_default | 1-10% | 3.29 | 3.36 | 1.02 [1.02, 1.03] | 1.01, 1.03, 1.02 |
| partial_default | >=10% | 3.63 | 3.77 | 1.04 [1.03, 1.04] | 1.02, 1.07, 1.02 |

H20: largest partition/partial ratio below 10% = 1.02 -> supported
H21: shared-index groups with CI entirely below 1 = 0 -> supported


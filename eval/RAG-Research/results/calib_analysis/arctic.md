# Calibration policies (arctic)

runs: 20261225-170022,20261225-170803,20261225-171558,20261225-172249

## Target mean recall@10 0.95: 95 (run, tenant) pairs with >= 50 own evaluation queries, of 440 indexed

| policy | pairs | share meeting target [95% CI] | mean recall | median ms (mean over tenants) | exact-scan share |
|---|---|---|---|---|---|
| default ef 40 | 95 | 0.211 [0.126, 0.295] | 0.934 | 0.416 [0.400, 0.433] | 0.00 |
| stored vectors | 95 | 0.315 [0.242, 0.389] | 0.940 | 0.520 [0.458, 0.595] | 0.00 |
| borrowed | 95 | 0.973 [0.941, 0.996] | 0.977 | 1.476 [1.015, 2.288] | 0.00 |
| own log (10) | 95 | 0.853 [0.827, 0.880] | 0.973 | 2.552 [1.397, 4.258] | 0.03 |
| own log (50) | 64 | 0.948 [0.924, 0.969] | 0.972 | 2.552 [0.990, 5.209] | 0.02 |
| borrowed, one ef for all | 95 | 0.874 [0.800, 0.937] | 0.962 | 0.651 [0.623, 0.682] | 0.00 |
| pooled own logs, one ef for all | 95 | 0.861 [0.796, 0.923] | 0.962 | 0.645 [0.617, 0.675] | 0.00 |
| stored, one ef for all | 95 | 0.211 [0.137, 0.295] | 0.934 | 0.416 [0.400, 0.434] | 0.00 |
| exact half precision | 95 | 1.000 [1.000, 1.000] | 1.000 | 18.431 [15.385, 21.838] | 1.00 |
| oracle | 95 | 1.000 [1.000, 1.000] | 0.963 | 1.607 [0.619, 3.545] | 0.01 |

borrowed minus stored, paired: +0.658 [+0.575, +0.739]

latency ratio borrowed / borrowed, one ef for all (ratio of means, 95 units): 2.27 [1.62, 3.39]

latency ratio borrowed / own log (50) (ratio of means, 64 units): 0.73 [0.30, 2.23]

## Target mean recall@10 0.98: 95 (run, tenant) pairs with >= 50 own evaluation queries, of 440 indexed

| policy | pairs | share meeting target [95% CI] | mean recall | median ms (mean over tenants) | exact-scan share |
|---|---|---|---|---|---|
| default ef 40 | 95 | 0.000 [0.000, 0.000] | 0.934 | 0.416 [0.400, 0.433] | 0.00 |
| stored vectors | 95 | 0.163 [0.127, 0.202] | 0.960 | 1.147 [0.770, 1.762] | 0.01 |
| borrowed | 95 | 0.957 [0.933, 0.977] | 0.992 | 5.634 [3.572, 8.264] | 0.08 |
| own log (10) | 95 | 0.823 [0.798, 0.847] | 0.989 | 7.185 [5.400, 9.488] | 0.21 |
| own log (50) | 64 | 0.864 [0.802, 0.920] | 0.988 | 5.739 [2.955, 9.338] | 0.07 |
| borrowed, one ef for all | 95 | 0.347 [0.253, 0.442] | 0.974 | 0.896 [0.855, 0.939] | 0.00 |
| pooled own logs, one ef for all | 95 | 0.427 [0.335, 0.528] | 0.976 | 0.958 [0.912, 1.006] | 0.00 |
| stored, one ef for all | 95 | 0.000 [0.000, 0.000] | 0.934 | 0.416 [0.400, 0.433] | 0.00 |
| exact half precision | 95 | 1.000 [1.000, 1.000] | 1.000 | 18.431 [15.386, 21.924] | 1.00 |
| oracle | 95 | 1.000 [1.000, 1.000] | 0.984 | 2.736 [1.152, 5.173] | 0.02 |

borrowed minus stored, paired: +0.794 [+0.753, +0.833]

latency ratio borrowed / borrowed, one ef for all (ratio of means, 95 units): 6.28 [4.06, 8.97]

latency ratio borrowed / own log (50) (ratio of means, 64 units): 1.35 [0.92, 2.20]

## Bias of each calibration source at ef 40 (source recall minus own recall, all available queries)

borrowed: mean -0.026; at or below own in 92.6% of units
stored: mean +0.049; at or below own in 0.0% of units
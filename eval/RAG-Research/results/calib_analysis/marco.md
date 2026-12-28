# Calibration policies (marco)

runs: 20261226-021733,20261226-023352,20261226-024944,20261226-030346

## Target mean recall@10 0.95: 95 (run, tenant) pairs with >= 50 own evaluation queries, of 440 indexed

| policy | pairs | share meeting target [95% CI] | mean recall | median ms (mean over tenants) | exact-scan share |
|---|---|---|---|---|---|
| default ef 40 | 95 | 0.916 [0.863, 0.968] | 0.979 | 0.643 [0.627, 0.660] | 0.00 |
| stored vectors | 95 | 0.921 [0.864, 0.969] | 0.981 | 0.679 [0.646, 0.717] | 0.00 |
| borrowed | 95 | 0.976 [0.944, 0.999] | 0.987 | 0.900 [0.843, 0.962] | 0.00 |
| own log (10) | 95 | 0.978 [0.960, 0.992] | 0.987 | 2.149 [0.877, 4.349] | 0.01 |
| own log (50) | 64 | 0.988 [0.978, 0.996] | 0.983 | 0.912 [0.748, 1.132] | 0.00 |
| borrowed, one ef for all | 95 | 0.916 [0.853, 0.968] | 0.979 | 0.643 [0.628, 0.660] | 0.00 |
| pooled own logs, one ef for all | 95 | 0.916 [0.853, 0.968] | 0.979 | 0.643 [0.627, 0.660] | 0.00 |
| stored, one ef for all | 95 | 0.916 [0.853, 0.968] | 0.979 | 0.643 [0.627, 0.660] | 0.00 |
| exact half precision | 95 | 1.000 [1.000, 1.000] | 1.000 | 54.256 [44.992, 64.669] | 1.00 |
| oracle | 95 | 1.000 [1.000, 1.000] | 0.984 | 0.728 [0.656, 0.827] | 0.00 |

borrowed minus stored, paired: +0.055 [+0.016, +0.101]

latency ratio borrowed / borrowed, one ef for all (ratio of means, 95 units): 1.40 [1.33, 1.48]

latency ratio borrowed / own log (50) (ratio of means, 64 units): 1.11 [0.91, 1.31]

## Target mean recall@10 0.98: 95 (run, tenant) pairs with >= 50 own evaluation queries, of 440 indexed

| policy | pairs | share meeting target [95% CI] | mean recall | median ms (mean over tenants) | exact-scan share |
|---|---|---|---|---|---|
| default ef 40 | 95 | 0.768 [0.684, 0.842] | 0.979 | 0.643 [0.627, 0.660] | 0.00 |
| stored vectors | 95 | 0.905 [0.856, 0.948] | 0.988 | 2.344 [1.030, 4.800] | 0.00 |
| borrowed | 95 | 0.975 [0.943, 0.998] | 0.995 | 2.355 [1.411, 4.119] | 0.00 |
| own log (10) | 95 | 0.940 [0.915, 0.963] | 0.993 | 8.527 [4.172, 14.255] | 0.05 |
| own log (50) | 64 | 0.937 [0.903, 0.966] | 0.991 | 5.352 [1.204, 12.227] | 0.02 |
| borrowed, one ef for all | 95 | 0.817 [0.740, 0.887] | 0.983 | 0.787 [0.744, 0.827] | 0.00 |
| pooled own logs, one ef for all | 95 | 0.768 [0.684, 0.853] | 0.979 | 0.643 [0.627, 0.659] | 0.00 |
| stored, one ef for all | 95 | 0.768 [0.684, 0.853] | 0.979 | 0.643 [0.628, 0.660] | 0.00 |
| exact half precision | 95 | 1.000 [1.000, 1.000] | 1.000 | 54.256 [45.111, 64.921] | 1.00 |
| oracle | 95 | 1.000 [1.000, 1.000] | 0.988 | 5.430 [0.754, 12.858] | 0.02 |

borrowed minus stored, paired: +0.071 [+0.033, +0.116]

latency ratio borrowed / borrowed, one ef for all (ratio of means, 95 units): 2.99 [1.81, 5.19]

latency ratio borrowed / own log (50) (ratio of means, 64 units): 0.56 [0.18, 3.15]

## Bias of each calibration source at ef 40 (source recall minus own recall, all available queries)

borrowed: mean -0.016; at or below own in 92.6% of units
stored: mean +0.009; at or below own in 29.5% of units
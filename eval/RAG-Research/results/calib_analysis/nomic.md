# Calibration policies (nomic)

runs: 20261225-173015,20261225-174523,20261225-180030,20261225-181358

## Target mean recall@10 0.95: 95 (run, tenant) pairs with >= 50 own evaluation queries, of 440 indexed

| policy | pairs | share meeting target [95% CI] | mean recall | median ms (mean over tenants) | exact-scan share |
|---|---|---|---|---|---|
| default ef 40 | 95 | 0.979 [0.947, 1.000] | 0.990 | 0.610 [0.595, 0.625] | 0.00 |
| stored vectors | 95 | 0.986 [0.963, 1.000] | 0.990 | 0.678 [0.603, 0.819] | 0.00 |
| borrowed | 95 | 0.996 [0.990, 1.000] | 0.992 | 0.709 [0.666, 0.754] | 0.00 |
| own log (10) | 95 | 0.995 [0.988, 1.000] | 0.992 | 1.643 [0.702, 3.087] | 0.00 |
| own log (50) | 64 | 0.999 [0.998, 1.000] | 0.990 | 1.661 [0.639, 3.656] | 0.00 |
| borrowed, one ef for all | 95 | 0.979 [0.947, 1.000] | 0.990 | 0.610 [0.595, 0.625] | 0.00 |
| pooled own logs, one ef for all | 95 | 0.979 [0.947, 1.000] | 0.990 | 0.610 [0.595, 0.625] | 0.00 |
| stored, one ef for all | 95 | 0.979 [0.947, 1.000] | 0.990 | 0.610 [0.595, 0.626] | 0.00 |
| exact half precision | 95 | 1.000 [1.000, 1.000] | 1.000 | 54.139 [44.994, 64.390] | 1.00 |
| oracle | 95 | 1.000 [1.000, 1.000] | 0.990 | 0.621 [0.600, 0.646] | 0.00 |

borrowed minus stored, paired: +0.010 [+0.000, +0.028]

latency ratio borrowed / borrowed, one ef for all (ratio of means, 95 units): 1.16 [1.10, 1.22]

latency ratio borrowed / own log (50) (ratio of means, 64 units): 0.47 [0.21, 1.18]

## Target mean recall@10 0.98: 95 (run, tenant) pairs with >= 50 own evaluation queries, of 440 indexed

| policy | pairs | share meeting target [95% CI] | mean recall | median ms (mean over tenants) | exact-scan share |
|---|---|---|---|---|---|
| default ef 40 | 95 | 0.916 [0.863, 0.968] | 0.990 | 0.610 [0.595, 0.625] | 0.00 |
| stored vectors | 95 | 0.947 [0.903, 0.983] | 0.992 | 1.990 [0.687, 4.535] | 0.00 |
| borrowed | 95 | 0.986 [0.963, 1.000] | 0.996 | 2.783 [1.141, 5.711] | 0.01 |
| own log (10) | 95 | 0.984 [0.971, 0.995] | 0.994 | 4.814 [2.386, 8.409] | 0.02 |
| own log (50) | 64 | 0.992 [0.981, 1.000] | 0.993 | 3.970 [0.792, 9.316] | 0.01 |
| borrowed, one ef for all | 95 | 0.916 [0.853, 0.968] | 0.990 | 0.610 [0.594, 0.625] | 0.00 |
| pooled own logs, one ef for all | 95 | 0.916 [0.853, 0.968] | 0.990 | 0.610 [0.595, 0.625] | 0.00 |
| stored, one ef for all | 95 | 0.916 [0.853, 0.968] | 0.990 | 0.610 [0.595, 0.625] | 0.00 |
| exact half precision | 95 | 1.000 [1.000, 1.000] | 1.000 | 54.139 [45.063, 64.630] | 1.00 |
| oracle | 95 | 1.000 [1.000, 1.000] | 0.992 | 0.687 [0.619, 0.775] | 0.00 |

borrowed minus stored, paired: +0.039 [+0.004, +0.081]

latency ratio borrowed / borrowed, one ef for all (ratio of means, 95 units): 4.56 [1.89, 9.30]

latency ratio borrowed / own log (50) (ratio of means, 64 units): 0.94 [0.31, 6.19]

## Bias of each calibration source at ef 40 (source recall minus own recall, all available queries)

borrowed: mean -0.013; at or below own in 96.8% of units
stored: mean +0.004; at or below own in 29.5% of units
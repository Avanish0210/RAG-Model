# Calibration policies (se_marco)

runs: 20261226-031719,20261226-033124

## Target mean recall@10 0.95: 178 (run, tenant) pairs with >= 50 own evaluation queries, of 178 indexed

| policy | pairs | share meeting target [95% CI] | mean recall | median ms (mean over tenants) | exact-scan share |
|---|---|---|---|---|---|
| default ef 40 | 178 | 0.736 [0.640, 0.826] | 0.961 | 0.446 [0.422, 0.471] | 0.00 |
| stored vectors | 178 | 0.760 [0.677, 0.842] | 0.963 | 0.463 [0.431, 0.497] | 0.00 |
| borrowed | 178 | 1.000 [1.000, 1.000] | 0.997 | 2.865 [1.342, 4.994] | 0.01 |
| own log (10) | 178 | 0.970 [0.957, 0.983] | 0.982 | 0.800 [0.676, 0.945] | 0.00 |
| own log (50) | 178 | 0.990 [0.979, 0.997] | 0.980 | 0.667 [0.578, 0.761] | 0.00 |
| borrowed, one ef for all | 178 | 1.000 [1.000, 1.000] | 0.995 | 1.090 [0.997, 1.183] | 0.00 |
| pooled own logs, one ef for all | 178 | 0.736 [0.640, 0.820] | 0.961 | 0.446 [0.422, 0.471] | 0.00 |
| stored, one ef for all | 178 | 0.736 [0.646, 0.826] | 0.961 | 0.446 [0.423, 0.471] | 0.00 |
| exact half precision | 178 | 1.000 [1.000, 1.000] | 1.000 | 18.631 [13.894, 23.952] | 1.00 |
| oracle | 178 | 1.000 [1.000, 1.000] | 0.974 | 0.572 [0.502, 0.644] | 0.00 |

borrowed minus stored, paired: +0.240 [+0.160, +0.329]

latency ratio borrowed / borrowed, one ef for all (ratio of means, 89 units): 2.63 [1.29, 4.42]

latency ratio borrowed / own log (50) (ratio of means, 89 units): 4.30 [2.19, 6.92]

## Target mean recall@10 0.98: 178 (run, tenant) pairs with >= 50 own evaluation queries, of 178 indexed

| policy | pairs | share meeting target [95% CI] | mean recall | median ms (mean over tenants) | exact-scan share |
|---|---|---|---|---|---|
| default ef 40 | 178 | 0.275 [0.185, 0.365] | 0.961 | 0.446 [0.423, 0.471] | 0.00 |
| stored vectors | 178 | 0.346 [0.264, 0.432] | 0.972 | 0.596 [0.511, 0.687] | 0.00 |
| borrowed | 178 | 1.000 [1.000, 1.000] | 0.999 | 8.525 [4.300, 13.717] | 0.11 |
| own log (10) | 178 | 0.910 [0.892, 0.926] | 0.992 | 3.103 [1.903, 4.646] | 0.03 |
| own log (50) | 178 | 0.969 [0.959, 0.979] | 0.992 | 1.048 [0.863, 1.265] | 0.00 |
| borrowed, one ef for all | 178 | 1.000 [1.000, 1.000] | 0.999 | 1.726 [1.546, 1.912] | 0.00 |
| pooled own logs, one ef for all | 178 | 0.758 [0.674, 0.843] | 0.986 | 0.678 [0.628, 0.728] | 0.00 |
| stored, one ef for all | 178 | 0.275 [0.185, 0.365] | 0.961 | 0.446 [0.422, 0.471] | 0.00 |
| exact half precision | 178 | 1.000 [1.000, 1.000] | 1.000 | 18.631 [14.175, 24.089] | 1.00 |
| oracle | 178 | 1.000 [1.000, 1.000] | 0.988 | 0.826 [0.701, 0.965] | 0.00 |

borrowed minus stored, paired: +0.654 [+0.571, +0.738]

latency ratio borrowed / borrowed, one ef for all (ratio of means, 89 units): 4.94 [2.61, 7.59]

latency ratio borrowed / own log (50) (ratio of means, 89 units): 8.14 [4.73, 11.42]

## Bias of each calibration source at ef 40 (source recall minus own recall, all available queries)

borrowed: mean -0.125; at or below own in 100.0% of units
stored: mean +0.032; at or below own in 0.0% of units
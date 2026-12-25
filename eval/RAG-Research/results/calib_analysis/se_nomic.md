# Calibration policies (se_nomic)

runs: 20261226-002000,20261226-003327

## Target mean recall@10 0.95: 178 (run, tenant) pairs with >= 50 own evaluation queries, of 178 indexed

| policy | pairs | share meeting target [95% CI] | mean recall | median ms (mean over tenants) | exact-scan share |
|---|---|---|---|---|---|
| default ef 40 | 178 | 0.961 [0.921, 0.994] | 0.981 | 0.416 [0.396, 0.437] | 0.00 |
| stored vectors | 178 | 0.961 [0.916, 0.994] | 0.981 | 0.416 [0.395, 0.438] | 0.00 |
| borrowed | 178 | 1.000 [1.000, 1.000] | 0.997 | 0.942 [0.797, 1.101] | 0.00 |
| own log (10) | 178 | 0.991 [0.982, 0.999] | 0.987 | 0.544 [0.488, 0.603] | 0.00 |
| own log (50) | 178 | 0.997 [0.994, 1.000] | 0.985 | 0.476 [0.433, 0.521] | 0.00 |
| borrowed, one ef for all | 178 | 1.000 [1.000, 1.000] | 0.994 | 0.625 [0.586, 0.665] | 0.00 |
| pooled own logs, one ef for all | 178 | 0.961 [0.916, 0.994] | 0.981 | 0.416 [0.395, 0.438] | 0.00 |
| stored, one ef for all | 178 | 0.961 [0.916, 0.994] | 0.981 | 0.416 [0.396, 0.438] | 0.00 |
| exact half precision | 178 | 1.000 [1.000, 1.000] | 1.000 | 18.307 [13.660, 23.566] | 1.00 |
| oracle | 178 | 1.000 [1.000, 1.000] | 0.982 | 0.431 [0.402, 0.463] | 0.00 |

borrowed minus stored, paired: +0.039 [+0.006, +0.079]

latency ratio borrowed / borrowed, one ef for all (ratio of means, 89 units): 1.51 [1.35, 1.67]

latency ratio borrowed / own log (50) (ratio of means, 89 units): 1.98 [1.81, 2.16]

## Target mean recall@10 0.98: 178 (run, tenant) pairs with >= 50 own evaluation queries, of 178 indexed

| policy | pairs | share meeting target [95% CI] | mean recall | median ms (mean over tenants) | exact-scan share |
|---|---|---|---|---|---|
| default ef 40 | 178 | 0.646 [0.551, 0.742] | 0.981 | 0.416 [0.396, 0.438] | 0.00 |
| stored vectors | 178 | 0.668 [0.579, 0.760] | 0.981 | 0.431 [0.404, 0.460] | 0.00 |
| borrowed | 178 | 1.000 [1.000, 1.000] | 0.999 | 2.048 [1.371, 2.907] | 0.02 |
| own log (10) | 178 | 0.946 [0.929, 0.962] | 0.993 | 1.469 [0.975, 2.074] | 0.01 |
| own log (50) | 178 | 0.972 [0.957, 0.984] | 0.992 | 0.651 [0.572, 0.737] | 0.00 |
| borrowed, one ef for all | 178 | 1.000 [1.000, 1.000] | 0.998 | 1.015 [0.930, 1.100] | 0.00 |
| pooled own logs, one ef for all | 178 | 0.811 [0.752, 0.868] | 0.988 | 0.531 [0.499, 0.564] | 0.00 |
| stored, one ef for all | 178 | 0.646 [0.551, 0.736] | 0.981 | 0.416 [0.395, 0.437] | 0.00 |
| exact half precision | 178 | 1.000 [1.000, 1.000] | 1.000 | 18.307 [13.919, 23.711] | 1.00 |
| oracle | 178 | 1.000 [1.000, 1.000] | 0.989 | 0.554 [0.493, 0.621] | 0.00 |

borrowed minus stored, paired: +0.332 [+0.242, +0.424]

latency ratio borrowed / borrowed, one ef for all (ratio of means, 89 units): 2.02 [1.41, 2.72]

latency ratio borrowed / own log (50) (ratio of means, 89 units): 3.14 [2.30, 4.11]

## Bias of each calibration source at ef 40 (source recall minus own recall, all available queries)

borrowed: mean -0.088; at or below own in 100.0% of units
stored: mean +0.017; at or below own in 0.0% of units
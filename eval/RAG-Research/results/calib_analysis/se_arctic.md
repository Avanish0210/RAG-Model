# Calibration policies (se_arctic)

runs: 20261226-000507,20261226-001235

## Target mean recall@10 0.95: 178 (run, tenant) pairs with >= 50 own evaluation queries, of 178 indexed

| policy | pairs | share meeting target [95% CI] | mean recall | median ms (mean over tenants) | exact-scan share |
|---|---|---|---|---|---|
| default ef 40 | 178 | 0.624 [0.522, 0.725] | 0.946 | 0.331 [0.316, 0.346] | 0.00 |
| stored vectors | 178 | 0.624 [0.528, 0.720] | 0.948 | 0.335 [0.318, 0.352] | 0.00 |
| borrowed | 178 | 1.000 [0.999, 1.000] | 0.992 | 1.709 [0.993, 2.666] | 0.04 |
| own log (10) | 178 | 0.958 [0.944, 0.971] | 0.979 | 0.841 [0.619, 1.118] | 0.01 |
| own log (50) | 178 | 0.984 [0.975, 0.992] | 0.976 | 0.557 [0.467, 0.661] | 0.00 |
| borrowed, one ef for all | 178 | 0.961 [0.921, 0.994] | 0.986 | 0.627 [0.582, 0.673] | 0.00 |
| pooled own logs, one ef for all | 178 | 0.910 [0.848, 0.961] | 0.977 | 0.484 [0.453, 0.515] | 0.00 |
| stored, one ef for all | 178 | 0.624 [0.528, 0.719] | 0.946 | 0.331 [0.316, 0.347] | 0.00 |
| exact half precision | 178 | 1.000 [1.000, 1.000] | 1.000 | 6.375 [4.760, 8.186] | 1.00 |
| oracle | 178 | 1.000 [1.000, 1.000] | 0.968 | 0.460 [0.397, 0.533] | 0.00 |

borrowed minus stored, paired: +0.375 [+0.275, +0.475]

latency ratio borrowed / borrowed, one ef for all (ratio of means, 89 units): 2.73 [1.66, 4.09]

latency ratio borrowed / own log (50) (ratio of means, 89 units): 3.07 [1.97, 4.32]

## Target mean recall@10 0.98: 178 (run, tenant) pairs with >= 50 own evaluation queries, of 178 indexed

| policy | pairs | share meeting target [95% CI] | mean recall | median ms (mean over tenants) | exact-scan share |
|---|---|---|---|---|---|
| default ef 40 | 178 | 0.124 [0.062, 0.191] | 0.946 | 0.331 [0.316, 0.347] | 0.00 |
| stored vectors | 178 | 0.130 [0.069, 0.198] | 0.955 | 0.376 [0.342, 0.416] | 0.00 |
| borrowed | 178 | 1.000 [1.000, 1.000] | 0.997 | 3.600 [2.116, 5.394] | 0.14 |
| own log (10) | 178 | 0.902 [0.887, 0.916] | 0.992 | 2.211 [1.461, 3.114] | 0.09 |
| own log (50) | 178 | 0.968 [0.957, 0.978] | 0.991 | 1.254 [0.831, 1.767] | 0.03 |
| borrowed, one ef for all | 178 | 0.957 [0.912, 0.990] | 0.995 | 1.034 [0.944, 1.128] | 0.00 |
| pooled own logs, one ef for all | 178 | 0.803 [0.725, 0.877] | 0.986 | 0.627 [0.580, 0.677] | 0.00 |
| stored, one ef for all | 178 | 0.124 [0.067, 0.191] | 0.946 | 0.331 [0.316, 0.346] | 0.00 |
| exact half precision | 178 | 1.000 [1.000, 1.000] | 1.000 | 6.375 [4.856, 8.249] | 1.00 |
| oracle | 178 | 1.000 [1.000, 1.000] | 0.987 | 0.822 [0.594, 1.162] | 0.01 |

borrowed minus stored, paired: +0.870 [+0.800, +0.931]

latency ratio borrowed / borrowed, one ef for all (ratio of means, 89 units): 3.48 [2.17, 4.92]

latency ratio borrowed / own log (50) (ratio of means, 89 units): 2.87 [2.04, 4.04]

## Bias of each calibration source at ef 40 (source recall minus own recall, all available queries)

borrowed: mean -0.076; at or below own in 98.9% of units
stored: mean +0.049; at or below own in 0.0% of units
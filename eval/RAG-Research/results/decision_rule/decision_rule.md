# E23 decision-rule evaluation

Success: tenant mean recall@10 >= 0.98 and p95 <= B. Shares of tenants (query-weighted in brackets).

## Ha (20261225-071301), 200 tenants

| B ms | policy | tenants OK | query-weighted | mean nDCG change vs exact | fails: recall / latency |
|---|---|---|---|---|---|
| 20 | rule R (primary) | 97.5% | 77.9% | -0.0001 | 4 / 1 |
| 20 | rule R' (secondary) | 98.0% | 78.9% | -0.0001 | 4 / 0 |
| 20 | Singhal ladder | 94.0% | 66.7% | -0.0000 | 1 / 11 |
| 20 | planner default | 79.0% | 39.0% | -0.0047 | 42 / 30 |
| 20 | partitions for all | 97.5% | 73.1% | +0.0000 | 5 / 0 |
| 20 | exact for all | 81.5% | 46.2% | +0.0000 | 0 / 37 |
| 20 | oracle (upper bound) | 99.0% | | | |
| 50 | rule R (primary) | 94.0% | 61.6% | -0.0001 | 3 / 9 |
| 50 | rule R' (secondary) | 96.5% | 69.7% | -0.0001 | 3 / 4 |
| 50 | Singhal ladder | 96.5% | 72.0% | -0.0000 | 1 / 6 |
| 50 | planner default | 79.0% | 39.0% | -0.0047 | 42 / 25 |
| 50 | partitions for all | 97.5% | 73.1% | +0.0000 | 5 / 0 |
| 50 | exact for all | 90.5% | 54.6% | +0.0000 | 0 / 19 |
| 50 | oracle (upper bound) | 99.0% | | | |
| 100 | rule R (primary) | 95.5% | 72.8% | -0.0000 | 1 / 8 |
| 100 | rule R' (secondary) | 97.5% | 77.6% | -0.0001 | 3 / 2 |
| 100 | Singhal ladder | 98.5% | 79.7% | -0.0000 | 1 / 2 |
| 100 | planner default | 79.0% | 39.0% | -0.0047 | 42 / 0 |
| 100 | partitions for all | 97.5% | 73.1% | +0.0000 | 5 / 0 |
| 100 | exact for all | 94.5% | 67.9% | +0.0000 | 0 / 11 |
| 100 | oracle (upper bound) | 99.0% | | | |

## Hb (20261225-084310), 200 tenants

| B ms | policy | tenants OK | query-weighted | mean nDCG change vs exact | fails: recall / latency |
|---|---|---|---|---|---|
| 20 | rule R (primary) | 99.5% | 93.9% | -0.0000 | 1 / 0 |
| 20 | rule R' (secondary) | 99.5% | 93.9% | -0.0000 | 1 / 0 |
| 20 | Singhal ladder | 98.5% | 87.3% | +0.0000 | 0 / 3 |
| 20 | planner default | 86.0% | 51.4% | -0.0037 | 28 / 12 |
| 20 | partitions for all | 98.0% | 85.7% | -0.0002 | 4 / 0 |
| 20 | exact for all | 93.0% | 73.6% | +0.0000 | 0 / 14 |
| 20 | oracle (upper bound) | 99.5% | | | |
| 50 | rule R (primary) | 99.0% | 91.8% | -0.0001 | 1 / 1 |
| 50 | rule R' (secondary) | 99.5% | 93.9% | -0.0001 | 1 / 0 |
| 50 | Singhal ladder | 99.5% | 93.9% | +0.0000 | 0 / 1 |
| 50 | planner default | 86.0% | 51.4% | -0.0037 | 28 / 6 |
| 50 | partitions for all | 98.0% | 85.7% | -0.0002 | 4 / 0 |
| 50 | exact for all | 97.5% | 83.3% | +0.0000 | 0 / 5 |
| 50 | oracle (upper bound) | 99.5% | | | |
| 100 | rule R (primary) | 99.0% | 93.4% | +0.0000 | 0 / 2 |
| 100 | rule R' (secondary) | 99.5% | 93.9% | -0.0001 | 1 / 0 |
| 100 | Singhal ladder | 100.0% | 100.0% | +0.0000 | 0 / 0 |
| 100 | planner default | 86.0% | 51.4% | -0.0037 | 28 / 0 |
| 100 | partitions for all | 98.0% | 85.7% | -0.0002 | 4 / 0 |
| 100 | exact for all | 98.5% | 87.3% | +0.0000 | 0 / 3 |
| 100 | oracle (upper bound) | 100.0% | | | |

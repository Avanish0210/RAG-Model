# C3 robustness analysis (E12, E14, E15)

Run groups:

- **arctic_dataset**: `20261224-055914`
- **arctic_zipf**: `20261223-214133`, `20261223-233918`, `20261224-020715`, `20261224-042424`
- **nomic_dataset**: `20261223-193702`
- **nomic_final**: `20261222-093508`, `20261222-155430`, `20261222-203219`, `20261223-010358`
- **nomic_supp**: `20261223-073736`, `20261223-094350`, `20261223-121759`, `20261223-144340`

## H6: second embedder (arctic, 4 Zipf runs)

| check | bucket | arctic | nomic (E11) | holds? |
|---|---|---|---|---|
| H1: off ef40 recall < 0.9 and under-fill > 10% | <0.1% | 0.027, under 0.999 | 0.028, under 0.999 | yes |
| H1: off ef40 recall < 0.9 and under-fill > 10% | 0.1-1% | 0.086, under 0.980 | 0.095, under 0.981 | yes |
| H2 shortfall: strict ef40 recall < 0.95 | <0.1% | 0.558 (diff -0.442 [-0.452, -0.432], p_Holm 0.0020) | 0.631 (diff -0.369 [-0.381, -0.358]) | yes |
| H2 shortfall: strict ef40 recall < 0.95 | 0.1-1% | 0.721 (diff -0.279 [-0.302, -0.258], p_Holm 0.0020) | 0.842 (diff -0.158 [-0.164, -0.151]) | yes |
| H4: planner default loses recall vs exact | 0.1-1% | 0.883 (diff -0.117 [-0.158, -0.082], p_Holm 0.0020) | 0.973 (diff -0.027 [-0.039, -0.018]) | yes |
| H4: plans chosen | 0.1-1% | {'hnsw': 4086, 'btree': 5049} | | |
| H2 latency: strict ef40 / exact (median ratio) | <1% | <0.1%: 30.7x, 0.1-1%: 6.2x | 11.5x, 4.3x | |
| H3: nDCG drop smaller than recall drop | <0.1% | nDCG -0.067 vs recall -0.442 | | yes |
| H3: nDCG drop smaller than recall drop | 0.1-1% | nDCG -0.084 vs recall -0.279 | | yes |

**H6 verdict: supported.**

## H7: partial indexes vs partitions (nomic_supp)

| bucket | partial recall | partition recall | diff [95% CI] | within 0.01? | p95 partial / partition ms | ratio | within 2x? |
|---|---|---|---|---|---|---|---|
| <0.1% | 1.000 | 1.000 | +0.000 [+0.000, +0.000] | yes | 6.73 / 4.63 | 1.45 | yes |
| 0.1-1% | 0.993 | 0.993 | +0.000 [-0.000, +0.000] | yes | 6.72 / 4.73 | 1.42 | yes |
| 1-10% | 0.983 | 0.984 | -0.001 [-0.002, +0.000] | yes | 3.01 / 2.34 | 1.29 | yes |
| >=10% (descr.) | 0.963 | 0.963 | -0.000 [-0.002, +0.002] | yes | 3.11 / 2.47 | 1.26 | yes |

**H7 (nomic_supp): supported** (buckets under 10%).

## H7: partial indexes vs partitions (arctic_zipf)

| bucket | partial recall | partition recall | diff [95% CI] | within 0.01? | p95 partial / partition ms | ratio | within 2x? |
|---|---|---|---|---|---|---|---|
| <0.1% | 1.000 | 1.000 | +0.000 [+0.000, +0.000] | yes | 0.94 / 0.32 | 2.88 | no |
| 0.1-1% | 0.963 | 0.973 | -0.010 [-0.012, -0.007] | yes | 0.94 / 0.63 | 1.48 | yes |
| 1-10% | 0.923 | 0.923 | +0.000 [-0.002, +0.002] | yes | 0.86 / 0.75 | 1.15 | yes |
| >=10% (descr.) | 0.866 | 0.869 | -0.003 [-0.009, +0.005] | yes | 1.05 / 0.86 | 1.21 | yes |

**H7 (arctic_zipf): falsified** (buckets under 10%).

## Q3 (exploratory): half-precision exact scan vs exact (same runs)

| group | bucket | recall | p50 / p95 ms halfvec | p50 / p95 ms exact | median ratio |
|---|---|---|---|---|---|
| nomic_supp | <0.1% | 1.0000 | 1.85 / 2.70 | 5.37 / 7.36 | 0.34 |
| nomic_supp | 0.1-1% | 1.0000 | 4.01 / 9.03 | 12.57 / 42.75 | 0.32 |
| nomic_supp | 1-10% | 1.0000 | 56.13 / 146.13 | 187.47 / 481.82 | 0.30 |
| nomic_supp | >=10% | 1.0000 | 112.13 / 148.70 | 418.96 / 530.33 | 0.27 |
| arctic_zipf | <0.1% | 1.0000 | 0.44 / 0.69 | 2.43 / 3.32 | 0.18 |
| arctic_zipf | 0.1-1% | 1.0000 | 1.46 / 5.76 | 8.45 / 29.58 | 0.17 |
| arctic_zipf | 1-10% | 1.0000 | 52.41 / 119.80 | 169.31 / 403.30 | 0.31 |
| arctic_zipf | >=10% | 1.0000 | 117.82 / 131.75 | 343.57 / 470.56 | 0.34 |
| nomic_dataset | 0.1-1% | 1.0000 | 4.17 / 5.41 | 17.82 / 22.76 | 0.23 |
| nomic_dataset | 1-10% | 1.0000 | 13.82 / 30.45 | 103.74 / 257.34 | 0.13 |
| nomic_dataset | >=10% | 1.0000 | 148.61 / 157.95 | 922.63 / 977.55 | 0.16 |
| arctic_dataset | 0.1-1% | 1.0000 | 1.01 / 1.39 | 11.33 / 16.35 | 0.09 |
| arctic_dataset | 1-10% | 1.0000 | 7.49 / 20.05 | 75.12 / 179.99 | 0.10 |
| arctic_dataset | >=10% | 1.0000 | 101.85 / 109.84 | 697.65 / 748.84 | 0.15 |

## Tenant size at which an exact scan's p95 reaches 100 ms (per (run, tenant), Zipf runs)

| group | strategy | largest tenant with p95 < 100 ms | smallest with p95 >= 100 ms | log-log fit estimate | slope |
|---|---|---|---|---|---|
| nomic_final | exact | 17,537 | 14,797 | 24,453 | 0.75 |
| nomic_supp | exact | 11,591 | 12,110 | 18,046 | 0.82 |
| nomic_supp | x_exact_halfvec | 39,029 | 44,407 | 100,876 | 0.74 |
| arctic_zipf | exact | 13,299 | 14,667 | 18,451 | 1.04 |
| arctic_zipf | x_exact_halfvec | 44,856 | 54,814 | 72,665 | 1.07 |

## Tenant sizes in documents per bucket

| group | bucket | tenants (run, tenant) | min | median | max |
|---|---|---|---|---|---|
| arctic_dataset | 0.1-1% | 2 | 3,633 | 4,408 | 5,183 |
| arctic_dataset | 1-10% | 3 | 8,674 | 25,657 | 57,638 |
| arctic_dataset | >=10% | 2 | 171,332 | 347,131 | 522,931 |
| arctic_zipf | <0.1% | 260 | 355 | 568 | 793 |
| arctic_zipf | 0.1-1% | 477 | 796 | 1,477 | 7,916 |
| arctic_zipf | 1-10% | 57 | 7,956 | 16,667 | 67,288 |
| arctic_zipf | >=10% | 6 | 89,160 | 133,891 | 205,986 |
| nomic_dataset | 0.1-1% | 2 | 3,633 | 4,408 | 5,183 |
| nomic_dataset | 1-10% | 3 | 8,674 | 25,657 | 57,638 |
| nomic_dataset | >=10% | 2 | 171,332 | 347,131 | 522,931 |
| nomic_final | <0.1% | 260 | 355 | 568 | 793 |
| nomic_final | 0.1-1% | 477 | 796 | 1,477 | 7,916 |
| nomic_final | 1-10% | 57 | 7,956 | 16,667 | 67,288 |
| nomic_final | >=10% | 6 | 89,160 | 133,891 | 205,986 |
| nomic_supp | <0.1% | 260 | 355 | 568 | 793 |
| nomic_supp | 0.1-1% | 477 | 796 | 1,477 | 7,916 |
| nomic_supp | 1-10% | 57 | 7,956 | 16,667 | 67,288 |
| nomic_supp | >=10% | 6 | 89,160 | 133,891 | 205,986 |

## H8 (descriptive): strict ef40 recall, dataset tenants vs Zipf tenants of similar size (0.5x-2x)

| model | dataset tenant | size | recall (dataset tenant) [query-boot 95% CI] | Zipf tenants in range | Zipf recall (mean of tenants) | diff |
|---|---|---|---|---|---|---|
| nomic | nfcorpus | 3,633 | 0.746 [0.713, 0.776] | 180 | 0.891 | -0.145 |
| nomic | scifact | 5,183 | 0.856 [0.829, 0.881] | 129 | 0.904 | -0.048 |
| nomic | arguana | 8,674 | 0.983 [0.976, 0.989] | 78 | 0.904 | +0.079 |
| nomic | scidocs | 25,657 | 0.937 [0.925, 0.949] | 31 | 0.905 | +0.032 |
| nomic | fiqa | 57,638 | 0.925 [0.913, 0.936] | 14 | 0.913 | +0.012 |
| nomic | trec-covid | 171,332 | 0.805 [0.758, 0.852] | 6 | 0.921 | -0.116 |
| nomic | quora | 522,931 | 0.955 [0.946, 0.963] | 0 | nan | +nan |
| nomic | **H8: higher in 3 of 6 tenants** | | | | | |
| arctic | nfcorpus | 3,633 | 0.439 [0.394, 0.482] | 180 | 0.773 | -0.334 |
| arctic | scifact | 5,183 | 0.734 [0.700, 0.767] | 129 | 0.783 | -0.049 |
| arctic | arguana | 8,674 | 0.915 [0.897, 0.933] | 78 | 0.787 | +0.129 |
| arctic | scidocs | 25,657 | 0.789 [0.763, 0.813] | 31 | 0.787 | +0.001 |
| arctic | fiqa | 57,638 | 0.844 [0.824, 0.864] | 14 | 0.799 | +0.045 |
| arctic | trec-covid | 171,332 | 0.720 [0.657, 0.777] | 6 | 0.796 | -0.075 |
| arctic | quora | 522,931 | 0.891 [0.876, 0.906] | 0 | nan | +nan |
| arctic | **H8: higher in 3 of 6 tenants** | | | | | |

## Unfiltered reference (E14): shared HNSW, no tenant filter, top-10 vs numpy exact over all docs

| run | group | ef_search | recall@10 | p50 ms | n |
|---|---|---|---|---|---|
| `20261224-055914` | arctic_dataset | 40 | 0.943 | 0.44 | 500 |
| `20261224-055914` | arctic_dataset | 200 | 0.995 | 1.89 | 500 |
| `20261223-214133` | arctic_zipf | 40 | 0.927 | 0.46 | 500 |
| `20261223-214133` | arctic_zipf | 200 | 0.994 | 1.74 | 500 |
| `20261223-233918` | arctic_zipf | 40 | 0.921 | 0.48 | 500 |
| `20261223-233918` | arctic_zipf | 200 | 0.994 | 1.86 | 500 |
| `20261224-020715` | arctic_zipf | 40 | 0.927 | 0.54 | 500 |
| `20261224-020715` | arctic_zipf | 200 | 0.994 | 1.96 | 500 |
| `20261224-042424` | arctic_zipf | 40 | 0.917 | 0.49 | 500 |
| `20261224-042424` | arctic_zipf | 200 | 0.994 | 1.70 | 500 |
| `20261223-193702` | nomic_dataset | 40 | 0.998 | 1.05 | 500 |
| `20261223-193702` | nomic_dataset | 200 | 1.000 | 3.07 | 500 |

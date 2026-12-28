# All 43 predictions and their outcomes (full list behind the paragraph Predictions in Section IX)

| Prediction | Outcome |
|---|---|
| Forced generic plans lower recall by ≥ 0.05 in some size group | Held (−0.298) |
| Generic plans disable partial indexes, p95 ≥ 5× higher | Held (213×, 1–10%) |
| Half precision is ≥ 2× faster at p95 for 1–10% tenants | Failed (1.19×) |
| Constructed: borrowed meets 0.95 for ≥ 95% of tenants | Held (97.3%) ᵇ |
| Constructed: stored meets it for ≥ 20 points fewer | Held (65.8) |
| Constructed: per-tenant takes ≤ 0.8× the time of one ef | Failed (2.27×) |
| Constructed: borrowed recall ≤ own recall in ≥ 80% | Held (92.6%) |
| Sites: borrowed meets 0.95 for ≥ 95% of sites | Held (100%) |
| Sites: stored meets it for ≥ 20 points fewer | Held (37.5) |
| Sites: borrowed recall ≤ own recall in ≥ 80% | Held (98.9%) |
| Sites: borrowed takes ≤ 1.5× the time of own log | Failed (3.07×) |
| marco, sites: stored overstates in ≥ 90%, borrowed ≤ own in ≥ 80% | Held (100%, 100%) |
| marco: borrowed meets 0.95 for ≥ 95% of tenants, both corpora | Held (97.6%, 100%) ᵇ |
| marco, sites: stored meets 0.98 for ≥ 20 points fewer | Held (65.4) |
| marco, sites: borrowed ≥ 2 points above stored ×4 at 0.98 | Failed (0.5) |
| Calibrating all 89 sites takes < 5 minutes | Held (72 s, 122 s) |
| Hosts: regression serves ≥ 95% of new tenants on average, ≥ 92% in each case | Held (96.5%, 95.2%) |
| Hosts: regression faster than borrowed in ≥ 5 of 6, mean ratio ≥ 1.5 | Held (6, 1.55) |
| Hosts: regression clearly faster than one learned value in ≥ 4 of 6 | Failed (3) |
| Hosts: generated less strict than borrowed, ≥ 95% in fewer than 6 of 6 | Held (5) |
| Hosts, larger tenants: regression serves < 95% on average | Held (88.6%) |
| Hosts, larger tenants: borrowed ≥ 95%, above regression in ≥ 4 of 6 | Held (99.5%, 6) |
| Hosts, too-low defaults: borrowed approves < 2%, stored > 50% | Held (0.0%, 89.6%) |
| Hosts, good defaults: borrowed approves < 50% | Held (11.7%) |
| One learned value serves < 95% after a change of corpus (one direction) and of model | Held (93.6%, 92.2%) |
| Sites: generated serves ≥ 95% of sites on average | Held (99.2%) |
| Sites: generated serves fewer than borrowed, in less time | Held (100%; 1.20, 3.31 ms) ᶜ |
| 16 clients: learned value ≥ 1.4× the throughput of 320, higher in ≥ 5 of 6 | Held (1.56×, 5) |
| 16 clients: learned value ≥ 1.1× the throughput of borrowed | Held (1.16×) |
| 16 clients: p95 of the learned value ≤ 0.75× that of 320 | Held (0.54×) |
| 16 clients: generated ≥ 1.4× the throughput of 320, higher in ≥ 5 of 6 | Held (1.84×, 6) |
| 16 clients: generated ≥ 1.1× the throughput of borrowed | Held (1.36×) |
| 16 clients: generated ≥ 0.9× the throughput of the learned value | Held (1.17×) |
| Second generator, hosts: serves ≥ 95% on average | Held (96.1%) ᵈ |
| Second generator, sites: serves ≥ 95% on average | Held (99.7%) |
| Second generator: ≥ 95% in at least 10 of 12 cases | Held (11) |
| Second generator within 2 points of the first on both corpora | Held (−1.5, +0.5) |
| Constructed: first generator serves ≥ 95% on average | Held (97.8%) |
| Constructed: second generator serves ≥ 95% on average | Held (98.0%) |
| Constructed: first generator takes ≤ 0.8× the time of borrowed | Failed (1.90×) |
| Constructed, arctic: first generator ≥ 20 points above stored | Held (74.3) |
| Constructed: first generator serves fewer pairs above 30,000 documents than others | Held (96.2%, 98.2%) |

The first three refer to Section IV. Predictions for constructed tenants and sites refer to arctic unless marco is named, those for hosts to all six cases. ᵇ The 95% interval starts at 94%, so a value below 95% is not excluded. ᶜ Two predictions. Outcomes are those of the registered analyses (50 draws for the first two corpora) and can differ slightly from the text. ᵈ The 95% interval starts at 94.7%.

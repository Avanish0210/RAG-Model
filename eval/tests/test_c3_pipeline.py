import csv
import json

from ragbench import c3_pipeline as P


def write_run(root, name, tau, recalls, lat, queries="tune", seed=0):
    d = root / name
    d.mkdir()
    (d / "manifest.json").write_text(json.dumps({"args": {"queries": queries, "seed": seed, "tau": tau}}))
    with open(d / "per_query.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["strategy", "kind", "bucket", "recall@10", "latency_ms"])
        w.writeheader()
        for b, r in recalls.items():
            for _ in range(20):
                w.writerow({"strategy": "partition_default", "kind": "probe", "bucket": b, "recall@10": r, "latency_ms": lat})


def test_select_tau_rule(tmp_path):
    write_run(tmp_path, "a", 1000, {"<0.1%": 1.0, ">=10%": 0.995}, 3.0)
    write_run(tmp_path, "b", 5000, {"<0.1%": 1.0, ">=10%": 0.995}, 3.1)     # within 5% of the best -> larger tau wins
    write_run(tmp_path, "c", 20000, {"<0.1%": 1.0, ">=10%": 0.95}, 1.0)    # fastest but fails the recall floor
    write_run(tmp_path, "d", 50000, {"<0.1%": 1.0}, 0.1, queries="report", seed=1)   # reporting runs are ignored
    tau, cand = P.select_tau(tmp_path)
    assert tau == 5000 and set(cand) == {1000, 5000, 20000}


def test_signflip_known_answers():
    import numpy as np
    from ragbench import c3_stats as S
    cl = np.repeat(np.arange(40), 5).astype(str)
    assert S.signflip(np.full(200, 0.3), cl, n=20000) < 1e-4          # all clusters agree -> tiny p
    rng = np.random.default_rng(1)
    assert S.signflip(rng.normal(size=200), cl, n=20000) > 0.05       # pure noise -> not significant
    assert S.signflip(np.ones(10), np.array(["a"] * 5 + ["b"] * 5), n=1000) >= 0.5   # 2 clusters: floor 2/4

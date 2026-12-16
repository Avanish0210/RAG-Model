import csv
import json

from ragbench import datasets, run_baselines


def test_loader(home):
    ds = datasets.load("synth", home / "datasets", "test")
    assert len(ds.corpus) == 120 and len(ds.queries) == 32
    assert all(len(r) == 1 and list(r.values()) == [2] for r in ds.qrels.values())
    sub = datasets.subsample(ds, 50, seed=1, max_queries=5)
    assert len(sub.queries) == 5 and 5 <= len(sub.corpus) <= 60
    for q in sub.queries:
        assert set(sub.qrels[q]) <= set(sub.corpus)


def test_end_to_end_fake_embedder(home):
    args = run_baselines.parse(["--dataset", "synth", "--embedder", "fake", "--variants", "plain,nomic_prefix"])
    out = run_baselines.run(args)
    for f in ["summary.csv", "summary.md", "per_query.csv", "comparisons.csv", "manifest.json", "runs_top100.json"]:
        assert (out / f).exists(), f
    rows = {r["run"]: r for r in csv.DictReader(open(out / "summary.csv", encoding="utf-8"))}
    for name in ["bm25", "dense_plain", "dense_nomic_prefix", "rrf_bm25_plain", "convex_bm25_plain",
                 "convex_cv_bm25_plain"]:
        assert name in rows
        assert 0.0 <= float(rows[name]["ndcg@10_mean"]) <= 1.0
    assert float(rows["bm25"]["ndcg@10_mean"]) > 0.95        # every query names a unique term of its target doc
    meta = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert meta["n_queries"] == 32 and meta["alpha"]["plain"] in [round(a / 10, 1) for a in range(11)]
    assert not meta["smoke_only"]


def test_cache_is_reused_and_guarded(home):
    a = run_baselines.parse(["--dataset", "synth", "--embedder", "fake", "--variants", "plain"])
    run_baselines.run(a)
    shards = list((home / "cache").rglob("shard_*.npy"))
    assert shards
    run_baselines.run(a)                                       # second run reuses shards
    assert sorted(shards) == sorted((home / "cache").rglob("shard_*.npy"))


def test_cv_alpha_is_out_of_fold_and_deterministic():
    import numpy as np
    from ragbench.run_baselines import ALPHA_GRID, cv_alphas
    qids = [f"q{i}" for i in range(20)]
    # alpha=0.3 is best on every query except q0, where alpha=1.0 is a perfect (outlier) score
    per_alpha = {a: {q: (0.9 if a == 0.3 else 0.5) for q in qids} for a in ALPHA_GRID}
    per_alpha[1.0]["q0"] = 5.0
    assign, chosen = cv_alphas(per_alpha, qids, folds=5, seed=0)
    assert set(assign) == set(qids) and len(chosen) == 5
    assert all(a in ALPHA_GRID for a in assign.values())
    # the fold containing q0 never saw q0 in training, so it picks 0.3 like everyone else
    assert assign["q0"] == 0.3 and set(chosen) == {0.3}
    assert cv_alphas(per_alpha, qids, folds=5, seed=0) == (assign, chosen)
    assert cv_alphas(per_alpha, qids, folds=5, seed=1)[0] != {} 


def test_untuned_label(home):
    out = run_baselines.run(run_baselines.parse(
        ["--dataset", "synth", "--embedder", "fake", "--variants", "plain", "--no-tune"]))
    assert "untuned default" in (out / "summary.md").read_text(encoding="utf-8")
    assert "tuned on None" not in (out / "summary.md").read_text(encoding="utf-8")

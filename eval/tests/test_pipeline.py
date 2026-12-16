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
    for name in ["bm25", "dense_plain", "dense_nomic_prefix", "rrf_bm25_plain", "convex_bm25_plain"]:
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

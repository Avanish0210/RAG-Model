import csv
import os

import numpy as np
import pytest
from ragbench import oracle, rerank, retrieval, run_baselines


def test_oracle_headroom(tmp_path):
    rows = []
    for q in range(10):
        a, b = (1.0, 0.0) if q < 5 else (0.0, 1.0)
        rows += [("A", f"q{q}", a), ("B", f"q{q}", b), ("F", f"q{q}", 0.5)]
    p = tmp_path / "per_query.csv"
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["run", "qid", "ndcg@10"])
        w.writerows(rows)
    r = oracle.analyse(oracle.load(p), "A", "B", "F")
    assert r["oracle_choice"] == 1.0 and r["A"] == 0.5 and r["a_wins"] == 5 and r["b_wins"] == 5
    assert r["headroom_over_fused"] == pytest.approx(0.5)
    assert r["headroom_over_best_single"] == pytest.approx(0.5)


def test_rerank_lists_orders_head_and_keeps_tail():
    cands = [("d1", 9.0), ("d2", 8.0), ("d3", 7.0), ("d4", 6.0)]
    texts = {"d1": "unrelated words", "d2": "alpha beta gamma", "d3": "alpha", "d4": "alpha beta gamma delta"}
    out = rerank.rerank_lists(rerank.OverlapReranker(), ["alpha beta gamma"], [cands], texts, depth=3)[0]
    assert [d for d, _ in out] == ["d2", "d3", "d1", "d4"]       # head reranked, tail below it
    assert out[2][1] > out[3][1]                                  # tail scores stay below the head


def test_bm25_nostem_differs_from_stemmed():
    ids, texts = ["a", "b"], ["running runners run", "apple banana"]
    stem = retrieval.BM25(ids, texts, stem=True).search(["runs"], 2)
    nostem = retrieval.BM25(ids, texts, stem=False).search(["runs"], 2)
    assert stem and stem[0][0][0] == "a"          # 'runs' stems to 'run'
    assert nostem == [[]]                         # no match without stemming


def test_pipeline_rerank_and_bm25_nostem(home):
    out = run_baselines.run(run_baselines.parse(
        ["--dataset", "synth", "--embedder", "fake", "--variants", "plain", "--bm25-nostem",
         "--rerank", "overlap-test", "--rerank-depth", "20", "--rerank-batch-size", "4", "--rerank-device", "cpu"]))
    names = {r["run"] for r in csv.DictReader(open(out / "summary.csv", encoding="utf-8"))}
    assert {"bm25_nostem", "rerank_overlap-test_plain"} <= names
    comps = (out / "comparisons.csv").read_text(encoding="utf-8")
    assert "rerank_overlap-test_plain" in comps and "bm25_nostem" in comps
    pq = oracle.load(out / "per_query.csv")
    assert oracle.analyse(pq, "dense_plain", "bm25", "convex_bm25_plain")["n_queries"] == 32
    import json
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["args"]["rerank_batch_size"] == 4
    assert manifest["args"]["rerank_device"] == "cpu"


DSN = os.environ.get("BENCH_TEST_PG_DSN")


@pytest.mark.skipif(not DSN, reason="BENCH_TEST_PG_DSN not set")
def test_pg_ablation_runs(home, monkeypatch):
    import psycopg
    monkeypatch.setattr("ragbench.config.PG_SCHEMA", "bench_test")
    out = run_baselines.run(run_baselines.parse(
        ["--dataset", "synth", "--embedder", "fake", "--variants", "plain", "--with-pg", "--pg-dsn", DSN, "--pg-ablation"]))
    names = {r["run"] for r in csv.DictReader(open(out / "summary.csv", encoding="utf-8"))}
    expected = {"pg_or"} | {f"pg_or_{r}_n{n}" for r, n in run_baselines.PG_ABLATION}
    assert expected <= names
    with psycopg.connect(DSN, autocommit=True) as c:
        c.execute("DROP SCHEMA IF EXISTS bench_test CASCADE")


@pytest.mark.skipif(not DSN, reason="BENCH_TEST_PG_DSN not set")
def test_pg_rejects_bad_rank_args():
    from ragbench.pgfts import PgFts
    f = PgFts(DSN, "public", "t_unused")
    with pytest.raises(ValueError):
        f.search("x", 5, "or", rank="1; drop table x", norm=0)
    with pytest.raises(ValueError):
        f.search("x", 5, "or", rank="cd", norm=99)
    f.close()

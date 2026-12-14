import random

import numpy as np
import pytest
from ragbench import metrics


def _random_case(seed, nq=40, nd=300):
    rng = random.Random(seed)
    docs = [f"d{i}" for i in range(nd)]
    qrels, run = {}, {}
    for q in range(nq):
        qrels[f"q{q}"] = {d: rng.choice([1, 1, 2, 3]) for d in rng.sample(docs, rng.randint(1, 8))}
        run[f"q{q}"] = {d: rng.random() for d in rng.sample(docs, 150)}
    return qrels, run


def test_matches_ranx():
    ranx = pytest.importorskip("ranx")
    qrels, run = _random_case(7)
    res = ranx.evaluate(ranx.Qrels(qrels), ranx.Run(run), ["ndcg@10", "recall@100", "recall@10", "mrr@10"])
    for m in ["ndcg@10", "recall@100", "recall@10", "mrr@10"]:
        ours = np.mean(list(metrics.per_query(run, qrels, m).values()))
        assert ours == pytest.approx(res[m], abs=1e-9), m


def test_missing_query_scores_zero():
    qrels = {"a": {"x": 1}, "b": {"y": 1}}
    run = {"a": {"x": 1.0}}
    assert metrics.per_query(run, qrels, "ndcg@10") == {"a": 1.0, "b": 0.0}


def test_holm_and_bootstrap():
    adj = metrics.holm([0.01, 0.04, 0.03])
    assert adj == pytest.approx([0.03, 0.06, 0.06])
    a = np.r_[np.full(50, 0.8), np.full(50, 0.7)]
    b = np.full(100, 0.5)
    assert metrics.paired_bootstrap_p(a, b) < 0.01
    assert metrics.paired_bootstrap_p(a, a) > 0.9
    mean, lo, hi = metrics.bootstrap_ci(a)
    assert lo <= mean <= hi

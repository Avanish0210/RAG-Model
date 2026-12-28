from collections import Counter

import numpy as np
import pytest

from ragbench import tenants as T


def synth(n_docs=20000, n_q=600, seed=1):
    rng = np.random.default_rng(seed)
    docs = [f"d{i}" for i in range(n_docs)]
    qrels = {}
    for i in range(n_q):
        k = int(rng.integers(1, 4))
        qrels[f"q{i}"] = {docs[j]: 1 for j in rng.choice(n_docs, k, replace=False)}
    qrels["q_empty"] = {"not_in_corpus": 1}
    qrels["q_zero"] = {docs[0]: 0}
    return docs, qrels


def test_targets_are_zipf():
    t = T.zipf_targets(1000, 4, 1.0)
    assert t.sum() == pytest.approx(1000)
    assert t[0] / t[1] == pytest.approx(2.0) and t[0] / t[3] == pytest.approx(4.0)


def test_every_doc_assigned_and_queries_colocated():
    docs, qrels = synth()
    doc_t, q_t = T.assign_tenants(docs, qrels, 50, 1.1, seed=0)
    assert set(doc_t) == set(docs)
    assert "q_empty" not in q_t and "q_zero" not in q_t
    for q, t in q_t.items():
        assert all(doc_t[d] == t for d, r in qrels[q].items() if r > 0)


def test_sizes_follow_zipf():
    docs, qrels = synth()
    doc_t, _ = T.assign_tenants(docs, qrels, 50, 1.1, seed=0)
    c = Counter(doc_t.values())
    target = T.zipf_targets(len(docs), 50, 1.1)
    got = np.array([c.get(t, 0) for t in range(50)])
    # small components (1-4 docs) allow a near-exact fill
    assert np.max(np.abs(got - target)) <= 5
    assert np.corrcoef(np.log(got + 1), np.log(target))[0, 1] > 0.99


def test_deterministic_and_seed_sensitive():
    docs, qrels = synth()
    a = T.assign_tenants(docs, qrels, 20, 1.0, seed=3)
    b = T.assign_tenants(docs, qrels, 20, 1.0, seed=3)
    c = T.assign_tenants(docs, qrels, 20, 1.0, seed=4)
    assert a == b and a[0] != c[0]


def test_size_buckets():
    doc_t = {f"d{i}": (0 if i < 950 else 1 if i < 995 else 2) for i in range(1000)}
    b = T.size_buckets(doc_t)
    assert b == {0: ">=10%", 1: "1-10%", 2: "0.1-1%"}

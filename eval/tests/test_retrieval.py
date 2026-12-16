import numpy as np
import pytest
from ragbench import retrieval
from ragbench.pgfts import or_query


def test_rrf_prefers_docs_in_both_lists():
    a = [("x", 9), ("y", 8), ("z", 7)]
    b = [("y", 5), ("w", 4), ("x", 3)]
    fused = retrieval.rrf_fuse([a, b], k=60)
    assert [d for d, _ in fused][:2] == ["y", "x"]
    assert fused[0][1] == pytest.approx(1 / 62 + 1 / 61)


def test_convex_extremes():
    dense = [("a", 0.9), ("b", 0.5), ("c", 0.1)]
    sparse = [("c", 10.0), ("b", 5.0), ("a", 0.0)]
    assert retrieval.convex_fuse(dense, sparse, 1.0)[0][0] == "a"
    assert retrieval.convex_fuse(dense, sparse, 0.0)[0][0] == "c"


def test_dense_exact_matches_numpy():
    rng = np.random.default_rng(0)
    m = rng.normal(size=(500, 32)).astype(np.float32)
    m /= np.linalg.norm(m, axis=1, keepdims=True)
    ids = [f"d{i}" for i in range(500)]
    q = m[[3, 77]] + 0.01
    res = retrieval.DenseExact(ids, m).search(q, 5)
    assert res[0][0][0] == "d3" and res[1][0][0] == "d77"
    assert all(res[0][i][1] >= res[0][i + 1][1] for i in range(4))


def test_bm25_finds_keyword_doc():
    ids = ["a", "b", "c"]
    texts = ["the cat sat on the mat", "quantum chromodynamics lattice gauge", "dogs run in parks"]
    res = retrieval.BM25(ids, texts).search(["lattice gauge theory", "the"], 3)
    assert res[0][0][0] == "b"
    assert res[1] == []          # only a stop word -> nothing


# Same expectations as the Java TsQueryBuilderTest: the two implementations must agree.
@pytest.mark.parametrize("text,expected", [
    ("What is dependency injection?", "what | is | dependency | injection"),
    ("Spring boot SPRING", "spring | boot"),
    (None, ""), ("   ", ""), ("?!.,;", ""),
    ("a&b | !c (d) e:* f<->g 'h' \\ ", "a | b | c | d | e | f | g | h"),
    ("EMP-4821 Zürich", "emp | 4821 | zürich"),
])
def test_or_query_matches_java(text, expected):
    assert or_query(text) == expected


def test_or_query_caps_terms():
    q = or_query(" ".join(f"term{i}" for i in range(100)))
    assert len(q.split(" | ")) == 32

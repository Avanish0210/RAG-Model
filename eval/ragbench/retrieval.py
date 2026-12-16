"""Retrievers (exact dense, BM25) and score-fusion functions.

A ranked list for one query is  list[(doc_id, score)]  sorted by descending score.
"""
from __future__ import annotations

import numpy as np

RankedList = list  # list[tuple[str, float]]


class DenseExact:
    """Exact cosine kNN by brute force. No ANN index, so no approximation error in the baseline."""

    def __init__(self, doc_ids: list[str], matrix: np.ndarray):
        self.doc_ids = doc_ids
        self.matrix = np.ascontiguousarray(matrix, dtype=np.float32)

    def search(self, query_vecs: np.ndarray, k: int, chunk: int = 256) -> list[RankedList]:
        k = min(k, len(self.doc_ids))
        out: list[RankedList] = []
        for i in range(0, len(query_vecs), chunk):
            sims = query_vecs[i:i + chunk] @ self.matrix.T
            top = np.argpartition(-sims, k - 1, axis=1)[:, :k]
            for row, idx in zip(sims, top):
                idx = np.sort(idx)                                  # ties: lower corpus index first
                idx = idx[np.argsort(-row[idx], kind="stable")]
                out.append([(self.doc_ids[j], float(row[j])) for j in idx])
        return out


class BM25:
    """Lucene-style BM25 (bm25s), English stop words and Snowball stemming."""

    def __init__(self, doc_ids: list[str], texts: list[str], k1: float = 1.2, b: float = 0.75, stem: bool = True):
        import bm25s
        import Stemmer
        self._bm25s = bm25s
        self.stemmer = Stemmer.Stemmer("english") if stem else None
        self.doc_ids = doc_ids
        tokens = bm25s.tokenize(texts, stopwords="en", stemmer=self.stemmer, show_progress=False)
        self.model = bm25s.BM25(k1=k1, b=b, method="lucene")
        self.model.index(tokens, show_progress=False)

    def search(self, queries: list[str], k: int) -> list[RankedList]:
        k = min(k, len(self.doc_ids))
        out: list[RankedList] = []
        for q in queries:
            toks = self._bm25s.tokenize([q], stopwords="en", stemmer=self.stemmer,
                                        return_ids=False, show_progress=False)
            if not toks[0]:
                out.append([])
                continue
            res, scores = self.model.retrieve(toks, k=k, show_progress=False)
            out.append([(self.doc_ids[int(i)], float(s)) for i, s in zip(res[0], scores[0]) if s > 0])
        return out


def to_run(qids: list[str], lists: list[RankedList]) -> dict:
    return {q: {d: s for d, s in lst} for q, lst in zip(qids, lists)}


def rrf_fuse(lists: list[RankedList], k: int = 60, depth: int = 100) -> RankedList:
    """Reciprocal Rank Fusion (Cormack et al., 2009)."""
    score: dict[str, float] = {}
    for lst in lists:
        for rank, (d, _) in enumerate(lst, start=1):
            score[d] = score.get(d, 0.0) + 1.0 / (k + rank)
    return sorted(score.items(), key=lambda x: (-x[1], x[0]))[:depth]


def _minmax(lst: RankedList) -> dict[str, float]:
    if not lst:
        return {}
    vals = [s for _, s in lst]
    lo, hi = min(vals), max(vals)
    if hi == lo:
        return {d: 1.0 for d, _ in lst}
    return {d: (s - lo) / (hi - lo) for d, s in lst}


def convex_fuse(dense: RankedList, sparse: RankedList, alpha: float, depth: int = 100) -> RankedList:
    """alpha * minmax(dense) + (1 - alpha) * minmax(sparse); a document missing from a list gets 0 there."""
    a, b = _minmax(dense), _minmax(sparse)
    score = {d: alpha * a.get(d, 0.0) + (1 - alpha) * b.get(d, 0.0) for d in set(a) | set(b)}
    return sorted(score.items(), key=lambda x: (-x[1], x[0]))[:depth]

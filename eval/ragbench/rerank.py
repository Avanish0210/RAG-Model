"""Cross-encoder reranking of a candidate list (second stage after hybrid retrieval)."""
from __future__ import annotations

import re


class CrossEncoderReranker:
    """Wraps sentence-transformers CrossEncoder. Needs: pip install sentence-transformers (and a CUDA torch for the GPU).

    Suggested models for a 6 GB GPU: cross-encoder/ms-marco-MiniLM-L-6-v2 (fast, ~90 MB) or BAAI/bge-reranker-base.
    """

    def __init__(self, model_name: str, device: str | None = None, batch_size: int = 16, max_length: int = 512):
        from sentence_transformers import CrossEncoder
        self.model = CrossEncoder(model_name, device=device, max_length=max_length)
        self.batch_size = batch_size
        self.name = model_name

    def score(self, query: str, texts: list[str]) -> list[float]:
        return [float(s) for s in self.model.predict([(query, t) for t in texts], batch_size=self.batch_size,
                                                     show_progress_bar=False)]


class OverlapReranker:
    """Test double: scores by the fraction of query words found in the document. No model download."""
    name = "overlap-test"

    def score(self, query: str, texts: list[str]) -> list[float]:
        q = set(re.findall(r"\w+", query.lower()))
        return [len(q & set(re.findall(r"\w+", t.lower()))) / max(len(q), 1) for t in texts]


def make_reranker(name: str, batch_size: int = 16, device: str | None = None):
    return OverlapReranker() if name == "overlap-test" else CrossEncoderReranker(
        name, device=device, batch_size=batch_size)


def rerank_lists(reranker, queries: list[str], candidate_lists: list[list], texts_by_id: dict[str, str],
                 depth: int, out_depth: int = 100) -> list[list]:
    """Rerank the top `depth` candidates of each list; the rest keep their order below the reranked ones."""
    out = []
    for q, cands in zip(queries, candidate_lists):
        head, tail = cands[:depth], cands[depth:]
        if not head:
            out.append([])
            continue
        scores = reranker.score(q, [texts_by_id[d] for d, _ in head])
        ranked = sorted(zip((d for d, _ in head), scores), key=lambda x: (-x[1], x[0]))
        floor = min(scores) - 1.0
        rest = [(d, floor - i * 1e-6) for i, (d, _) in enumerate(tail)]
        out.append((ranked + rest)[:out_depth])
    return out

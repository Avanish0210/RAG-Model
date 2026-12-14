"""Ranking metrics and statistics. Per-query values are kept so tests and CIs are possible."""
from __future__ import annotations

import math

import numpy as np
from scipy import stats

Run = dict  # qid -> {doc_id: score}


def _ranked(scores: dict[str, float], k: int) -> list[str]:
    # deterministic tie-break on doc id
    return [d for d, _ in sorted(scores.items(), key=lambda x: (-x[1], x[0]))[:k]]


def ndcg_at_k(scores, rel, k=10) -> float:
    ranked = _ranked(scores, k)
    dcg = sum(rel.get(d, 0) / math.log2(i + 2) for i, d in enumerate(ranked) if rel.get(d, 0) > 0)
    ideal = sorted((r for r in rel.values() if r > 0), reverse=True)[:k]
    idcg = sum(r / math.log2(i + 2) for i, r in enumerate(ideal))
    return dcg / idcg if idcg > 0 else 0.0


def recall_at_k(scores, rel, k=100) -> float:
    relevant = {d for d, r in rel.items() if r > 0}
    if not relevant:
        return 0.0
    return len(relevant & set(_ranked(scores, k))) / len(relevant)


def mrr_at_k(scores, rel, k=10) -> float:
    for i, d in enumerate(_ranked(scores, k)):
        if rel.get(d, 0) > 0:
            return 1.0 / (i + 1)
    return 0.0


METRICS = {
    "ndcg@10": lambda s, r: ndcg_at_k(s, r, 10),
    "recall@10": lambda s, r: recall_at_k(s, r, 10),
    "recall@100": lambda s, r: recall_at_k(s, r, 100),
    "mrr@10": lambda s, r: mrr_at_k(s, r, 10),
}


def per_query(run: Run, qrels: dict, metric: str) -> dict[str, float]:
    """Every query in qrels counts; a query with no results scores 0."""
    fn = METRICS[metric]
    return {q: fn(run.get(q, {}), rel) for q, rel in qrels.items()}


def bootstrap_ci(values, n_boot=10000, alpha=0.05, seed=0) -> tuple[float, float, float]:
    v = np.asarray(list(values), dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(v), size=(n_boot, len(v)))
    means = v[idx].mean(axis=1)
    return float(v.mean()), float(np.quantile(means, alpha / 2)), float(np.quantile(means, 1 - alpha / 2))


def paired_bootstrap_p(a, b, n_boot=10000, seed=0) -> float:
    """Two-sided p-value for mean(a-b) != 0 (bootstrap of the paired differences, centred under H0)."""
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    obs = d.mean()
    rng = np.random.default_rng(seed)
    centred = d - obs
    idx = rng.integers(0, len(d), size=(n_boot, len(d)))
    boot = centred[idx].mean(axis=1)
    return float((np.sum(np.abs(boot) >= abs(obs)) + 1) / (n_boot + 1))


def wilcoxon_p(a, b) -> float:
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    if np.allclose(d, 0):
        return 1.0
    return float(stats.wilcoxon(d, zero_method="wilcox").pvalue)


def holm(pvals: list[float]) -> list[float]:
    """Holm-Bonferroni adjusted p-values (controls family-wise error)."""
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj, running = [0.0] * m, 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return adj


def cohens_d_paired(a, b) -> float:
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    sd = d.std(ddof=1)
    return float(d.mean() / sd) if sd > 0 else 0.0

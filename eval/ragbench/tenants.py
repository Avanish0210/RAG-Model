"""Synthetic multi-tenant split for the C3 tenant-filter study.

A pooled corpus (several BEIR datasets, ids prefixed by dataset) is divided into `n_tenants` tenants whose sizes follow a
Zipf law (tenant t of 1..T gets a share proportional to 1 / t**s). Constraint: every query and all of its relevant
documents land in the same tenant, so tenant-filtered retrieval can still be scored with the original qrels.

Method: union-find over (query, relevant doc) pairs gives "components" that must stay together; unjudged documents are
singleton components. Components are visited largest first (random tie-break) and each goes to a tenant drawn with
probability proportional to that tenant's remaining deficit (target size minus current size). Deterministic for a seed.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np


def zipf_targets(n_docs: int, n_tenants: int, s: float) -> np.ndarray:
    w = 1.0 / np.arange(1, n_tenants + 1) ** s
    return w / w.sum() * n_docs


class _UF:
    def __init__(self):
        self.p: dict = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[ra] = rb


def assign_tenants(doc_ids: list[str], qrels: dict[str, dict[str, int]], n_tenants: int, s: float,
                   seed: int = 0) -> tuple[dict[str, int], dict[str, int]]:
    """Returns (doc -> tenant, query -> tenant). Tenant 0 is the largest. Queries with no relevant doc are dropped."""
    docs = set(doc_ids)
    uf = _UF()
    for d in doc_ids:
        uf.find(("d", d))
    judged_q = []
    for q, rel in qrels.items():
        pos = [d for d, r in rel.items() if r > 0 and d in docs]
        if not pos:
            continue
        judged_q.append(q)
        for d in pos:
            uf.union(("q", q), ("d", d))
    comps: dict = defaultdict(list)
    for d in doc_ids:
        comps[uf.find(("d", d))].append(d)
    rng = np.random.default_rng(seed)
    roots = list(comps)
    tiebreak = rng.permutation(len(roots))
    order = sorted(range(len(roots)), key=lambda i: (-len(comps[roots[i]]), tiebreak[i]))
    target = zipf_targets(len(doc_ids), n_tenants, s)
    size = np.zeros(n_tenants)
    doc_t: dict[str, int] = {}
    root_t: dict = {}
    for i in order:
        members = comps[roots[i]]
        deficit = np.clip(target - size, 0, None)
        if deficit.sum() <= 0:
            t = int(np.argmin(size / target))
        else:
            t = int(rng.choice(n_tenants, p=deficit / deficit.sum()))
        size[t] += len(members)
        root_t[roots[i]] = t
        for d in members:
            doc_t[d] = t
    q_t = {q: root_t[uf.find(("q", q))] for q in judged_q}
    return doc_t, q_t


def size_buckets(doc_t: dict[str, int]) -> dict[int, str]:
    """Selectivity bucket per tenant (share of the whole corpus): <0.1%, 0.1-1%, 1-10%, >=10%."""
    n = len(doc_t)
    counts: dict = defaultdict(int)
    for t in doc_t.values():
        counts[t] += 1
    def b(c):
        f = c / n
        return "<0.1%" if f < 0.001 else "0.1-1%" if f < 0.01 else "1-10%" if f < 0.1 else ">=10%"
    return {t: b(c) for t, c in counts.items()}

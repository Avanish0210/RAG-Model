"""Build the BEIR-compatible `lifecycle-*` benchmark from per-article revision snapshots.

Idea: every distinct passage text that ever appears in a snapshot becomes a document (deduplicated by text). A passage that
exists in the latest snapshot is "active"; older wordings of it are "stale versions". A *changed* query asks about a fact
whose wording changed between snapshots (gold = latest wording, stale wordings are the distractors). A *stable* control
query targets a passage that never changed (checks that a freshness mechanism does not hurt ordinary retrieval).
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .wiki import Revision, split_passages

TOKEN = re.compile(r"[A-Za-z0-9]+(?:[.,][0-9]+)*")
NUM = re.compile(r"\d")


def tokens(text: str) -> list[str]:
    return [t.lower() for t in TOKEN.findall(text)]


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def doc_id(article: str, text: str) -> str:
    return f"{re.sub(r'[^A-Za-z0-9]+', '_', article)}:{hashlib.sha1(text.encode()).hexdigest()[:10]}"


@dataclass
class Version:
    text: str
    first_seen: float
    last_seen: float
    is_latest: bool


@dataclass
class ArticleResult:
    article: str
    docs: dict[str, Version] = field(default_factory=dict)
    changed: list[dict] = field(default_factory=list)     # {gold, stale:[ids], tokens:[...], text}
    stable: list[dict] = field(default_factory=list)      # {gold, text}


def changed_number_tokens(old: str, new: str) -> list[str]:
    """Numeric tokens (numbers, years, dates) present in `new` but not in `old` — the 'fact' that changed."""
    old_t = set(tokens(old))
    return [t for t in dict.fromkeys(tokens(new)) if NUM.search(t) and t not in old_t]


def process_article(article: str, revisions: list[Revision], match_threshold: float = 0.5,
                    min_ratio_change: float = 0.98) -> ArticleResult:
    """Align passages of the latest snapshot with earlier snapshots and classify them changed / stable."""
    res = ArticleResult(article)
    if len(revisions) < 2:
        return res
    revisions = sorted(revisions, key=lambda r: r.epoch)
    per_rev = [split_passages(r.text) for r in revisions]
    for rev, passages in zip(revisions, per_rev):
        for p in passages:
            did = doc_id(article, p)
            v = res.docs.get(did)
            if v is None:
                res.docs[did] = Version(p, rev.epoch, rev.epoch, False)
            else:
                v.first_seen, v.last_seen = min(v.first_seen, rev.epoch), max(v.last_seen, rev.epoch)
    latest = per_rev[-1]
    for p in latest:
        res.docs[doc_id(article, p)].is_latest = True
    old_tok = [[(q, set(tokens(q))) for q in ps] for ps in per_rev[:-1]]
    for p in latest:
        gold, ptok = doc_id(article, p), set(tokens(p))
        stale_ids, fact_tokens, chain_same = [], [], 0
        for rev_passages in old_tok:
            best, score = None, 0.0
            for q, qt in rev_passages:
                s = jaccard(ptok, qt)
                if s > score:
                    best, score = q, s
            if best is None or score < match_threshold:
                continue                      # passage did not exist (or was rewritten beyond recognition) at that time
            if best == p:
                chain_same += 1
                continue
            stale_ids.append(doc_id(article, best))
            fact_tokens += changed_number_tokens(best, p)
        stale_ids = [s for s in dict.fromkeys(stale_ids) if s != gold]
        if stale_ids and fact_tokens:
            res.changed.append({"gold": gold, "stale": stale_ids, "tokens": list(dict.fromkeys(fact_tokens)), "text": p})
        elif not stale_ids and chain_same >= len(old_tok) - 1 and chain_same >= 1:
            res.stable.append({"gold": gold, "text": p})
    return res


def heuristic_query(article: str, text: str, mask_tokens: list[str]) -> str | None:
    """Masked-sentence query: the sentence holding the changed fact, with the changed values removed.

    Stale and latest wordings both match it lexically, so only freshness can separate them. It is a *cloze* style query,
    not a natural question: supply `query_fn` (e.g. an LLM) for natural questions and report both.
    """
    mask = {m.lower() for m in mask_tokens}
    for s in sentences(text):
        toks = TOKEN.findall(s)
        if mask & {t.lower() for t in toks}:
            kept = [t for t in s.split() if not (mask & {x.lower() for x in TOKEN.findall(t)})]
            q = f"{article} {' '.join(kept)}".strip()
            return q if len(q.split()) >= 5 else None
    return None


def stable_query(article: str, text: str) -> str | None:
    """Control query: the passage's first sentence with its digits removed (mimics an ordinary lookup of stable text)."""
    s = sentences(text)
    if not s:
        return None
    kept = [t for t in s[0].split() if not NUM.search(t)]
    q = f"{article} {' '.join(kept)}"
    return q if len(q.split()) >= 5 else None


def assign_split(article: str, fractions=(0.6, 0.1, 0.3)) -> str:
    """Deterministic split BY ARTICLE (so no article leaks between train and test)."""
    h = int(hashlib.sha1(article.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return "train" if h < fractions[0] else "dev" if h < fractions[0] + fractions[1] else "test"


def build(articles: dict[str, list[Revision]], out: Path, asof: float | None = None, query_fn=None,
          max_changed_per_article: int = 5, max_stable_per_article: int = 5, name: str = "lifecycle-v0") -> dict:
    """Write the benchmark into `out` (BEIR layout + lifecycle.json). Returns a stats dict."""
    corpus, queries, qrels, meta_docs, stale, qtype, qsplit = [], [], {"train": [], "dev": [], "test": []}, {}, {}, {}, {}
    latest_epoch = max((r.epoch for revs in articles.values() for r in revs), default=0.0)
    for article in sorted(articles):
        res = process_article(article, articles[article])
        for did, v in res.docs.items():
            corpus.append({"_id": did, "title": article, "text": v.text})
            meta_docs[did] = {"article": article, "first_seen": v.first_seen, "last_seen": v.last_seen,
                              "is_latest": v.is_latest}
        split = assign_split(article)
        picked = [("changed", c) for c in res.changed[:max_changed_per_article]] + \
                 [("stable", c) for c in res.stable[:max_stable_per_article]]
        for i, (kind, c) in enumerate(picked):
            if kind == "changed":
                q = (query_fn(article, c["text"], c["tokens"]) if query_fn else None) or \
                    heuristic_query(article, c["text"], c["tokens"])
            else:
                q = stable_query(article, c["text"])
            if not q:
                continue
            qid = f"{re.sub(r'[^A-Za-z0-9]+', '_', article)}-{kind[0]}{i}"
            queries.append({"_id": qid, "text": q, "type": kind, "article": article})
            qrels[split].append((qid, c["gold"], 1))
            qtype[qid], qsplit[qid] = kind, split
            if kind == "changed":
                stale[qid] = c["stale"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "qrels").mkdir(exist_ok=True)
    (out / "corpus.jsonl").write_text("\n".join(json.dumps(c) for c in corpus), encoding="utf-8")
    (out / "queries.jsonl").write_text("\n".join(json.dumps(q) for q in queries), encoding="utf-8")
    for split, rows in qrels.items():
        (out / "qrels" / f"{split}.tsv").write_text(
            "query-id\tcorpus-id\tscore\n" + "".join(f"{q}\t{d}\t{s}\n" for q, d, s in rows), encoding="utf-8")
    (out / "lifecycle.json").write_text(json.dumps(
        {"name": name, "asof": asof or latest_epoch, "docs": meta_docs, "stale": stale, "qtype": qtype,
         "qsplit": qsplit}), encoding="utf-8")
    stats = {"articles": len(articles), "docs": len(corpus), "active_docs": sum(m["is_latest"] for m in meta_docs.values()),
             "queries": len(queries), "changed": sum(t == "changed" for t in qtype.values()),
             "stable": sum(t == "stable" for t in qtype.values()),
             "per_split": {s: len(r) for s, r in qrels.items()}}
    (out / "stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    return stats

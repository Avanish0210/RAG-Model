"""Evaluate retrieval baselines on the lifecycle benchmark.

    python -m ragbench.lifecycle.run_lifecycle --dataset lifecycle-v0 --variants plain

Two scopes: `all` = every historical version is searchable (what a naive re-ingestion pipeline gives you), `active` = results
restricted to the latest versions (soft-deactivation as in the Java app; done as a post-filter on the top-200, so an
active-scope list can hold fewer than 10 documents). Hyper-parameters (alpha; recency alpha/half-life) are tuned on the train
articles and reported on the test articles. Splits are by article.

Metrics, per query type (changed / stable):
  nDCG@10      gold = the latest wording of the passage
  Latest@1     top-1 is the gold (latest) wording                      [changed queries]
  StaleAbove   a stale wording of the gold ranks above the gold        [changed queries]
  StaleRate@10 share of the top-10 that are stale wordings of the gold [changed queries]
"""
from __future__ import annotations

import argparse
import csv
import datetime
import json
from pathlib import Path

import numpy as np

from .. import config, datasets, manifest, metrics, retrieval
from ..embed import _slug, embed_corpus_cached
from ..run_baselines import ALPHA_GRID, DEPTH, FUSE_DEPTH, make_embedder

REC_ALPHAS = [0.3, 0.5, 0.7, 0.8, 0.9]
REC_HALF_LIVES = [30, 90, 180, 365, 730]     # days
DAY = 86400.0


def recency_rerank(base: list, first_seen: dict, asof: float, alpha: float, half_life_days: float, depth: int = FUSE_DEPTH):
    """alpha * minmax(base score) + (1 - alpha) * 0.5 ** (age / half_life); age = time since the text first appeared."""
    mm = retrieval._minmax(base)
    score = {d: alpha * s + (1 - alpha) * 0.5 ** (max(asof - first_seen[d], 0.0) / DAY / half_life_days) for d, s in mm.items()}
    return sorted(score.items(), key=lambda x: (-x[1], x[0]))[:depth]


def restrict_active(lst: list, is_latest: dict, depth: int = FUSE_DEPTH):
    return [(d, s) for d, s in lst if is_latest[d]][:depth]


def lifecycle_metrics(lists: dict, qrels: dict, stale: dict, qtype: dict) -> dict:
    """lists: qid -> ranked [(doc, score)]. Returns {qtype: {metric: [per-query values]}} (values kept for CIs/tests)."""
    out: dict = {"changed": {}, "stable": {}}
    run = {q: dict(l) for q, l in lists.items()}
    # only the queries being evaluated: per_query scores every qrels entry, absent ones as 0
    nd = metrics.per_query(run, {q: qrels[q] for q in lists}, "ndcg@10")
    for q, v in nd.items():
        out[qtype[q]].setdefault("ndcg@10", []).append(v)
    for q, lst in lists.items():
        if qtype[q] != "changed":
            continue
        gold = next(d for d, s in qrels[q].items() if s > 0)
        ids = [d for d, _ in lst]
        st = set(stale.get(q, []))
        g_rank = ids.index(gold) if gold in ids else 10 ** 9
        s_rank = min((i for i, d in enumerate(ids) if d in st), default=10 ** 9)
        top10 = ids[:10]
        out["changed"].setdefault("latest@1", []).append(1.0 if ids[:1] == [gold] else 0.0)
        out["changed"].setdefault("stale_above", []).append(1.0 if s_rank < g_rank else 0.0)
        out["changed"].setdefault("stale_rate@10", []).append(sum(d in st for d in top10) / 10.0)
    return out


def _mean(x):
    return float(np.mean(x)) if len(x) else float("nan")


def tune_objective(lists, qids, qrels):
    run = {q: dict(lists[q]) for q in qids}
    return _mean(list(metrics.per_query(run, {q: qrels[q] for q in qids}, "ndcg@10").values()))


def run(args) -> Path:
    root = config.subdir("datasets")
    base = datasets.download(args.dataset, root)
    life = json.loads((base / "lifecycle.json").read_text(encoding="utf-8"))
    splits = {s: datasets.load(args.dataset, root, s) for s in ("train", "dev", "test")
              if (base / "qrels" / f"{s}.tsv").exists()}
    ds0 = next(iter(splits.values()))
    corpus = ds0.corpus
    qrels, queries = {}, {}
    for d in splits.values():
        qrels.update(d.qrels)
        queries.update(d.queries)
    qtype = life["qtype"]
    stale = life["stale"]
    first_seen = {d: m["first_seen"] for d, m in life["docs"].items()}
    is_latest = {d: m["is_latest"] for d, m in life["docs"].items()}
    asof = life["asof"]
    tr = sorted(splits["train"].queries) if "train" in splits else []
    ev_split = args.eval_split if args.eval_split in splits else next(iter(splits))
    ev = sorted(splits[ev_split].queries)
    if not tr:
        print("WARNING: no train queries; tuning on the evaluation queries (optimistic).")
        tr = ev
    print(f"{args.dataset}: {len(corpus)} docs ({sum(is_latest.values())} active), train {len(tr)}, eval[{ev_split}] {len(ev)} queries")

    doc_ids = sorted(corpus)
    texts = [f"{corpus[d]['title']} {corpus[d]['text']}".strip() for d in doc_ids]
    qids = sorted(queries)
    qtexts = [queries[q] for q in qids]
    bm25 = retrieval.BM25(doc_ids, texts)
    bm25_l = dict(zip(qids, bm25.search(qtexts, DEPTH)))
    results: dict = {}          # (scope, method) -> {qid: list}
    variants = [v.strip() for v in args.variants.split(",") if v.strip()]
    chosen = {}
    for v in variants:
        emb = make_embedder(args.embedder, v, args.model, config.OLLAMA_URL)
        cache = config.subdir("cache", "emb", _slug(args.dataset), _slug(emb.model), v)
        dmat = embed_corpus_cached(emb, doc_ids, texts, cache)
        dense_l = dict(zip(qids, retrieval.DenseExact(doc_ids, dmat).search(emb.embed(qtexts, "query"), DEPTH)))
        rrf_l = {q: retrieval.rrf_fuse([dense_l[q], bm25_l[q]], depth=FUSE_DEPTH) for q in qids}
        best_a = max(ALPHA_GRID, key=lambda a: (tune_objective(
            {q: retrieval.convex_fuse(dense_l[q], bm25_l[q], a, FUSE_DEPTH) for q in tr}, tr, qrels), -abs(a - 0.5)))
        convex_l = {q: retrieval.convex_fuse(dense_l[q], bm25_l[q], best_a, FUSE_DEPTH) for q in qids}
        chosen[f"convex_alpha_{v}"] = best_a
        methods = {f"bm25": bm25_l, f"dense_{v}": dense_l, f"rrf_{v}": rrf_l, f"convex_{v}": convex_l}
        for tag, basel in ((f"dense_{v}", dense_l), (f"convex_{v}", convex_l)):
            grid = [(a, h) for a in REC_ALPHAS for h in REC_HALF_LIVES]
            def obj(p, basel=basel):
                return tune_objective({q: recency_rerank(basel[q], first_seen, asof, *p) for q in tr}, tr, qrels)
            a, h = max(grid, key=obj)
            chosen[f"recency_{tag}"] = {"alpha": a, "half_life_days": h}
            methods[f"{tag}+recency"] = {q: recency_rerank(basel[q], first_seen, asof, a, h) for q in qids}
        for name, lists in methods.items():
            results[("all", name)] = lists
            results[("active", name)] = {q: restrict_active(l, is_latest) for q, l in lists.items()}

    rows, per_query_rows = [], []
    for (scope, name), lists in results.items():
        ev_lists = {q: lists[q] for q in ev}
        m = lifecycle_metrics(ev_lists, qrels, stale, qtype)
        for q in ev:                                   # per-query values, for paired tests
            one = lifecycle_metrics({q: ev_lists[q]}, qrels, stale, qtype)[qtype[q]]
            per_query_rows.append({"scope": scope, "method": name, "qid": q, "qtype": qtype[q],
                                   **{k: v[0] for k, v in one.items()}})
        for kind in ("changed", "stable"):
            row = {"scope": scope, "method": name, "qtype": kind, "n": len(m[kind].get("ndcg@10", []))}
            for k, vals in m[kind].items():
                mean, lo, hi = metrics.bootstrap_ci(vals, n_boot=2000) if vals else (float("nan"),) * 3
                row[k], row[k + "_lo"], row[k + "_hi"] = mean, lo, hi
            rows.append(row)
    meta = manifest.collect(vars(args), config.OLLAMA_URL if args.embedder == "ollama" else None, args.model)
    meta.update({"dataset": args.dataset, "eval_split": ev_split, "n_train": len(tr), "n_eval": len(ev),
                 "chosen_hparams": chosen, "n_docs": len(corpus), "n_active": int(sum(is_latest.values()))})
    out = config.subdir("results", _slug(args.dataset), datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    fields = ["scope", "method", "qtype", "n"] + [f"{k}{s}" for k in ("ndcg@10", "latest@1", "stale_above", "stale_rate@10")
                                                  for s in ("", "_lo", "_hi")]
    with open(out / "lifecycle_summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore", restval="")
        w.writeheader()
        w.writerows(rows)
    with open(out / "per_query.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["scope", "method", "qid", "qtype", "ndcg@10", "latest@1", "stale_above",
                                          "stale_rate@10"], restval="")
        w.writeheader()
        w.writerows(per_query_rows)
    (out / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    md = render(rows, meta)
    (out / "lifecycle_summary.md").write_text(md, encoding="utf-8")
    print(md)
    print(f"\nSaved to {out}")
    return out


def render(rows: list, meta: dict) -> str:
    f = lambda r, k: ("" if k not in r or r[k] != r[k] else f"{r[k]:.3f}")
    lines = [f"# {meta['dataset']} ({meta['eval_split']}, {meta['n_eval']} queries; tuned on {meta['n_train']} train queries)", "",
             f"Docs: {meta['n_docs']} ({meta['n_active']} active). Chosen hyper-parameters: `{meta['chosen_hparams']}`", ""]
    for scope in ("all", "active"):
        lines += [f"## Scope: {scope}", "",
                  "| method | n(ch) | nDCG@10 changed | Latest@1 | StaleAbove | StaleRate@10 | n(st) | nDCG@10 stable |",
                  "|---|---|---|---|---|---|---|---|"]
        names = list(dict.fromkeys(r["method"] for r in rows))
        for n in names:
            ch = next(r for r in rows if r["scope"] == scope and r["method"] == n and r["qtype"] == "changed")
            st = next(r for r in rows if r["scope"] == scope and r["method"] == n and r["qtype"] == "stable")
            lines.append(f"| {n} | {ch['n']} | {f(ch, 'ndcg@10')} | {f(ch, 'latest@1')} | {f(ch, 'stale_above')} | "
                         f"{f(ch, 'stale_rate@10')} | {st['n']} | {f(st, 'ndcg@10')} |")
        lines.append("")
    return "\n".join(lines)


def parse(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", default="lifecycle-v0")
    ap.add_argument("--eval-split", default="test")
    ap.add_argument("--variants", default="plain")
    ap.add_argument("--embedder", choices=["ollama", "fake"], default="ollama")
    ap.add_argument("--model", default=config.EMBED_MODEL)
    return ap.parse_args(argv)


if __name__ == "__main__":
    run(parse())

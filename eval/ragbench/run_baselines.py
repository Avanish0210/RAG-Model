"""Week-2 baselines: dense (exact) vs BM25 vs Postgres FTS vs hybrid fusion, with statistics.

Example (on the real machine):
    python -m ragbench.run_baselines --dataset scifact --variants plain,nomic_prefix --with-pg
"""
from __future__ import annotations

import argparse
import csv
import datetime
import json
import time
from pathlib import Path

import numpy as np

from . import config, datasets, manifest, metrics, retrieval
from .embed import FakeEmbedder, OllamaEmbedder, SbertEmbedder, embed_corpus_cached, _slug

DEPTH = 200          # candidates kept per retriever; recall@100 needs >= 100
FUSE_DEPTH = 100
# PostgreSQL ranking variants tried against the app's default (ts_rank_cd, norm 0) to explain its weakness
PG_ABLATION = [("cd", 1), ("cd", 2), ("cd", 32), ("rank", 0), ("rank", 1), ("rank", 32)]
ALPHA_GRID = [round(a / 10, 1) for a in range(11)]


def make_embedder(kind: str, variant: str, model: str, url: str):
    if model.startswith("sentence-transformers/") and kind != "fake":
        return SbertEmbedder(model, variant)
    return FakeEmbedder(variant) if kind == "fake" else OllamaEmbedder(model, url, variant)


def tune_alpha(dense_lists, sparse_lists, qids, qrels) -> tuple[float, dict]:
    curve = {}
    for a in ALPHA_GRID:
        run = retrieval.to_run(qids, [retrieval.convex_fuse(d, s, a, FUSE_DEPTH) for d, s in zip(dense_lists, sparse_lists)])
        curve[a] = float(np.mean(list(metrics.per_query(run, qrels, "ndcg@10").values())))
    best = max(curve.values())
    alpha = min((a for a, v in curve.items() if v >= best - 1e-12), key=lambda a: abs(a - 0.5))
    return alpha, curve


def alpha_curve_per_query(dense_lists, sparse_lists, qids, qrels) -> dict:
    """alpha -> {qid: nDCG@10} for the convex fusion (computed once, reused by the CV selection)."""
    out = {}
    for a in ALPHA_GRID:
        run = retrieval.to_run(qids, [retrieval.convex_fuse(d, s, a, FUSE_DEPTH) for d, s in zip(dense_lists, sparse_lists)])
        out[a] = metrics.per_query(run, qrels, "ndcg@10")
    return out


def cv_alphas(per_alpha: dict, qids: list[str], folds: int = 5, seed: int = 0) -> tuple[dict, list[float]]:
    """K-fold cross-validated alpha for datasets with no train split.

    Each query is fused with the alpha chosen on the *other* folds, so the reported number is out-of-fold
    (no tuning on the evaluated queries). Returns ({qid: alpha}, [alpha chosen per fold]).
    """
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(qids))
    fold_of = {qids[i]: n % folds for n, i in enumerate(order)}
    chosen, assign = [], {}
    for f in range(folds):
        train = [q for q in qids if fold_of[q] != f]
        means = {a: float(np.mean([per_alpha[a][q] for q in train])) for a in ALPHA_GRID}
        best = max(means.values())
        alpha = min((a for a, v in means.items() if v >= best - 1e-12), key=lambda a: abs(a - 0.5))
        chosen.append(alpha)
        for q in qids:
            if fold_of[q] == f:
                assign[q] = alpha
    return assign, chosen


def summarize(runs: dict, qrels: dict) -> tuple[dict, dict]:
    per_q = {name: {m: metrics.per_query(run, qrels, m) for m in metrics.METRICS} for name, run in runs.items()}
    summary = {}
    for name, pq in per_q.items():
        summary[name] = {}
        for m, vals in pq.items():
            mean, lo, hi = metrics.bootstrap_ci(vals.values(), n_boot=5000)
            summary[name][m] = {"mean": mean, "ci_low": lo, "ci_high": hi}
    return per_q, summary


def comparisons(per_q: dict, variants: list[str]) -> list[dict]:
    pairs = []
    have = set(per_q)
    for v in variants:
        pairs += [(f"dense_{v}", "bm25"), (f"rrf_bm25_{v}", f"dense_{v}"), (f"rrf_bm25_{v}", "bm25"),
                  (f"convex_bm25_{v}", f"dense_{v}"), (f"convex_bm25_{v}", "bm25"), (f"convex_bm25_{v}", f"rrf_bm25_{v}"),
                  (f"rrf_pgor_{v}", f"dense_{v}"), (f"rrf_pgor_{v}", "pg_or"),
                  (f"rrf_pgrank_{v}", f"dense_{v}"), (f"rrf_pgrank_{v}", f"rrf_pgor_{v}"),
                  (f"rrf_pgrank_{v}", f"rrf_bm25_{v}"), (f"convex_cv_bm25_{v}", f"dense_{v}"),
                  (f"convex_cv_bm25_{v}", f"rrf_bm25_{v}"), (f"convex_cv_bm25_{v}", f"convex_bm25_{v}")]
    if len(variants) > 1:
        a, b = variants[1], variants[0]
        pairs += [(f"dense_{a}", f"dense_{b}"), (f"rrf_bm25_{a}", f"rrf_bm25_{b}")]
    pairs += [("pg_or", "bm25"), ("pg_or", "pg_and"), ("pg_rank", "pg_or"), ("pg_rank", "bm25")]
    for n in per_q:
        if n.startswith("pg_or_"):
            pairs += [(n, "pg_or"), (n, "bm25")]
        elif n.startswith("rerank_"):
            pairs += [(n, f"rrf_bm25_{variants[0]}"), (n, f"dense_{variants[0]}"), (n, f"convex_cv_bm25_{variants[0]}"),
                      (n, "bm25")]
        elif n == "bm25_nostem":
            pairs += [(n, "bm25")]
    rows = []
    for a, b in pairs:
        if a in have and b in have:
            qids = sorted(per_q[a]["ndcg@10"])
            x = [per_q[a]["ndcg@10"][q] for q in qids]
            y = [per_q[b]["ndcg@10"][q] for q in qids]
            rows.append({"a": a, "b": b, "mean_diff_ndcg@10": float(np.mean(x) - np.mean(y)),
                         "cohens_d": metrics.cohens_d_paired(x, y),
                         "p_bootstrap": metrics.paired_bootstrap_p(x, y), "p_wilcoxon": metrics.wilcoxon_p(x, y)})
    for key in ("p_bootstrap", "p_wilcoxon"):
        adj = metrics.holm([r[key] for r in rows]) if rows else []
        for r, p in zip(rows, adj):
            r[key + "_holm"] = p
    return rows


def write_outputs(out: Path, runs, per_q, summary, comps, meta, qrels):
    out.mkdir(parents=True, exist_ok=True)
    top = {n: {q: dict(sorted(d.items(), key=lambda x: -x[1])[:100]) for q, d in r.items()} for n, r in runs.items()}
    (out / "runs_top100.json").write_text(json.dumps(top), encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    with open(out / "per_query.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["run", "qid", *metrics.METRICS])
        for n in per_q:
            for q in qrels:
                w.writerow([n, q, *[f"{per_q[n][m][q]:.6f}" for m in metrics.METRICS]])
    with open(out / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["run", *[f"{m}_{s}" for m in metrics.METRICS for s in ("mean", "ci_low", "ci_high")]])
        for n, s in summary.items():
            w.writerow([n, *[f"{s[m][k]:.4f}" for m in metrics.METRICS for k in ("mean", "ci_low", "ci_high")]])
    if comps:
        with open(out / "comparisons.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(comps[0]))
            w.writeheader()
            w.writerows(comps)
    lines = [f"# {meta['dataset']} ({meta['split']}), {meta['n_queries']} queries, {meta['n_docs']} docs",
             "", "| run | nDCG@10 [95% CI] | Recall@10 | Recall@100 | MRR@10 |", "|---|---|---|---|---|"]
    for n, s in summary.items():
        n10 = s["ndcg@10"]
        lines.append(f"| {n} | {n10['mean']:.4f} [{n10['ci_low']:.4f}, {n10['ci_high']:.4f}] | "
                     f"{s['recall@10']['mean']:.4f} | {s['recall@100']['mean']:.4f} | {s['mrr@10']['mean']:.4f} |")
    if comps:
        lines += ["", "Paired tests on nDCG@10 (Holm-adjusted):", "",
                  "| A | B | diff | d | p boot (Holm) | p Wilcoxon (Holm) |", "|---|---|---|---|---|---|"]
        for r in comps:
            lines.append(f"| {r['a']} | {r['b']} | {r['mean_diff_ndcg@10']:+.4f} | {r['cohens_d']:+.2f} | "
                         f"{r['p_bootstrap_holm']:.4f} | {r['p_wilcoxon_holm']:.4f} |")
    if meta.get("smoke_only"):
        lines += ["", "**SMOKE RUN on a subsampled corpus: NOT a benchmark result.**"]
    if meta.get("alpha"):
        how = f"tuned on {meta['tune_split']}" if meta.get("tune_split") else "untuned default"
        lines += ["", f"Convex-fusion alpha ({how}): {meta['alpha']}"]
    if meta.get("cv_alphas"):
        lines += ["", f"Cross-validated alpha (out-of-fold, {meta.get('cv_folds')} folds) chosen per fold: {meta['cv_alphas']}"]
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return "\n".join(lines)


def run(args) -> Path:
    root = config.subdir("datasets")
    ds = datasets.load(args.dataset, root, args.split)
    smoke = False
    if args.subsample_docs:
        ds = datasets.subsample(ds, args.subsample_docs, args.seed, args.limit_queries)
        smoke = True
        print("WARNING: subsampled corpus. Smoke test only, not a benchmark result.")
    elif args.limit_queries:
        keep = sorted(ds.queries)[: args.limit_queries]
        ds = datasets.Dataset(ds.name, ds.split, ds.corpus, {q: ds.queries[q] for q in keep}, {q: ds.qrels[q] for q in keep})
        smoke = True
    tune = None
    if args.tune_split and not args.no_tune:
        try:
            tune = datasets.load(args.dataset, root, args.tune_split)
            if smoke:
                tq = sorted(tune.queries)[: max(10, args.limit_queries or 50)]
                tune = datasets.Dataset(tune.name, tune.split, tune.corpus, {q: tune.queries[q] for q in tq},
                                        {q: tune.qrels[q] for q in tq})
        except FileNotFoundError:
            print(f"No '{args.tune_split}' qrels for {args.dataset}: convex fusion will use alpha=0.5 (untuned).")

    doc_ids = sorted(ds.corpus)
    texts = [ds.doc_text(d) for d in doc_ids]
    qids = sorted(ds.queries)
    qtexts = [ds.queries[q] for q in qids]
    tqids = sorted(tune.queries) if tune else []
    tqtexts = [tune.queries[q] for q in tqids]
    print(f"{ds.name}: {len(doc_ids)} docs, {len(qids)} test queries, {len(tqids)} tuning queries")

    variants = [v.strip() for v in args.variants.split(",") if v.strip()]
    timings: dict[str, float] = {}
    runs: dict[str, dict] = {}

    t = time.time()
    bm25 = retrieval.BM25(doc_ids, texts)
    timings["bm25_index_s"] = time.time() - t
    t = time.time()
    bm25_lists = bm25.search(qtexts, DEPTH)
    timings["bm25_query_ms_per_q"] = 1000 * (time.time() - t) / max(len(qids), 1)
    bm25_tune = bm25.search(tqtexts, DEPTH) if tune else []
    runs["bm25"] = retrieval.to_run(qids, bm25_lists)
    if args.bm25_nostem:   # text-analysis ablation: Postgres vs BM25 also differ in analysis
        runs["bm25_nostem"] = retrieval.to_run(qids, retrieval.BM25(doc_ids, texts, stem=False).search(qtexts, DEPTH))

    pg_lists = pg_tune = pg_rank_lists = None
    if args.with_pg:
        from .pgfts import PgFts
        pg = PgFts(args.pg_dsn, config.PG_SCHEMA, f"fts_{_slug(ds.name).lower()}")
        t = time.time()
        pg.build(doc_ids, texts)
        timings["pg_fts_index_s"] = time.time() - t
        t = time.time()
        pg_lists = [pg.search(q, DEPTH, "or") for q in qtexts]
        timings["pg_fts_or_query_ms_per_q"] = 1000 * (time.time() - t) / max(len(qids), 1)
        runs["pg_or"] = retrieval.to_run(qids, pg_lists)
        if args.pg_ablation:
            for rank, norm in PG_ABLATION:
                runs[f"pg_or_{rank}_n{norm}"] = retrieval.to_run(
                    qids, [pg.search(q, DEPTH, "or", rank, norm) for q in qtexts])
        pg_rank_lists = [pg.search(q, DEPTH, "or", "rank", 1) for q in qtexts]   # improved PG leg: ts_rank, norm 1
        runs["pg_rank"] = retrieval.to_run(qids, pg_rank_lists)
        runs["pg_and"] = retrieval.to_run(qids, [pg.search(q, DEPTH, "and") for q in qtexts])
        pg_tune = [pg.search(q, DEPTH, "or") for q in tqtexts] if tune else []
        pg.close()

    alphas, curves, cv_chosen = {}, {}, {}
    rrf_lists: dict[str, list] = {}
    cv_lists: dict[str, list] = {}
    for v in variants:
        emb = make_embedder(args.embedder, v, args.model, config.OLLAMA_URL)
        cache = config.subdir("cache", "emb", _slug(ds.name), _slug(emb.model), v)
        t = time.time()
        dmat = embed_corpus_cached(emb, doc_ids, texts, cache)
        timings[f"embed_corpus_s_{v}"] = time.time() - t
        qv = emb.embed(qtexts, "query")
        dense = retrieval.DenseExact(doc_ids, dmat)
        t = time.time()
        dense_lists = dense.search(qv, DEPTH)
        timings[f"dense_exact_query_ms_per_q_{v}"] = 1000 * (time.time() - t) / max(len(qids), 1)
        runs[f"dense_{v}"] = retrieval.to_run(qids, dense_lists)
        rrf_lists[v] = [retrieval.rrf_fuse([d, s], depth=FUSE_DEPTH) for d, s in zip(dense_lists, bm25_lists)]
        runs[f"rrf_bm25_{v}"] = retrieval.to_run(qids, rrf_lists[v])
        if pg_lists is not None:
            runs[f"rrf_pgor_{v}"] = retrieval.to_run(
                qids, [retrieval.rrf_fuse([d, s], depth=FUSE_DEPTH) for d, s in zip(dense_lists, pg_lists)])
            runs[f"rrf_pgrank_{v}"] = retrieval.to_run(
                qids, [retrieval.rrf_fuse([d, s], depth=FUSE_DEPTH) for d, s in zip(dense_lists, pg_rank_lists)])
        if tune:
            tdense = dense.search(emb.embed(tqtexts, "query"), DEPTH)
            alpha, curve = tune_alpha(tdense, bm25_tune, tqids, tune.qrels)
            alphas[v], curves[v] = alpha, curve
        else:
            alphas[v] = 0.5
        runs[f"convex_bm25_{v}"] = retrieval.to_run(
            qids, [retrieval.convex_fuse(d, s, alphas[v], FUSE_DEPTH) for d, s in zip(dense_lists, bm25_lists)])
        if args.cv_folds and len(qids) >= 2 * args.cv_folds:
            per_alpha = alpha_curve_per_query(dense_lists, bm25_lists, qids, ds.qrels)
            assign, cv_chosen[v] = cv_alphas(per_alpha, qids, args.cv_folds, args.seed)
            cv_lists[v] = [retrieval.convex_fuse(d, s, assign[q], FUSE_DEPTH) for q, d, s in zip(qids, dense_lists, bm25_lists)]
            runs[f"convex_cv_bm25_{v}"] = retrieval.to_run(qids, cv_lists[v])

    if args.rerank:
        from .rerank import make_reranker, rerank_lists
        v0 = variants[0]
        by_id = dict(zip(doc_ids, texts))
        firsts = {"rrf": rrf_lists[v0], "bm25": bm25_lists, "convex_cv": cv_lists.get(v0)}
        for model_name in [m.strip() for m in args.rerank.split(",") if m.strip()]:
            reranker = make_reranker(model_name, batch_size=args.rerank_batch_size, device=args.rerank_device)
            for first in [f.strip() for f in args.rerank_first.split(",") if f.strip()]:
                if firsts.get(first) is None:
                    print(f"rerank: first stage {first} not available; skipped")
                    continue
                t_rr = time.time()
                rr_lists = rerank_lists(reranker, qtexts, firsts[first], by_id, args.rerank_depth, FUSE_DEPTH)
                # the original run name is kept for the RRF first stage so earlier results stay comparable
                name = f"rerank_{_slug(model_name)}_{v0}" if first == "rrf" else f"rerank_{_slug(model_name)}_{first}_{v0}"
                timings[f"rerank_ms_per_q_{name}"] = 1000 * (time.time() - t_rr) / max(len(qids), 1)
                runs[name] = retrieval.to_run(qids, rr_lists)
            del reranker

    per_q, summary = summarize(runs, ds.qrels)
    comps = comparisons(per_q, variants)
    meta = manifest.collect(vars(args), config.OLLAMA_URL if args.embedder == "ollama" else None, args.model)
    meta.update({"dataset": ds.name, "split": ds.split, "n_docs": len(doc_ids), "n_queries": len(qids),
                 "tune_split": args.tune_split if tune else None, "alpha": alphas, "alpha_curves": curves, "cv_alphas": cv_chosen, "cv_folds": args.cv_folds,
                 "timings": timings, "smoke_only": smoke, "embedder": args.embedder})
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out = config.subdir("results", _slug(ds.name), stamp)
    print(write_outputs(out, runs, per_q, summary, comps, meta, ds.qrels))
    print(f"\nSaved to {out}")
    return out


def parse(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", default="scifact")
    ap.add_argument("--split", default="test")
    ap.add_argument("--tune-split", default="train", help="split used to tune the convex-fusion alpha")
    ap.add_argument("--no-tune", action="store_true")
    ap.add_argument("--cv-folds", type=int, default=5,
                    help="also report convex fusion with out-of-fold k-fold alpha (0 disables); the honest number when there is no train split")
    ap.add_argument("--variants", default="plain,nomic_prefix", help="embedding prefix variants")
    ap.add_argument("--embedder", choices=["ollama", "fake"], default="ollama")
    ap.add_argument("--model", default=config.EMBED_MODEL)
    ap.add_argument("--with-pg", action="store_true", help="also run the Postgres full-text retriever")
    ap.add_argument("--pg-dsn", default=config.PG_DSN)
    ap.add_argument("--subsample-docs", type=int, default=0, help="SMOKE ONLY: keep about N documents")
    ap.add_argument("--limit-queries", type=int, default=0, help="SMOKE ONLY")
    ap.add_argument("--pg-ablation", action="store_true", help="with --with-pg: try ts_rank / normalisation variants")
    ap.add_argument("--bm25-nostem", action="store_true", help="also run BM25 without stemming (analyzer ablation)")
    ap.add_argument("--rerank", default="", help="cross-encoder model name (e.g. cross-encoder/ms-marco-MiniLM-L-6-v2)")
    ap.add_argument("--rerank-depth", type=int, default=50, help="how many first-stage candidates to rerank")
    ap.add_argument("--rerank-first", default="rrf", help="first stages to rerank, comma-separated: rrf, bm25, convex_cv")
    ap.add_argument("--rerank-batch-size", type=int, default=16, help="cross-encoder inference batch size")
    ap.add_argument("--rerank-device", choices=["cpu", "cuda"], help="device for cross-encoder inference (default: auto)")
    ap.add_argument("--seed", type=int, default=0)
    return ap.parse_args(argv)


if __name__ == "__main__":
    run(parse())

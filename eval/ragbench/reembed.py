"""K9 / E20: what does hash-diff incremental re-embedding save, and what does near-duplicate reuse cost in quality?

    python -m ragbench.reembed --stage cost                # no embeddings; all consecutive snapshot pairs
    python -m ragbench.reembed --stage quality             # embeds the last two snapshots; needs Ollama
    python -m ragbench.reembed --stage both --max-articles 3 --out-name smoke   # quick check

Data: the cached Wikipedia snapshots behind lifecycle-v0 (179 articles, 8 snapshots each, about 7 months apart).

Chunkers:
- T800: a line-by-line replica of Spring AI 2.0.0-M2 TokenTextSplitter.doSplit with its defaults (800 cl100k tokens,
  cut back to the last . ? ! or newline after 350 chars). This is what the application's IngestionService uses.
- T256: the same algorithm at 256 tokens.
- P: the paragraph splitter used to build lifecycle-v0 (`wiki.split_passages`): paragraphs, long ones cut at sentences.

Reuse rules, applied to each chunk of the new snapshot against the chunks of the previous snapshot of the same article:
- exact: reuse the stored vector if the whitespace-normalised text has the same SHA-1 (lossless up to whitespace).
- near-duplicate at theta: otherwise reuse the vector of the most similar old chunk if its word-set Jaccard >= theta.

Cost is the share of chunks (and of cl100k tokens) that must be embedded, against re-embedding the whole document.
Quality is dense nDCG@10 (nomic-embed-text, raw text, as the application embeds) over the pooled latest chunks of all
articles, with lifecycle-v0 queries: vectors all fresh against vectors reused under each rule. Clustered by article.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import json
import re
import time
from pathlib import Path

import numpy as np

from . import config, manifest, metrics
from .c3_stats import cluster_boot, signflip
from .lifecycle import build as B
from .lifecycle import wiki

THETAS = (0.95, 0.9, 0.8, 0.7)
_ENC = None


def _enc():
    global _ENC
    if _ENC is None:
        import tiktoken
        _ENC = tiktoken.get_encoding("cl100k_base")
    return _ENC


def _encode(t: str) -> list[int]:
    return _enc().encode(t, disallowed_special=())


def token_split(text: str, chunk_size: int = 800, min_chars: int = 350, min_embed: int = 5,
                max_chunks: int = 10000) -> list[str]:
    """Spring AI 2.0.0-M2 TokenTextSplitter.doSplit, keepSeparator=true (the default constructor)."""
    if not text.strip():
        return []
    toks, out, n = _encode(text), [], 0
    while toks and n < max_chunks:
        chunk = toks[:chunk_size]
        ct = _enc().decode(chunk)
        if not ct.strip():
            toks = toks[len(chunk):]
            continue
        if len(toks) > chunk_size:
            lp = max(ct.rfind(c) for c in ".?!\n")
            if lp != -1 and lp > min_chars:
                ct = ct[:lp + 1]
        s = ct.strip()
        if len(s) > min_embed:
            out.append(s)
        toks = toks[len(_encode(ct)):]
        n += 1
    if toks:
        rest = _enc().decode(toks).replace("\n", " ").strip()
        if len(rest) > min_embed:
            out.append(rest)
    return out


CHUNKERS = {
    "T800": lambda t: token_split(t, 800),
    "T256": lambda t: token_split(t, 256),
    "P": wiki.split_passages,
}


def norm(s: str) -> str:
    return " ".join(s.split())


def h(s: str) -> str:
    return hashlib.sha1(norm(s).encode("utf-8")).hexdigest()


def load_articles(max_articles: int = 0) -> dict[str, list[wiki.Revision]]:
    cache = config.home() / "cache" / "wiki_snapshots"
    src = json.loads((config.home() / "datasets" / "lifecycle-v0" / "SOURCES.json").read_text(encoding="utf-8"))
    arts = {}
    for title in sorted(src):
        f = cache / (re.sub(r"[^A-Za-z0-9]+", "_", title) + ".json")
        revs = sorted((wiki.Revision(**r) for r in json.loads(f.read_text(encoding="utf-8"))), key=lambda r: r.epoch)
        arts[title] = revs
        if max_articles and len(arts) >= max_articles:
            break
    return arts


def match(new: list[str], old: list[str]) -> list[tuple[int | None, float, bool]]:
    """For each new chunk: (index of the best old chunk, its Jaccard, exact hash match)."""
    old_h = {}
    for j, o in enumerate(old):
        old_h.setdefault(h(o), j)
    old_t = [set(B.tokens(o)) for o in old]
    inv: dict[str, list[int]] = {}
    for j, ts in enumerate(old_t):
        for t in ts:
            inv.setdefault(t, []).append(j)
    res = []
    for c in new:
        hc = h(c)
        if hc in old_h:
            res.append((old_h[hc], 1.0, True))
            continue
        ct = set(B.tokens(c))
        inter: dict[int, int] = {}
        for t in ct:
            for j in inv.get(t, ()):
                inter[j] = inter.get(j, 0) + 1
        best, score = None, 0.0
        for j, k in inter.items():
            s = k / (len(ct) + len(old_t[j]) - k)
            if s > score:
                best, score = j, s
        res.append((best, score, False))
    return res


def stage_cost(arts, out: Path) -> list[dict]:
    rows = []
    for title, revs in arts.items():
        for name, fn in CHUNKERS.items():
            chunks = [fn(r.text) for r in revs]
            for i in range(1, len(revs)):
                new, old = chunks[i], chunks[i - 1]
                m = match(new, old)
                ntok = [len(_encode(c)) for c in new]
                row = {"article": title, "pair": i, "chunker": name, "chunks": len(new), "tokens": sum(ntok),
                       "doc_unchanged": int(norm(revs[i].text) == norm(revs[i - 1].text)),
                       "exact_chunks": sum(e for _, _, e in m), "exact_tokens": sum(t for t, (_, _, e) in zip(ntok, m) if e)}
                for th in THETAS:
                    row[f"j{th}_chunks"] = sum(1 for _, s, e in m if e or s >= th)
                    row[f"j{th}_tokens"] = sum(t for t, (_, s, e) in zip(ntok, m) if e or s >= th)
                rows.append(row)
    with open(out / "cost.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return rows


def summarize_cost(rows: list[dict]) -> str:
    """Share of chunks / tokens that still need embedding, pooled over all pairs; CI clustered by article."""
    lines = ["| chunker | rule | chunks to embed [95% CI] | tokens to embed [95% CI] | pairs |", "|---|---|---|---|---|"]
    for name in CHUNKERS:
        rs = [r for r in rows if r["chunker"] == name]
        cl = np.array([r["article"] for r in rs])
        tot_c = np.array([r["chunks"] for r in rs], float)
        tot_t = np.array([r["tokens"] for r in rs], float)
        for rule, kc, kt in [("whole document", None, None), ("exact hash", "exact_chunks", "exact_tokens"),
                             *[(f"Jaccard >= {th}", f"j{th}_chunks", f"j{th}_tokens") for th in THETAS]]:
            cells = []
            for tot, key in ((tot_c, kc), (tot_t, kt)):
                if key is None:     # re-embed the whole document unless its text is unchanged
                    reused = np.array([r["doc_unchanged"] * (r["chunks"] if tot is tot_c else r["tokens"]) for r in rs], float)
                else:
                    reused = np.array([r[key] for r in rs], float)
                need = tot - reused
                ratio = lambda idx, need=need, tot=tot: need[idx].sum() / max(tot[idx].sum(), 1)
                est, lo, hi = cluster_boot(np.arange(len(rs)), cl, stat=ratio, n=2000)
                cells.append(f"{est:.3f} [{lo:.3f}, {hi:.3f}]")
            lines.append(f"| {name} | {rule} | {cells[0]} | {cells[1]} | {len(rs)} |")
    return "\n".join(lines)


def relevant_chunks(gold_text: str, chunks: list[str]) -> list[int]:
    g = norm(gold_text)
    hit = [i for i, c in enumerate(chunks) if g in norm(c)]
    if hit:
        return hit[:1]
    gt = set(B.tokens(gold_text))
    best, score = None, 0.0
    for i, c in enumerate(chunks):
        s = len(gt & set(B.tokens(c))) / max(len(gt), 1)
        if s > score:
            best, score = i, s
    return [best] if best is not None and score >= 0.5 else []


def stage_quality(arts, out: Path, chunkers=("P", "T800"), model: str = config.EMBED_MODEL) -> dict:
    from .embed import OllamaEmbedder
    emb = OllamaEmbedder(model, config.OLLAMA_URL.replace("localhost", "127.0.0.1"), "plain", batch_size=32)
    ds = config.home() / "datasets" / "lifecycle-v0"
    corpus = {json.loads(l)["_id"]: json.loads(l)["text"] for l in open(ds / "corpus.jsonl", encoding="utf-8")}
    queries = {}
    for l in open(ds / "queries.jsonl", encoding="utf-8"):
        q = json.loads(l)
        if arts.get(q["article"]):
            queries[q["_id"]] = q
    gold = {}
    for split in ("train", "dev", "test"):
        for line in (ds / "qrels" / f"{split}.tsv").read_text(encoding="utf-8").splitlines()[1:]:
            qid, did, _ = line.split("\t")
            if qid in queries:
                gold[qid] = did
    qids = sorted(gold)
    qv = emb.embed([queries[q]["text"] for q in qids], "query")
    per_query = []
    cache_dir = config.subdir("cache", "reembed", re.sub(r"[^A-Za-z0-9]+", "_", model))
    for name in chunkers:
        fn = CHUNKERS[name]
        ids, art_of, new_txt, assign = [], [], [], {}
        for title, revs in arts.items():
            if not revs:
                continue
            new, old = fn(revs[-1].text), (fn(revs[-2].text) if len(revs) > 1 else [])
            m = match(new, old)
            for i, c in enumerate(new):
                ids.append(f"{title}#{i}")
                art_of.append(title)
                new_txt.append(c)
                assign[len(ids) - 1] = (old[m[i][0]] if m[i][0] is not None else None, m[i][1], m[i][2])
        # embed every distinct text once (new chunks and the old chunks they could reuse), with a disk cache
        cf = cache_dir / f"{name}.npz"
        store = dict(np.load(cf)) if cf.exists() else {}
        need = {h(t): t for t in new_txt}
        need.update({h(o): o for o, _, _ in assign.values() if o is not None})
        todo = [k for k in need if k not in store]
        t0 = time.time()
        for s in range(0, len(todo), 512):
            part = todo[s:s + 512]
            vecs = emb.embed([need[k] for k in part], "doc")
            store.update(dict(zip(part, vecs)))
            np.savez(cf, **store)
        embed_s = time.time() - t0
        fresh = np.vstack([store[h(t)] for t in new_txt])
        rel = {}
        for qid in qids:
            title = queries[qid]["article"]
            idx = [i for i, a in enumerate(art_of) if a == title]
            r = relevant_chunks(corpus[gold[qid]], [new_txt[i] for i in idx])
            if r:
                rel[qid] = {ids[idx[r[0]]]: 1}
        variants = {"fresh": fresh, "exact": None, **{f"j{th}": None for th in THETAS}}
        for v in list(variants):
            if v == "fresh":
                continue
            th = 1.01 if v == "exact" else float(v[1:])
            M = fresh.copy()
            for i, (o, s, e) in assign.items():
                if o is not None and (e or s >= th):
                    M[i] = store[h(o)]
            variants[v] = M
        for v, M in variants.items():
            S = qv @ M.T
            top = np.argsort(-S, axis=1)[:, :10]
            for qi, qid in enumerate(qids):
                if qid not in rel:
                    continue
                scores = {ids[j]: float(S[qi, j]) for j in top[qi]}
                per_query.append({"chunker": name, "variant": v, "qid": qid, "type": queries[qid]["type"],
                                  "article": queries[qid]["article"], "ndcg@10": metrics.ndcg_at_k(scores, rel[qid], 10)})
        reused = {v: sum(1 for o, s, e in assign.values() if o is not None and (e or s >= (1.01 if v == "exact" else float(v[1:]))))
                  for v in variants if v != "fresh"}
        print(f"{name}: {len(ids)} latest chunks, {len(rel)}/{len(qids)} queries with a relevant chunk, "
              f"embedded {len(todo)} new texts in {embed_s:.0f}s, reused {reused}", flush=True)
    with open(out / "quality_per_query.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(per_query[0]))
        w.writeheader()
        w.writerows(per_query)
    return {"rows": per_query}


def summarize_quality(rows: list[dict]) -> str:
    lines = ["| chunker | variant | queries | nDCG@10 | diff vs fresh [95% CI] | p (Holm) | d_z | changed diff | stable diff |",
             "|---|---|---|---|---|---|---|---|---|"]
    tests = []
    by = {}
    for r in rows:
        by.setdefault((r["chunker"], r["variant"]), {})[r["qid"]] = r
    for (name, v), qs in sorted(by.items()):
        if v == "fresh":
            continue
        base = by[(name, "fresh")]
        qids = sorted(qs)
        d = np.array([qs[q]["ndcg@10"] - base[q]["ndcg@10"] for q in qids])
        cl = np.array([qs[q]["article"] for q in qids])
        est, lo, hi = cluster_boot(d, cl, n=5000)
        p = signflip(d, cl, n=20_000) if v != "exact" else float("nan")
        dz = float(d.mean() / d.std(ddof=1)) if d.std(ddof=1) > 0 else 0.0
        sub = lambda t: d[np.array([qs[q]["type"] == t for q in qids])].mean()
        tests.append([name, v, len(qids), float(np.mean([qs[q]["ndcg@10"] for q in qids])), est, lo, hi, p, dz,
                      sub("changed"), sub("stable")])
    fam = [i for i, t in enumerate(tests) if t[1] != "exact"]
    adj = metrics.holm([tests[i][7] for i in fam])
    for i, a in zip(fam, adj):
        tests[i][7] = a
    for name in sorted({t[0] for t in tests}):
        b = by[(name, "fresh")]
        lines.append(f"| {name} | fresh | {len(b)} | {np.mean([r['ndcg@10'] for r in b.values()]):.4f} | — | — | — | — | — |")
        for t in tests:
            if t[0] == name:
                ptxt = "—" if t[1] == "exact" else f"{t[7]:.4f}"
                lines.append(f"| {name} | {t[1]} | {t[2]} | {t[3]:.4f} | {t[4]:+.4f} [{t[5]:+.4f}, {t[6]:+.4f}] | {ptxt} | "
                             f"{t[8]:+.2f} | {t[9]:+.4f} | {t[10]:+.4f} |")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", choices=["cost", "quality", "both"], default="both")
    ap.add_argument("--max-articles", type=int, default=0)
    ap.add_argument("--out-name", default="")
    ap.add_argument("--model", default=config.EMBED_MODEL)
    a = ap.parse_args(argv)
    out = config.subdir("results", "reembed", a.out_name or datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    (out / "manifest.json").write_text(json.dumps(manifest.collect(vars(a), config.OLLAMA_URL.replace("localhost", "127.0.0.1"),
                                                                   a.model), indent=2), encoding="utf-8")
    arts = load_articles(a.max_articles)
    report = [f"# Re-embedding cost and quality (E20)\n\n{len(arts)} articles, run `{out.name}`.\n"]
    if a.stage in ("cost", "both"):
        rows = stage_cost(arts, out)
        report += ["## Cost: share of the new snapshot that must be embedded\n", summarize_cost(rows), ""]
    if a.stage in ("quality", "both"):
        q = stage_quality(arts, out, model=a.model)
        report += ["## Quality: dense nDCG@10 on lifecycle-v0 queries, reused vs fresh vectors\n",
                   summarize_quality(q["rows"]), ""]
    (out / "report.md").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))
    print(f"Saved to {out}")


if __name__ == "__main__":
    main()

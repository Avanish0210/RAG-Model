"""E60: generated questions on the constructed tenants, which include the largest tenants and never had this test.

    python -m ragbench.calib_bgen sample                        -> datasets/constructed_gen/sample.jsonl
    python -m ragbench.calib_bgen generate                      -> generated1.jsonl, generated2.jsonl
    python -m ragbench.calib_bgen run --model M --query-variant V   (four layouts) -> results/calib_bgen
    python -m ragbench.calib_bgen stats                         -> results/transfer/bgen.md

Layouts, queries, split, borrowed and stored queries: ragbench.calib unchanged. Only the 95 scored (layout, tenant) pairs are built. Both generators read the same
200 random documents per pair and are used exactly as on the hosts and sites. No timing: times per tenant and ef_search come from the earlier runs of the same layouts.
"""
import argparse
import json
import re
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

from . import c3, calib, calib_gen2 as g2, calib_ms, calib_policy as cp, config, datasets, tenants
from .embed import SbertEmbedder, _slug
from .embed_beir import ParallelEmbedder
from .paper_figures_v2 import MODELS, runs
from .transfer import N_PROBE, TARGETS, TOL

ROOT, OUT = config.subdir("datasets", "constructed_gen"), "calib_bgen"
LAYOUTS = [(1, 1.0), (2, 1.0), (1, 1.2), (2, 1.2)]
SOURCES = ("generated", "generated2", "borrowed", "stored", "own_cal")


def args_of(folder, r):
    return json.loads((config.subdir("results", folder) / r / "manifest.json").read_text())["args"]


def sample(a):
    """200 documents per scored pair; which pairs are scored is read from the first arctic runs (the same for every model)."""
    ids, _, _, _, qrels, _ = c3.load_pooled(calib.NAMES.split(","), "ollama", "snowflake-arctic-embed:33m", 10000, "arctic")
    text = {}
    root = config.subdir("datasets")
    for n in calib.NAMES.split(","):
        d = datasets.load(n, root, "test")
        text.update({f"{n}/{x}": d.doc_text(x) for x in d.corpus})
    n = 0
    with open(ROOT / "sample.jsonl", "w", encoding="utf-8") as f:
        for r in [x for x in sorted(p.name for p in config.subdir("results", "calib").glob("*")) if "arctic" in args_of("calib", x)["model"]]:
            g = args_of("calib", r)
            assert (g["seed"], g["zipf"]) in LAYOUTS and g["max_queries"] == 10000
            ev = json.loads((config.subdir("results", "calib") / r / "manifest.json").read_text())["own_eval_n"]
            doc_t, _ = tenants.assign_tenants(ids, qrels, 200, g["zipf"], seed=g["seed"])
            rows = defaultdict(list)
            for d in ids:
                rows[doc_t[d]].append(d)
            for t in sorted(int(t) for t, k in ev.items() if k >= cp.MIN_EVAL):
                rng = np.random.default_rng([12, g["seed"], round(10 * g["zipf"]), t])
                for i in rng.choice(len(rows[t]), 200, replace=False):
                    f.write(json.dumps({"key": f"{g['seed']}/{g['zipf']}/{t}", "id": rows[t][i], "text": text[rows[t][i]]}) + "\n")
                n += 1
    print(n, "scored pairs")


def generate(a):
    import torch
    from transformers import AutoTokenizer, T5ForConditionalGeneration
    todo = [json.loads(x) for x in open(ROOT / "sample.jsonl", encoding="utf-8")]
    todo.sort(key=lambda d: (len(d["text"]), d["id"], d["key"]))
    for k, name, rev, pre, kw in ((1, calib_ms.GEN, calib_ms.GEN_REV, "", {"max_length": 64, "do_sample": True, "top_k": 10}),
                                  (2, g2.GEN2, g2.GEN2_REV, "generate question and answer: ", {"max_new_tokens": 64, "do_sample": False})):
        tok = AutoTokenizer.from_pretrained(name, revision=rev)
        m = T5ForConditionalGeneration.from_pretrained(name, revision=rev).to("cuda").eval()
        torch.manual_seed(calib_ms.SEED)
        bad = 0
        with open(ROOT / f"generated{k}.jsonl", "w", encoding="utf-8") as f, torch.inference_mode():
            for i in range(0, len(todo), 64):
                b = todo[i:i + 64]
                e = tok([pre + d["text"] for d in b], truncation=True, max_length=384, padding=True, return_tensors="pt").to("cuda")
                for d, o in zip(b, tok.batch_decode(m.generate(**e, **kw), skip_special_tokens=True)):
                    q = o.strip() if k == 1 else (re.match(r"question:\s*(.+?)\s*(?:, answer:|\||$)", o.strip()) or ["", ""])[1]
                    if len(q) > 2:
                        f.write(json.dumps({"key": d["key"], "id": d["id"], "text": q}) + "\n")
                    else:
                        bad += 1
        print(f"generator {k}: {len(todo) - bad} questions, {bad} documents without a usable question", flush=True)
        del m


def extra(a, pick, srcs):
    pick = [t for t in pick if len(srcs[t]["own_eval"][2]) >= cp.MIN_EVAL]
    for k, s in ((1, "generated"), (2, "generated2")):
        r = [json.loads(x) for x in open(ROOT / f"generated{k}.jsonl", encoding="utf-8")]
        p = config.subdir("cache", "emb", "constructed_gen", _slug(a.model)) / f"generated{k}_{a.query_variant}.npy"
        if not p.exists():
            e = (SbertEmbedder(a.model, a.query_variant) if a.model.startswith("sentence-transformers/")
                 else ParallelEmbedder(a.model, config.OLLAMA_URL, a.query_variant, batch_size=64))
            np.save(p, e.embed([x["text"] for x in r], "query"))
        Q, key = np.load(p).astype(np.float32), np.array([x["key"] for x in r])
        assert len(Q) == len(r)
        for t in pick:
            i = np.flatnonzero(key == f"{a.seed}/{a.zipf}/{t}")
            assert len(i) >= 100, (t, len(i))
            srcs[t][s] = (Q[i], None, [f"{r[j]['id']}#{j}" for j in i])
    return pick


def run(a):
    calib.EXTRA, calib.OUT, calib.S = extra, OUT, "cbgen"
    for seed, z in LAYOUTS[:1] if a.max_tenants else LAYOUTS:
        if a.max_tenants:
            calib.OUT = "calib_smoke"
        sys.argv = ["calib", "--seed", str(seed), "--zipf", str(z), "--model", a.model, "--query-variant", a.query_variant, "--max-queries", "10000",
                    "--max-tenants", str(a.max_tenants)]
        calib.main()


def stats(a):
    rng, rows, rec = np.random.default_rng(63), [], []
    for m in MODELS:
        old = {(x["seed"], x["zipf"]): r for r in runs("calib", m) for x in [args_of("calib", r)]}
        new = [p.name for p in sorted(config.subdir("results", OUT).glob("*")) if args_of(OUT, p.name)["model"] == args_of("calib", next(iter(old.values())))["model"]]
        assert len(new) == 4 == len(old), (m, new, old)
        for r in new:
            g = args_of(OUT, r)
            cp.DIR = OUT
            M, size, efs = cp.matrices(r)
            x = pd.read_csv(config.subdir("results", "calib") / old[g["seed"], g["zipf"]] / "latency.csv").groupby(["tenant", "ef"]).ms.median().unstack()
            for t in size.index:
                E, L = np.append(M[t, "own_eval"].mean(0), 1), np.append(x.loc[t, efs], x.loc[t, 0])
                rec.append((m, E[0], *(M[t, s].mean(0)[0] for s in ("generated", "generated2", "borrowed", "stored"))))
                for tg in TARGETS:
                    for s in SOURCES:
                        if len(M.get((t, s), ())) < N_PROBE:
                            continue
                        k = np.array([cp.choose(cp.sub(M[t, s], N_PROBE, rng), tg, rng) for _ in range(200)])
                        rows.append((m, tg, s, f"{g['seed']}/{g['zipf']}/{t}", size[t], (E[k] >= tg - TOL).mean(), L[k].mean()))
                    i = list(efs).index(320)
                    rows.append((m, tg, "ef320", f"{g['seed']}/{g['zipf']}/{t}", size[t], float(E[i] >= tg - TOL), L[i]))
    D = pd.DataFrame(rows, columns="model target source pair size met ms".split())
    D.to_csv(config.subdir("results", "transfer") / "bgen.csv", index=False)
    text = ["# E60: generated questions on the constructed tenants", D.groupby(["model", "target", "source"])[["met", "ms"]].mean().unstack().round(3).to_string()]
    b = np.random.default_rng(64)
    d = D.groupby(["pair", "source"])[["met", "ms"]].mean().unstack()
    size = D.groupby("pair")["size"].first().reindex(d.index)
    i = b.integers(0, len(d), (10000, len(d)))
    ci = lambda v: np.percentile(v, [2.5, 97.5]).round(4).tolist()
    for s in ("generated", "generated2", "borrowed", "stored", "ef320"):
        v, c = d["met", s].to_numpy(), D[D.source == s].groupby(["model", "target"]).met.mean()
        text.append(f"{s}: met {v.mean():.4f} {ci(v[i].mean(1))}, worst case {c.min():.4f}, cases >= 0.95: {(c >= .95).sum()} of 6, ms {d['ms', s].mean():.3f}; "
                    f"pairs above 30,000 documents ({(size > 30000).sum()}): {v[size > 30000].mean():.4f}, others {v[size <= 30000].mean():.4f}")
    for x, y in (("generated", "borrowed"), ("generated2", "borrowed"), ("generated2", "generated"), ("generated", "stored"), ("generated", "ef320")):
        u, l, k = (d["met", x] - d["met", y]).to_numpy(), d["ms", x].to_numpy(), d["ms", y].to_numpy()
        text.append(f"{x} minus {y}: {u.mean():+.4f} {ci(u[i].mean(1))}; time ratio {l.mean() / k.mean():.3f} {ci(l[i].mean(1) / k[i].mean(1))}")
    text.append(pd.DataFrame(rec, columns="model own generated generated2 borrowed stored".split()).groupby("model").mean().round(3).to_string() + "\n(mean recall at ef 40 by query source)")
    text = "\n\n".join(text)
    (config.subdir("results", "transfer") / "bgen.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["sample", "generate", "run", "stats"])
    ap.add_argument("--model")
    ap.add_argument("--query-variant", default="plain")
    ap.add_argument("--max-tenants", type=int, default=0, help="smoke runs only")
    a = ap.parse_args()
    {"sample": sample, "generate": generate, "run": run, "stats": stats}[a.step](a)

"""Robustness analysis for C3 (pre-registered in docs/research_log.md E12, E14, E15).

    python -m ragbench.c3_robust

Run groups are found from the manifests:
  nomic_final   nomic, Zipf, shared-index strategies present (E11)
  nomic_supp    nomic, Zipf, run with only exact/halfvec/partition/partial (E12 supp_nomic)
  arctic_zipf   snowflake-arctic-embed:33m, Zipf (E12 final_arctic)
  *_dataset     dataset-as-tenant runs (7 tenants; descriptive, query-level clusters)

It runs c3_stats for each group and writes results/c3_analysis/robustness/robustness.md with:
  H6 (second embedder reproduces H1, H2-recall shortfall, H4), H7 (partial vs partition),
  Q3 (halfvec exact, descriptive), H8 (dataset tenants vs Zipf tenants of similar size, descriptive),
  the unfiltered reference rows (E14), tenant sizes in documents and the 100 ms crossover of exact scans (E14).
Latency for the new arms is compared within the same runs only (E15).
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from . import c3_stats, config

NOMIC, ARCTIC = "nomic-embed-text:latest", "snowflake-arctic-embed:33m"
SMALL = ["<0.1%", "0.1-1%"]
UNDER10 = ["<0.1%", "0.1-1%", "1-10%"]


def groups(root: Path) -> dict[str, list[str]]:
    g = defaultdict(list)
    for man in sorted(root.glob("*/manifest.json")):
        a = json.loads(man.read_text(encoding="utf-8")).get("args", {})
        if a.get("queries") != "report" or a.get("reuse_table"):
            continue
        model = "nomic" if a.get("model") == NOMIC else "arctic" if a.get("model") == ARCTIC else None
        if model is None:
            continue
        if (a.get("tenant_mode") or "zipf") == "dataset":
            g[f"{model}_dataset"].append(man.parent.name)
        elif model == "nomic":
            g["nomic_supp" if "partial_default" in (a.get("strategies") or "") else "nomic_final"].append(man.parent.name)
        else:
            g["arctic_zipf"].append(man.parent.name)
    return dict(g)


def rows_of(root: Path, names: list[str]) -> dict[str, list[dict]]:
    return {n: list(csv.DictReader(open(root / n / "per_query.csv", encoding="utf-8"))) for n in names}


def tests_of(dest: Path) -> list[dict]:
    return list(csv.DictReader(open(dest / "tests.csv", encoding="utf-8")))


def find(tests, ref, strat, metric, bucket):
    for t in tests:
        if t["ref"] == ref and t["strategy"] == strat and t["metric"] == metric and t["bucket"] == bucket:
            return t
    return None


def fmt(t, p=True):
    if t is None:
        return "n/a"
    s = f"{float(t['mean_s']):.3f} (diff {float(t['diff']):+.3f} [{float(t['lo']):+.3f}, {float(t['hi']):+.3f}]"
    if p:
        ph = t.get("p_holm") or t["p"]
        s += f", p_Holm {float(ph):.4f}"
    return s + ")"


def per_bucket(rows_by_run, strat, bucket, kinds=("own", "probe")):
    sel = [r for rows in rows_by_run.values() for r in rows
           if r["strategy"] == strat and r["bucket"] == bucket and r["kind"] in kinds]
    if not sel:
        return None
    lat = np.array([float(r["latency_ms"]) for r in sel])
    rec = np.array([float(r["recall@10"]) for r in sel])
    under = np.mean([int(r["returned"]) < min(10, int(r["tenant_size"])) for r in sel])
    return {"n": len(sel), "recall": rec.mean(), "p50": np.percentile(lat, 50), "p95": np.percentile(lat, 95), "under": under}


def med_ratio(rows_by_run, strat, ref, bucket):
    """Median latency ratio strat/ref over the same queries in the same runs."""
    a, b = [], []
    for rows in rows_by_run.values():
        idx = {(r["kind"], r["qid"], r["tenant"]): float(r["latency_ms"]) for r in rows
               if r["strategy"] == ref and r["bucket"] == bucket and r["kind"] in ("own", "probe")}
        for r in rows:
            if r["strategy"] == strat and r["bucket"] == bucket and r["kind"] in ("own", "probe"):
                k = (r["kind"], r["qid"], r["tenant"])
                if k in idx:
                    a.append(float(r["latency_ms"]))
                    b.append(idx[k])
    return float(np.median(a) / np.median(b)) if a else float("nan")


def tenant_table(rows_by_run, strat):
    """Per (run, tenant): size, recall mean, p95 latency."""
    acc = defaultdict(lambda: {"lat": [], "rec": [], "size": 0})
    for run, rows in rows_by_run.items():
        for r in rows:
            if r["strategy"] == strat and r["kind"] in ("own", "probe"):
                d = acc[(run, r["tenant"])]
                d["lat"].append(float(r["latency_ms"]))
                d["rec"].append(float(r["recall@10"]))
                d["size"] = int(r["tenant_size"])
    return [{"run": k[0], "tenant": k[1], "size": v["size"], "recall": float(np.mean(v["rec"])),
             "p95": float(np.percentile(v["lat"], 95)), "n": len(v["lat"])} for k, v in acc.items()]


def crossover(tt, limit=100.0):
    """Largest tenant size with p95 < limit and smallest with p95 >= limit; log-linear interpolation of p95 on size."""
    tt = sorted(tt, key=lambda d: d["size"])
    below = [d["size"] for d in tt if d["p95"] < limit]
    above = [d["size"] for d in tt if d["p95"] >= limit]
    x = np.log([d["size"] for d in tt])
    y = np.log([max(d["p95"], 1e-3) for d in tt])
    k, c = np.polyfit(x, y, 1)
    est = float(np.exp((np.log(limit) - c) / k)) if k > 0 else float("nan")
    return (max(below) if below else None), (min(above) if above else None), est, float(k)


def main(argv=None):
    root = config.home() / "results" / "c3"
    base = config.subdir("results", "c3_analysis")
    g = groups(root)
    out = ["# C3 robustness analysis (E12, E14, E15)", "", "Run groups:", ""]
    out += [f"- **{k}**: " + ", ".join(f"`{n}`" for n in v) for k, v in sorted(g.items())]
    out.append("")

    specs = {
        "nomic_final": dict(refs="exact,hnsw_strict_ef40", cluster="tenant"),
        "nomic_supp": dict(refs="exact,partition_default", cluster="tenant"),
        "arctic_zipf": dict(refs="exact,hnsw_strict_ef40,partition_default", cluster="tenant"),
        "nomic_dataset": dict(refs="exact,hnsw_strict_ef40,partition_default", cluster="query"),
        "arctic_dataset": dict(refs="exact,hnsw_strict_ef40,partition_default", cluster="query"),
    }
    tests = {}
    for name, sp in specs.items():
        if name not in g:
            continue
        dest = base / name
        c3_stats.main(["--runs", ",".join(g[name]), "--refs", sp["refs"], "--cluster", sp["cluster"],
                       "--out", str(dest), "--boot", "2000"])
        tests[name] = tests_of(dest)
    R = {k: rows_of(root, v) for k, v in g.items()}

    # ---------------- H6 ----------------
    if "arctic_zipf" in tests:
        T, rows = tests["arctic_zipf"], R["arctic_zipf"]
        out += ["## H6: second embedder (arctic, 4 Zipf runs)", "",
                "| check | bucket | arctic | nomic (E11) | holds? |", "|---|---|---|---|---|"]
        nT = tests.get("nomic_final", [])
        ok_all = True
        for b in SMALL:
            pa, pn = per_bucket(rows, "hnsw_off_ef40", b), per_bucket(R.get("nomic_final", {}), "hnsw_off_ef40", b)
            h = pa["recall"] < 0.9 and pa["under"] > 0.10
            ok_all &= h
            out.append(f"| H1: off ef40 recall < 0.9 and under-fill > 10% | {b} | {pa['recall']:.3f}, under {pa['under']:.3f} | "
                       f"{pn['recall']:.3f}, under {pn['under']:.3f} | {'yes' if h else 'no'} |" if pn else
                       f"| H1 | {b} | {pa['recall']:.3f}, under {pa['under']:.3f} | n/a | {'yes' if h else 'no'} |")
        short = []
        for b in SMALL:
            t, tn = find(T, "exact", "hnsw_strict_ef40", "recall@10", b), find(nT, "exact", "hnsw_strict_ef40", "recall@10", b)
            short.append(float(t["mean_s"]) < 0.95)
            out.append(f"| H2 shortfall: strict ef40 recall < 0.95 | {b} | {fmt(t)} | {fmt(tn, False)} | "
                       f"{'yes' if float(t['mean_s']) < 0.95 else 'no'} |")
        ok_all &= any(short)  # falsified only if >= 0.95 in BOTH buckets
        for b in ("0.1-1%",):
            t, tn = find(T, "exact", "planner_default", "recall@10", b), find(nT, "exact", "planner_default", "recall@10", b)
            h = t is not None and float(t["diff"]) < 0 and float(t.get("p_holm") or 1) < 0.05
            ok_all &= h
            out.append(f"| H4: planner default loses recall vs exact | {b} | {fmt(t)} | {fmt(tn, False)} | {'yes' if h else 'no'} |")
            pl = defaultdict(int)
            for rr in rows.values():
                for r in rr:
                    if r["strategy"] == "planner_default" and r["bucket"] == b:
                        pl[r["plan"]] += 1
            out.append(f"| H4: plans chosen | {b} | {dict(pl)} | | |")
        lat = [(b, med_ratio(rows, "hnsw_strict_ef40", "exact", b)) for b in SMALL]
        out.append(f"| H2 latency: strict ef40 / exact (median ratio) | <1% | "
                   + ", ".join(f"{b}: {v:.1f}x" for b, v in lat) + " | 11.5x, 4.3x | |")
        for b in SMALL:
            t = find(T, "exact", "hnsw_strict_ef40", "ndcg@10", b)
            tr = find(T, "exact", "hnsw_strict_ef40", "recall@10", b)
            out.append(f"| H3: nDCG drop smaller than recall drop | {b} | nDCG {float(t['diff']):+.3f} vs recall "
                       f"{float(tr['diff']):+.3f} | | {'yes' if abs(float(t['diff'])) < abs(float(tr['diff'])) else 'no'} |")
        out += ["", f"**H6 verdict: {'supported' if ok_all else 'NOT supported (see rows)'}.**", ""]

    # ---------------- H7 ----------------
    for name in ("nomic_supp", "arctic_zipf"):
        if name not in tests:
            continue
        T, rows = tests[name], R[name]
        out += [f"## H7: partial indexes vs partitions ({name})", "",
                "| bucket | partial recall | partition recall | diff [95% CI] | within 0.01? | p95 partial / partition ms | ratio | within 2x? |",
                "|---|---|---|---|---|---|---|---|"]
        ok = True
        for b in UNDER10 + [">=10%"]:
            t = find(T, "partition_default", "partial_default", "recall@10", b)
            pp, pt = per_bucket(rows, "partial_default", b), per_bucket(rows, "partition_default", b)
            if t is None or pp is None:
                continue
            w = abs(float(t["diff"])) <= 0.01
            r95 = pp["p95"] / pt["p95"]
            w2 = r95 <= 2
            if b in UNDER10:
                ok &= w and w2
            out.append(f"| {b}{' (descr.)' if b == '>=10%' else ''} | {pp['recall']:.3f} | {pt['recall']:.3f} | "
                       f"{float(t['diff']):+.3f} [{float(t['lo']):+.3f}, {float(t['hi']):+.3f}] | {'yes' if w else 'no'} | "
                       f"{pp['p95']:.2f} / {pt['p95']:.2f} | {r95:.2f} | {'yes' if w2 else 'no'} |")
        out += ["", f"**H7 ({name}): {'supported' if ok else 'falsified'}** (buckets under 10%).", ""]

    # ---------------- Q3 ----------------
    out += ["## Q3 (exploratory): half-precision exact scan vs exact (same runs)", "",
            "| group | bucket | recall | p50 / p95 ms halfvec | p50 / p95 ms exact | median ratio |", "|---|---|---|---|---|---|"]
    for name in ("nomic_supp", "arctic_zipf", "nomic_dataset", "arctic_dataset"):
        if name not in R:
            continue
        for b in UNDER10 + [">=10%"]:
            h, e = per_bucket(R[name], "x_exact_halfvec", b), per_bucket(R[name], "exact", b)
            if h is None or e is None:
                continue
            out.append(f"| {name} | {b} | {h['recall']:.4f} | {h['p50']:.2f} / {h['p95']:.2f} | {e['p50']:.2f} / {e['p95']:.2f} | "
                       f"{med_ratio(R[name], 'x_exact_halfvec', 'exact', b):.2f} |")
    out.append("")

    # ---------------- exact-scan crossover ----------------
    out += ["## Tenant size at which an exact scan's p95 reaches 100 ms (per (run, tenant), Zipf runs)", "",
            "| group | strategy | largest tenant with p95 < 100 ms | smallest with p95 >= 100 ms | log-log fit estimate | slope |",
            "|---|---|---|---|---|---|"]
    for name in ("nomic_final", "nomic_supp", "arctic_zipf"):
        if name not in R:
            continue
        for s in ("exact", "x_exact_halfvec"):
            tt = tenant_table(R[name], s)
            if not tt:
                continue
            lo, hi, est, k = crossover(tt)
            out.append(f"| {name} | {s} | {lo:,} | {hi:,} | {est:,.0f} | {k:.2f} |" if hi else
                       f"| {name} | {s} | {lo:,} | none | {est:,.0f} | {k:.2f} |")
    out.append("")

    # ---------------- sizes ----------------
    out += ["## Tenant sizes in documents per bucket", "", "| group | bucket | tenants (run, tenant) | min | median | max |",
            "|---|---|---|---|---|---|"]
    for name in sorted(R):
        sz = defaultdict(set)
        for run, rows in R[name].items():
            for r in rows:
                sz[r["bucket"]].add((run, r["tenant"], int(r["tenant_size"])))
        for b in UNDER10 + [">=10%"]:
            if b in sz:
                v = sorted(x[2] for x in sz[b])
                out.append(f"| {name} | {b} | {len(v)} | {v[0]:,} | {int(np.median(v)):,} | {v[-1]:,} |")
    out.append("")

    # ---------------- H8 ----------------
    out += ["## H8 (descriptive): strict ef40 recall, dataset tenants vs Zipf tenants of similar size (0.5x-2x)", "",
            "| model | dataset tenant | size | recall (dataset tenant) [query-boot 95% CI] | Zipf tenants in range | Zipf recall (mean of tenants) | diff |",
            "|---|---|---|---|---|---|---|"]
    rng = np.random.default_rng(0)
    for model, dname, zname in (("nomic", "nomic_dataset", "nomic_final"), ("arctic", "arctic_dataset", "arctic_zipf")):
        if dname not in R or zname not in R:
            continue
        zt = tenant_table(R[zname], "hnsw_strict_ef40")
        per_t = defaultdict(list)
        for rows in R[dname].values():
            for r in rows:
                if r["strategy"] == "hnsw_strict_ef40" and r["kind"] in ("own", "probe"):
                    per_t[(r["qid"].split("/")[0] if r["kind"] == "own" else None, r["tenant"], int(r["tenant_size"]))].append(float(r["recall@10"]))
        by_tenant = defaultdict(list)
        names = {}
        for (ds, t, size), v in per_t.items():
            by_tenant[(t, size)] += v
            if ds:
                names[t] = ds
        diffs = []
        for (t, size), v in sorted(by_tenant.items(), key=lambda x: x[0][1]):
            v = np.array(v)
            boots = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(2000)]
            near = [d["recall"] for d in zt if 0.5 * size <= d["size"] <= 2 * size]
            zr = np.mean(near) if near else float("nan")
            diffs.append(v.mean() - zr)
            out.append(f"| {model} | {names.get(t, t)} | {size:,} | {v.mean():.3f} [{np.quantile(boots, .025):.3f}, "
                       f"{np.quantile(boots, .975):.3f}] | {len(near)} | {zr:.3f} | {v.mean() - zr:+.3f} |")
        ok = [d for d in diffs if not np.isnan(d)]
        out.append(f"| {model} | **H8: higher in {sum(d > 0 for d in ok)} of {len(ok)} tenants** | | | | | |")
    out.append("")

    # ---------------- reference ----------------
    out += ["## Unfiltered reference (E14): shared HNSW, no tenant filter, top-10 vs numpy exact over all docs", "",
            "| run | group | ef_search | recall@10 | p50 ms | n |", "|---|---|---|---|---|---|"]
    for name in sorted(g):
        for run in g[name]:
            f = root / run / "reference_unfiltered.csv"
            if not f.exists():
                continue
            rr = list(csv.DictReader(open(f, encoding="utf-8")))
            for ef in sorted({r["ef_search"] for r in rr}, key=int):
                v = [r for r in rr if r["ef_search"] == ef]
                out.append(f"| `{run}` | {name} | {ef} | {np.mean([float(r['recall@10']) for r in v]):.3f} | "
                           f"{np.median([float(r['latency_ms']) for r in v]):.2f} | {len(v)} |")
    out.append("")

    dest = config.subdir("results", "c3_analysis", "robustness")
    (dest / "robustness.md").write_text("\n".join(out), encoding="utf-8")
    print(f"Saved to {dest}")


if __name__ == "__main__":
    main()

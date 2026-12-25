"""E35/E36: tuned PostgreSQL memory vs the default-memory baseline runs.

Pairs the tuned run with the baseline runs per tenant (same seed, same tenants and
queries) and tests H22 and H23 from the research log.

Usage (from eval/):  python -m ragbench.c3_tuned [tuned_stamp]
"""
import csv, itertools, sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1] / "RAG-Research" / "results" / "c3"
TUNED = sys.argv[1] if len(sys.argv) > 1 else "20261225-143723"
BASE = {  # strategy -> baseline run
    "hnsw_strict_ef40": "20261222-093508", "planner_default": "20261222-093508",
    "partition_default": "20261222-093508", "x_hnsw_strict_ef40_mst100k_mem8": "20261222-093508",
    "exact": "20261223-073736", "x_exact_halfvec": "20261223-073736", "partial_default": "20261223-073736",
}
NOT_SHARED = ["exact", "x_exact_halfvec", "partition_default", "partial_default"]
BUCKETS = ["<0.1%", "0.1-1%", "1-10%", ">=10%"]
rng = np.random.default_rng(0)


def load(stamp, strategies):
    rows = defaultdict(list)
    with open(ROOT / stamp / "per_query.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["strategy"] in strategies:
                rows[r["strategy"]].append(r)
    return rows


def per_tenant(rows, col):
    d = defaultdict(list)
    for r in rows:
        if r[col] != "":
            d[(r["bucket"], r["tenant"])].append(float(r[col]))
    return {k: np.mean(v) for k, v in d.items()}


def p95(rows, bucket):
    return float(np.percentile([float(r["latency_ms"]) for r in rows if r["bucket"] == bucket], 95))


def plans(rows):
    c = defaultdict(int)
    for r in rows:
        c[(r["bucket"], r["plan"])] += 1
    return dict(c)


tuned = load(TUNED, set(BASE))
base = {}
for s, stamp in BASE.items():
    base[s] = load(stamp, {s})[s]

out = [f"# E36: tuned memory (run {TUNED}) vs default-memory baselines\n",
       "Recall and nDCG: mean of per-tenant means; difference paired by tenant, 95% bootstrap CI over tenants (2000 resamples). p95: pooled over the group's queries.\n",
       "| Strategy | Group | Recall base | Recall tuned | Diff [95% CI] | nDCG diff | p95 base (ms) | p95 tuned (ms) | Ratio |",
       "|---|---|---|---|---|---|---|---|---|"]
P = {}
REC = {}
for s in BASE:
    rb, rt = per_tenant(base[s], "recall@10"), per_tenant(tuned[s], "recall@10")
    nb, nt = per_tenant(base[s], "ndcg@10"), per_tenant(tuned[s], "ndcg@10")
    for b in BUCKETS:
        ks = sorted(k for k in rb if k[0] == b and k in rt)
        if not ks:
            continue
        d = np.array([rt[k] - rb[k] for k in ks])
        bs = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(2000)]
        lo, hi = np.percentile(bs, [2.5, 97.5])
        dn = np.mean([nt[k] - nb[k] for k in ks if k in nb and k in nt])
        pb, pt = p95(base[s], b), p95(tuned[s], b)
        P[(s, b)] = (pb, pt)
        REC[(s, b)] = (np.mean([rb[k] for k in ks]), np.mean([rt[k] for k in ks]), d.mean())
        out.append(f"| {s} | {b} | {REC[(s,b)][0]:.3f} | {REC[(s,b)][1]:.3f} | {d.mean():+.3f} [{lo:+.3f}, {hi:+.3f}] | {dn:+.4f} | {pb:.1f} | {pt:.1f} | {pt/pb:.2f} |")

# H22
sr = REC[("hnsw_strict_ef40", "<0.1%")][1]
sp, pp = P[("hnsw_strict_ef40", "<0.1%")][1], P[("partition_default", "<0.1%")][1]
h22 = sr >= 0.85 and sp >= 10 * pp
out += ["", "## H22", f"strict ef40 <0.1% recall tuned = {sr:.3f} (needs >= 0.85); p95 strict/partition tuned = {sp:.1f}/{pp:.1f} = {sp/pp:.1f}x (needs >= 10x).",
        f"**H22 {'supported' if h22 else 'falsified'}.**"]

# H23
bad = [f"{s} {b}: {REC[(s,b)][2]:+.3f}" for s in NOT_SHARED for b in BUCKETS if (s, b) in REC and abs(REC[(s, b)][2]) > 0.01]
swaps, npairs = [], 0
for b in BUCKETS:
    ss = [s for s in BASE if (s, b) in P]
    for a, c in itertools.combinations(ss, 2):
        (ab, at), (cb, ct) = P[(a, b)], P[(c, b)]
        if max(ab, cb) / min(ab, cb) >= 2:
            npairs += 1
            if (ab < cb) != (at < ct):
                swaps.append(f"{b}: {a} vs {c} (base {ab:.1f}/{cb:.1f}, tuned {at:.1f}/{ct:.1f})")
out += ["", "## H23", f"Recall changes > 0.01 for strategies not using the shared index: {bad or 'none'}.",
        f"p95 order swaps among {npairs} pairs differing >= 2x at baseline: {swaps or 'none'}.",
        f"**H23 {'supported' if not bad and not swaps else 'falsified'}.**"]

# planner plans
out += ["", "## Planner plan mix (descriptive)", "| Group | Plan | Base | Tuned |", "|---|---|---|---|"]
pb, pt = plans(base["planner_default"]), plans(tuned["planner_default"])
for k in sorted(set(pb) | set(pt)):
    out.append(f"| {k[0]} | {k[1]} | {pb.get(k,0)} | {pt.get(k,0)} |")

dst = ROOT.parent / "c3_analysis" / "tuned_memory.md"
dst.write_text("\n".join(out) + "\n", encoding="utf-8")
print("\n".join(out))

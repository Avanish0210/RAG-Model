"""E28 analysis: H16 (strategy order under load) and H17 (read p95 under writes).

p95 CIs: block bootstrap over 1-second blocks of transactions (latencies within a second are correlated).
Usage: python -m ragbench.c3_load_stats --run <stamp>
"""
import argparse, gzip, csv, itertools
from collections import defaultdict
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1] / "RAG-Research" / "results" / "c3_load"
BUCKETS = ["<0.1%", "0.1-1%", "1-10%", ">=10%"]
STRATS = ["exact", "x_exact_halfvec", "planner_default", "hnsw_strict_ef40", "partition_default", "partial_default"]


def load(d, s, w, c):
    out = defaultdict(lambda: ([], []))
    with gzip.open(d / f"{s}_w{w}_c{c}.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            lat, sec = out[r["bucket"]]
            lat.append(int(r["us"]) / 1000.0); sec.append(int(r["epoch"]))
    return {b: (np.array(l), np.array(t)) for b, (l, t) in out.items()}


def p95_boot(lat, sec, rng, n=2000):
    blocks = [lat[sec == u] for u in np.unique(sec)]
    k = len(blocks)
    est = np.percentile(lat, 95)
    bs = np.empty(n)
    for i in range(n):
        bs[i] = np.percentile(np.concatenate([blocks[j] for j in rng.integers(0, k, k)]), 95)
    return est, bs


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--run", required=True); a = ap.parse_args()
    d = ROOT / a.run; rng = np.random.default_rng(0)
    cache = {}
    def get(s, w, c):
        if (s, w, c) not in cache:
            data = load(d, s, w, c)
            cache[(s, w, c)] = {b: p95_boot(*data[b], rng) for b in BUCKETS if b in data}
        return cache[(s, w, c)]
    L = ["# E28 analysis (H16, H17)", "", f"Run `{a.run}`. p95 in ms; 95% CIs from a 1-second block bootstrap (2000 resamples).", ""]
    # H16
    L += ["## H16: pairs with >= 2x p95 difference at 1 client, checked at 16 clients (no writes)", "",
          "| group | faster | slower | ratio at 1 client | ratio at 16 [95% CI] | order kept |", "|---|---|---|---|---|---|"]
    swaps = 0; pairs = 0
    for b in BUCKETS:
        for s1, s2 in itertools.combinations(STRATS, 2):
            e1, _ = get(s1, 0, 1)[b]; e2, _ = get(s2, 0, 1)[b]
            if max(e1, e2) / min(e1, e2) < 2: continue
            fast, slow = (s1, s2) if e1 < e2 else (s2, s1)
            r1 = max(e1, e2) / min(e1, e2)
            ef, bf = get(fast, 0, 16)[b]; es, bsl = get(slow, 0, 16)[b]
            r16 = es / ef; ci = np.percentile(bsl / bf, [2.5, 97.5])
            kept = r16 > 1; pairs += 1; swaps += (not kept)
            L.append(f"| {b} | {fast} | {slow} | {r1:.1f} | {r16:.1f} [{ci[0]:.1f}, {ci[1]:.1f}] | {'yes' if kept else '**no**'} |")
    L += ["", f"Pairs: {pairs}; swaps: {swaps}. H16 {'supported' if swaps == 0 else 'falsified'}.", ""]
    # H17
    L += ["## H17: read p95 at 8 clients, 50 inserts/s vs none", "",
          "| strategy | group | p95 no writes | p95 with writes | change [95% CI] |", "|---|---|---|---|---|"]
    worst = -1
    for s in ["partition_default", "partial_default"]:
        for b in BUCKETS[:3]:
            e0, b0 = get(s, 0, 8)[b]; e1, b1 = get(s, 50, 8)[b]
            ch = e1 / e0 - 1; ci = np.percentile(b1 / b0 - 1, [2.5, 97.5]); worst = max(worst, ch)
            L.append(f"| {s} | {b} | {e0:.2f} | {e1:.2f} | {ch:+.1%} [{ci[0]:+.1%}, {ci[1]:+.1%}] |")
    v = "supported" if worst < 0.25 else ("falsified" if worst >= 0.5 else "neither (25-50%)")
    L += ["", f"Largest rise {worst:+.1%}: H17 {v}.", ""]
    # descriptive: all strategies, writes effect at 8 and 16 clients
    L += ["## Descriptive: write effect on p95 for every strategy (ratio with/without writes)", "",
          "| strategy | clients | " + " | ".join(BUCKETS) + " |", "|---|---|" + "---|" * len(BUCKETS)]
    for s in STRATS:
        for c in (1, 8, 16):
            r = [get(s, 50, c)[b][0] / get(s, 0, c)[b][0] for b in BUCKETS]
            L.append(f"| {s} | {c} | " + " | ".join(f"{x:.2f}" for x in r) + " |")
    (d / "load_stats.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()

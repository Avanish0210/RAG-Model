"""Paper figures (reviewer weakness W10). Writes PNG and PDF to docs/paper/figures/.

Fig. 1  recall@10 by tenant-size group, per strategy, both embedders (all queries and own-tenant only).
Fig. 2  per-tenant p95 server latency against tenant size (held-out run H-a, 795,048 docs).
Fig. 3  share of tenants meeting recall >= 0.98 and p95 <= 50 ms, per policy, both held-out runs.

Usage: python -m ragbench.c3_figures
"""
from pathlib import Path
import re
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from ragbench.c3_own import RUNS

BASE = Path(__file__).resolve().parents[1]
RES = BASE / "RAG-Research" / "results"
OUT = BASE.parent / "docs" / "paper" / "figures"
BUCKETS = ["<0.1%", "0.1-1%", "1-10%", ">=10%"]
LABEL = {"hnsw_off_ef40": "shared HNSW, post-filter", "hnsw_strict_ef40": "shared HNSW, iterative (1.0 default, forced)",
         "planner_default": "planner default", "partition_default": "per-tenant partitions",
         "partial_default": "per-tenant partial indexes", "exact": "exact scan", "x_exact_halfvec": "half-precision exact scan"}
COLOR = {"hnsw_off_ef40": "#9e9e9e", "hnsw_strict_ef40": "#d95f02", "planner_default": "#7570b3",
         "partition_default": "#1b9e77", "partial_default": "#66a61e", "exact": "#333333", "x_exact_halfvec": "#e6ab02"}
HA = "20261225-071301"


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"{name}.{ext}", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig1():
    strats = ["hnsw_off_ef40", "hnsw_strict_ef40", "planner_default", "partition_default"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    for ax, (model, runs) in zip(axes, RUNS.items()):
        df = pd.concat([pd.read_csv(RES / "c3" / r / "per_query.csv").assign(run=r) for r in runs])
        x = np.arange(len(BUCKETS))
        for k, s in enumerate(strats):
            d = df[df.strategy == s]
            allm = [d[d.bucket == b].groupby(["run", "tenant"])["recall@10"].mean().mean() for b in BUCKETS]
            own = [d[(d.bucket == b) & (d.kind == "own")].groupby(["run", "tenant"])["recall@10"].mean().mean() for b in BUCKETS]
            ax.plot(x, allm, "-o", color=COLOR[s], label=LABEL[s])
            ax.plot(x, own, "--", color=COLOR[s], marker="x", alpha=0.8)
        ax.set_xticks(x, BUCKETS); ax.set_xlabel("tenant size (share of corpus)"); ax.set_title(model.split(" ")[0])
        ax.set_ylim(0, 1.02); ax.grid(alpha=0.3)
    axes[0].set_ylabel("recall@10 vs exact")
    axes[0].legend(fontsize=7, loc="lower right", title="solid: all queries; dashed: own only", title_fontsize=7)
    save(fig, "fig1_recall_by_size")


def fig2():
    df = pd.read_csv(RES / "c3" / HA / "per_query.csv")
    strats = ["exact", "x_exact_halfvec", "hnsw_strict_ef40", "planner_default", "partition_default", "partial_default"]
    fig, ax = plt.subplots(figsize=(6.5, 4))
    for s in strats:
        d = df[df.strategy == s].groupby("tenant").agg(n=("tenant_size", "first"), p95=("latency_ms", lambda v: np.percentile(v, 95)))
        ax.scatter(d.n, d.p95, s=8, color=COLOR[s], label=LABEL[s], alpha=0.75)
    for b in (20, 50, 100):
        ax.axhline(b, color="black", lw=0.6, ls=":")
    ax.set_xscale("log"); ax.set_yscale("log"); ax.grid(alpha=0.3, which="both")
    ax.set_xlabel("tenant size (documents)"); ax.set_ylabel("p95 server latency per tenant (ms)")
    ax.set_title("held-out run H-a (795,048 documents, 200 tenants)", fontsize=9)
    ax.legend(fontsize=7, markerscale=2)
    save(fig, "fig2_latency_vs_size")


def fig3():
    text = (RES / "decision_rule" / "decision_rule.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| 50 \| ([^|]+?) \| ([\d.]+)% \|", text, re.M)
    sections = text.split("## ")[1:]
    data = {}
    for sec in sections:
        name = sec.split(" ")[0]
        data[name] = {p.strip(): float(v) for p, v in re.findall(r"^\| 50 \| ([^|]+?) \| ([\d.]+)% \|", sec, re.M)}
    pols = [p for p in data["Ha"] if not p.startswith("oracle")]
    fig, ax = plt.subplots(figsize=(7, 3.5))
    y = np.arange(len(pols)); h = 0.38
    ax.barh(y - h / 2, [data["Ha"][p] for p in pols], h, label="H-a (795k docs, s = 1.1)", color="#1b9e77")
    ax.barh(y + h / 2, [data["Hb"][p] for p in pols], h, label="H-b (272k docs, s = 1.0)", color="#7570b3")
    ax.set_yticks(y, pols); ax.invert_yaxis(); ax.set_xlim(70, 100); ax.axvline(95, color="black", lw=0.6, ls=":")
    ax.set_xlabel("tenants meeting recall@10 >= 0.98 and p95 <= 50 ms (%)"); ax.legend(fontsize=7, loc="lower left")
    ax.grid(alpha=0.3, axis="x")
    save(fig, "fig3_decision_rule")


if __name__ == "__main__":
    fig1(); fig2(); fig3()
    print("figures in", OUT)

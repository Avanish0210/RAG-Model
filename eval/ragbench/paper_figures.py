"""Figures of the paper (IEEE two-column sizes). Every number is computed here from raw result files.

    python -m ragbench.paper_figures     -> docs/paper/figures/p*.png|pdf and p_numbers.md (the plotted values)
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import config
from .c3_figures import OUT, RES
from .c3_own import BUCKETS, RUNS

INK, MUTED, GRID, GRAY = "#222222", "#666666", "#e3e3e3", "#8a8a8a"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
plt.rcParams.update({"font.family": "Times New Roman", "mathtext.fontset": "stix", "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "legend.fontsize": 7.5,
                     "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "axes.edgecolor": MUTED, "axes.linewidth": 0.6, "text.color": INK,
                     "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "axes.axisbelow": True, "legend.frameon": False})
CAL = {("constructed tenants", "arctic"): ("arctic", "calib", ["run", "tenant"]), ("constructed tenants", "nomic"): ("nomic", "calib", ["run", "tenant"]),
       ("Stack Exchange sites", "arctic"): ("se_arctic", "calib_se", ["tenant"]), ("Stack Exchange sites", "nomic"): ("se_nomic", "calib_se", ["tenant"])}
NUM = []


def boot(v, rng, n=4000):
    v = np.asarray(v, float)
    b = v[rng.integers(0, len(v), (n, len(v)))].mean(1)
    return v.mean(), np.percentile(b, 2.5), np.percentile(b, 97.5)


def save(fig, name):
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"{name}.{ext}", dpi=400, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def c3(runs, strats):
    cols = ["strategy", "kind", "qid", "tenant", "bucket", "recall@10", "ndcg@10"]
    d = pd.concat([pd.read_csv(RES / "c3" / r / "per_query.csv", usecols=cols).assign(run=r) for r in runs])
    return d[d.strategy.isin(strats)]


def recall_by_size(rng):
    S = [("hnsw_off_ef40", "shared, post-filter", GRAY, "v", ":"), ("hnsw_strict_ef40", "shared, iterative (1.0, forced)", ORANGE, "s", "--"),
         ("planner_default", "planner's choice", AQUA, "D", "-."), ("partition_default", "one partition per tenant", BLUE, "o", "-")]
    fig, axes = plt.subplots(1, 2, figsize=(3.45, 2.0), sharey=True)
    for ax, (model, runs) in zip(axes, RUNS.items()):
        d = c3(runs, [s[0] for s in S])
        for k, (s, lab, col, mk, ls) in enumerate(S):
            r = np.array([boot(d[(d.strategy == s) & (d.bucket == b)].groupby(["run", "tenant"])["recall@10"].mean(), rng) for b in BUCKETS])
            x = np.arange(4) + (k - 1.5) * 0.05
            ax.errorbar(x, r[:, 0], [r[:, 0] - r[:, 1], r[:, 2] - r[:, 0]], color=col, marker=mk, ms=4, lw=1.2, ls=ls, elinewidth=0.9, capsize=2, label=lab, mec="white", mew=0.5)
            NUM.append(f"recall_by_size {model} {s}: " + "; ".join(f"{b} {a:.3f} [{lo:.3f}, {hi:.3f}]" for b, (a, lo, hi) in zip(BUCKETS, r)))
        ax.set_xticks(range(4), ["<0.1", "0.1–1", "1–10", "≥10"])
        ax.set_xlabel("tenant size (% of documents)")
        ax.set_title(model.split(" ")[0], loc="left")
        ax.set_ylim(0, 1.03)
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("recall@10")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=2, bbox_to_anchor=(0.53, 1.13), handlelength=2.6, columnspacing=1.2)
    fig.tight_layout(w_pad=0.6)
    save(fig, "p1_recall_by_size")


def recall_vs_ndcg(rng):
    fig, axes = plt.subplots(2, 1, figsize=(3.45, 2.5), sharex=True)
    key = ["run", "kind", "qid", "tenant"]
    for ax, (model, runs) in zip(axes, RUNS.items()):
        d = c3(runs, ["exact", "hnsw_strict_ef40"])
        d = d[d.kind == "own"].drop_duplicates(["strategy", *key])
        j = d[d.strategy == "hnsw_strict_ef40"].join(d[d.strategy == "exact"].set_index(key)[["recall@10", "ndcg@10"]].add_suffix("_ex"), on=key)
        for m, lab, col, mk, off in (("recall@10", "recall@10", ORANGE, "s", -0.16), ("ndcg@10", "nDCG@10", BLUE, "o", 0.16)):
            for i, b in enumerate(BUCKETS[:3]):
                a = j[j.bucket == b]
                g = pd.DataFrame({"v": a[m + "_ex"] - a[m], "c": a.run + "/" + a.tenant.astype(str)}).groupby("c").v.agg(["sum", "count"]).to_numpy(float)
                k = rng.integers(0, len(g), (4000, len(g)))
                bs = g[k, 0].sum(1) / g[k, 1].sum(1)
                v, lo, hi = g[:, 0].sum() / g[:, 1].sum(), *np.percentile(bs, [2.5, 97.5])
                ax.barh(i + off, v, 0.28, color=col, label=lab if i == 0 else None)
                ax.plot([lo, hi], [i + off] * 2, color=INK, lw=0.8)
                ax.text(hi + 0.006, i + off, f"{v:.3f}", va="center", fontsize=7)
                NUM.append(f"loss {model} {b} {m}: {v:.3f} [{lo:.3f}, {hi:.3f}], n={len(a)}")
        ax.set_yticks(range(3), ["<0.1%", "0.1–1%", "1–10%"])
        ax.invert_yaxis()
        ax.set_xlim(0, 0.42)
        ax.grid(axis="y", visible=False)
        ax.set_title(model.split(" ")[0], loc="left", pad=2)
    axes[1].set_xlabel("loss against exact search, same own-tenant queries")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper right", ncol=2, bbox_to_anchor=(0.98, 1.02))
    fig.tight_layout(h_pad=0.4)
    save(fig, "p2_recall_vs_ndcg")


def runs_of(folder, variant):
    import json
    return [p.parent.name for p in sorted((RES / folder).glob("*/manifest.json"))
            if (a := json.loads(p.read_text())["args"])["query_variant"] == variant and "msmarco" not in a["model"]]


def source_scatter():
    fig, axes = plt.subplots(1, 2, figsize=(3.45, 1.95), sharey=True)
    for ax, (name, var) in zip(axes, (("arctic", "arctic"), ("nomic", "plain"))):
        d = pd.concat([pd.read_csv(RES / "calib_se" / r / "recall.csv") for r in runs_of("calib_se", var)])
        m = d[d.ef == 40].groupby(["tenant", "source"])["recall@10"].mean().unstack()
        ax.plot([0, 1], [0, 1], color=MUTED, lw=0.7)
        for s, lab, col, mk in (("stored", "stored vectors", ORANGE, "s"), ("borrowed", "borrowed queries", BLUE, "o")):
            ax.scatter(m.own_eval, m[s], s=9, color=col, marker=mk, lw=0.3, edgecolor="white", label=lab, clip_on=False)
            NUM.append(f"scatter SE {name} {s}: mean {m[s].mean():.3f} own {m.own_eval.mean():.3f}; above own {(m[s] > m.own_eval).mean():.3f}; n={len(m)}")
        lo = 0.62
        ax.set(xlim=(0.75, 1.005), ylim=(lo, 1.005), title=name, xlabel="recall@10, own queries")
        ax.title.set_ha("left"); ax.title.set_x(0)
    axes[0].set_ylabel("recall@10, calibration queries")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=2, bbox_to_anchor=(0.53, 1.07), handletextpad=0.2)
    fig.tight_layout(w_pad=0.6)
    save(fig, "p3_source_bias")


POL = [("default ef 40", "default (ef 40)"), ("stored vectors", "stored vectors"), ("own log (50)", "own log, 50 queries"),
       ("borrowed, one ef for all", "borrowed, one ef for all"), ("borrowed", "borrowed, per tenant")]


def policies(rng):
    fig, axes = plt.subplots(2, 2, figsize=(3.45, 3.0), sharey=True, sharex=True)
    for ax, ((corp, model), (f, _, unit)) in zip(axes.flat, CAL.items()):
        for t, col, mk, off, face in ((0.95, BLUE, "o", -0.14, BLUE), (0.98, ORANGE, "s", 0.14, "white")):
            d = pd.read_csv(RES / "calib_analysis" / f"{f}_{t}.csv")
            for i, (p, _) in enumerate(POL):
                v, lo, hi = boot(d[d.policy == p].groupby(unit).met.mean(), rng)
                ax.plot([100 * lo, 100 * hi], [i + off] * 2, color=col, lw=1.1)
                ax.plot(100 * v, i + off, mk, color=col, mfc=face, ms=4.5, label=f"target {t}" if i == 0 else None, clip_on=False)
                NUM.append(f"policies {corp} {model} target {t} {p}: {v:.3f} [{lo:.3f}, {hi:.3f}] n={d[d.policy == p].groupby(unit).ngroups}")
        ax.set_yticks(range(5), [x[1] for x in POL])
        ax.set_xlim(-3, 103)
        ax.set_xticks([0, 25, 50, 75, 100])
        ax.set_title(f"{corp.replace(' tenants', '').replace(' sites', '')}, {model}", loc="left", fontsize=7.5)
    for ax in axes[1]:
        ax.set_xlabel("tenants meeting it (%)")
    axes[0, 0].invert_yaxis()
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="upper center", ncol=2, bbox_to_anchor=(0.62, 1.05))
    fig.tight_layout(w_pad=0.5)
    save(fig, "p4_policies")


def tradeoff():
    fig, axes = plt.subplots(1, 2, figsize=(3.45, 2.1), sharey=True)
    for ax, (corp, model) in zip(axes, (("constructed tenants", "arctic"), ("Stack Exchange sites", "arctic"))):
        f, folder, unit = CAL[corp, model]
        rows = []
        for r in runs_of(folder, "arctic"):
            d = pd.read_csv(RES / folder / r / "recall.csv")
            e = d[d.source == "own_eval"].groupby(["tenant", "ef"])["recall@10"].agg(["mean", "size"]).reset_index()
            l = pd.read_csv(RES / folder / r / "latency.csv").groupby(["tenant", "ef"]).ms.median().rename("ms").reset_index()
            rows.append(e[e["size"] >= 50].merge(l, on=["tenant", "ef"]))
        x = pd.concat(rows)
        g = x.assign(ok=x["mean"] >= .98 - 1e-9).groupby("ef").agg(ok=("ok", "mean"), ms=("ms", "mean"))
        ax.plot(g.ms, 100 * g.ok, "-o", color=GRAY, ms=3, lw=1.1, label="same ef for all, no calibration")
        for ef in (40, 120, 240, 640):
            ax.annotate(f"{ef}", (g.ms[ef], 100 * g.ok[ef]), textcoords="offset points", xytext=(-3, 5) if ef == 40 else (3, -8), fontsize=6.5, color=MUTED)
        d = pd.read_csv(RES / "calib_analysis" / f"{f}_0.98.csv")
        for p, lab, col, mk in (("stored vectors", "stored vectors", ORANGE, "s"), ("borrowed, one ef for all", "borrowed, one ef for all", AQUA, "^"),
                                ("borrowed", "borrowed, per tenant", BLUE, "D")):
            q = d[d.policy == p]
            ax.plot(q.ms.mean(), 100 * q.met.mean(), mk, color=col, ms=5.5, mec="white", mew=0.5, label=lab, ls="none", clip_on=False)
            NUM.append(f"tradeoff {corp} {p}: {q.ms.mean():.3f} ms, {q.met.mean():.3f}")
        ax.set_xscale("log")
        ax.set_xticks([0.5, 1, 2, 5], ["0.5", "1", "2", "5"])
        ax.minorticks_off()
        ax.set(xlim=(0.28, 7), ylim=(-3, 104), xlabel="mean server time (ms)")
        ax.set_title(corp, loc="left")
    axes[0].set_ylabel("% of tenants with recall@10 ≥ 0.98")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=2, bbox_to_anchor=(0.53, 1.14), columnspacing=1, handletextpad=0.4)
    fig.tight_layout(w_pad=0.6)
    save(fig, "p5_tradeoff")


if __name__ == "__main__":
    r = np.random.default_rng(1)
    recall_by_size(r); recall_vs_ndcg(r); source_scatter(); policies(r); tradeoff()
    (OUT / "p_numbers.md").write_text("# Values drawn in the paper figures (ragbench.paper_figures)\n\n" + "\n".join(f"- {x}" for x in NUM), encoding="utf-8")
    print("\n".join(NUM))

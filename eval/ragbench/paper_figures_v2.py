"""Figures 3-5 of paper version 2: three embedding models and the safety-margin rival. Version-1 figures are not touched.

    python -m ragbench.paper_figures_v2    -> docs/paper/figures/v2_*.png|pdf, v2_numbers.md
"""
import numpy as np
import pandas as pd

from . import calib_e49
from . import paper_figures as pf
from .paper_figures import AQUA, BLUE, GRAY, INK, MUTED, ORANGE, OUT, RES, boot, plt, save

MODELS = {"arctic": ("arctic", "se_arctic"), "nomic": ("nomic", "se_nomic"), "marco": ("marco", "se_marco")}
CORP = (("constructed", "calib", ["run", "tenant"]), ("sites", "calib_se", ["tenant"]))
TITLE = {"constructed": "constructed", "sites": "Stack Exchange"}
NUM = []


def runs(folder, model):
    return calib_e49.runs(folder) if model == "marco" else pf.runs_of(folder, {"arctic": "arctic", "nomic": "plain"}[model])


def policy(corpus, model, target):
    f = MODELS[model][corpus == "sites"]
    d = pd.read_csv(RES / "calib_analysis" / f"{f}_{target}.csv")
    g = pd.read_csv(RES / "calib_analysis" / ("margin_marco.csv" if model == "marco" else "margin.csv"))
    g = g[(g.corpus == corpus) & (g.model == model) & (g.target == target) & (g.policy == "stored x4")]
    return pd.concat([d, g])


def scatter(name="v2_source_bias", left=0.77):
    fig, axes = plt.subplots(1, 3, figsize=(3.45, 1.75), sharey=True)
    for ax, m in zip(axes, MODELS):
        d = pd.concat([pd.read_csv(RES / "calib_se" / r / "recall.csv") for r in runs("calib_se", m)])
        w = d[d.ef == 40].groupby(["tenant", "source"])["recall@10"].mean().unstack()
        ax.plot([left, 1], [left, 1], color=MUTED, lw=0.7)
        for s, lab, col, mk in (("stored", "stored vectors", ORANGE, "s"), ("borrowed", "borrowed queries", BLUE, "o")):
            ax.scatter(w.own_eval, w[s], s=8, color=col, marker=mk, lw=0.3, edgecolor="white", label=lab, clip_on=False)
            NUM.append(f"scatter {m} {s}: mean {w[s].mean():.3f}, own {w.own_eval.mean():.3f}; above own {(w[s] > w.own_eval).mean():.3f}; min drawn {w[s].min():.3f}/{w.own_eval.min():.3f}; n={len(w)}")
        ax.set(xlim=(left, 1.005), ylim=(0.55, 1.005), xticks=(0.8, 0.9, 1.0))
        ax.set_title(m, loc="left")
    axes[0].set_ylabel("recall@10, calibration queries")
    axes[1].set_xlabel("recall@10, the tenant's own queries")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=2, bbox_to_anchor=(0.55, 1.08), handletextpad=0.2)
    fig.tight_layout(w_pad=0.4)
    save(fig, name)


POL = [("default ef 40", "default (ef 40)"), ("stored vectors", "stored vectors"), ("stored x4", "stored vectors ×4"), ("own log (50)", "own log, 50 queries"),
       ("borrowed, one ef for all", "borrowed, one ef for all"), ("borrowed", "borrowed, per tenant")]


def policies(rng):
    fig, axes = plt.subplots(3, 2, figsize=(3.45, 4.5), sharey=True, sharex=True)
    for row, m in zip(axes, MODELS):
        for ax, (corpus, _, unit) in zip(row, CORP):
            for t, col, mk, off, face in ((0.95, BLUE, "o", -0.15, BLUE), (0.98, ORANGE, "s", 0.15, "white")):
                d = policy(corpus, m, t)
                for i, (p, _) in enumerate(POL):
                    x = d[d.policy == p]
                    v, lo, hi = boot(x.groupby(unit).met.mean(), rng)
                    ax.plot([100 * lo, 100 * hi], [i + off] * 2, color=col, lw=1.1)
                    ax.plot(100 * v, i + off, mk, color=col, mfc=face, ms=4.2, label=f"target {t}" if i == 0 else None, clip_on=False)
                    NUM.append(f"policies {corpus} {m} {t} {p}: {v:.3f} [{lo:.3f}, {hi:.3f}] n={x.groupby(unit).ngroups} ms={x.ms.mean():.3f}")
            ax.set_yticks(range(len(POL)), [x[1] for x in POL])
            ax.set_xlim(-3, 103)
            ax.set_xticks([0, 25, 50, 75, 100])
            ax.set_title(f"{TITLE[corpus]}, {m}", loc="left", fontsize=7.5, pad=3)
    for ax in axes[-1]:
        ax.set_xlabel("tenants meeting it (%)")
    axes[0, 0].invert_yaxis()
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="upper center", ncol=2, bbox_to_anchor=(0.62, 1.025))
    fig.tight_layout(w_pad=0.5, h_pad=0.5)
    save(fig, "v2_policies")


def tradeoff():
    fig, axes = plt.subplots(2, 2, figsize=(3.45, 3.4), sharey=True, sharex=True)
    for row, m in zip(axes, ("arctic", "marco")):
        for ax, (corpus, folder, _) in zip(row, CORP):
            x = []
            for r in runs(folder, m):
                e = pd.read_csv(RES / folder / r / "recall.csv")
                e = e[e.source == "own_eval"].groupby(["tenant", "ef"])["recall@10"].agg(["mean", "size"]).reset_index()
                l = pd.read_csv(RES / folder / r / "latency.csv").groupby(["tenant", "ef"]).ms.median().rename("ms").reset_index()
                x.append(e[e["size"] >= 50].merge(l, on=["tenant", "ef"]))
            x = pd.concat(x)
            g = x.assign(ok=x["mean"] >= .98 - 1e-9).groupby("ef").agg(ok=("ok", "mean"), ms=("ms", "mean"))
            ax.plot(g.ms, 100 * g.ok, "-o", color=GRAY, ms=3, lw=1.1, label="same fixed ef for all")
            for ef in (40, 120, 640):
                ax.annotate(f"{ef}", (g.ms[ef], 100 * g.ok[ef]), textcoords="offset points", xytext={40: (-3, 5), 120: (-13, 2), 640: (-4, -9)}[ef], fontsize=6.5, color=MUTED)
            d = policy(corpus, m, 0.98)
            for p, lab, col, mk, face in (("stored vectors", "stored vectors", ORANGE, "s", ORANGE), ("stored x4", "stored vectors ×4", ORANGE, "s", "white"),
                                          ("borrowed, one ef for all", "borrowed, one ef for all", AQUA, "^", AQUA), ("borrowed", "borrowed, per tenant", BLUE, "D", BLUE)):
                q = d[d.policy == p]
                ax.plot(q.ms.mean(), 100 * q.met.mean(), mk, color=col, mfc=face, ms=5, mew=0.9 if face == "white" else 0.4, mec=col if face == "white" else "white", label=lab, ls="none", clip_on=False)
                NUM.append(f"tradeoff {corpus} {m} {p}: {q.ms.mean():.3f} ms, {q.met.mean():.3f}")
            ax.set_xscale("log")
            ax.set_xticks([0.5, 1, 2, 5, 10], ["0.5", "1", "2", "5", "10"])
            ax.minorticks_off()
            ax.set(xlim=(0.28, 15), ylim=(-4, 105))
            ax.set_title(f"{TITLE[corpus]}, {m}", loc="left", fontsize=7.5, pad=3)
    for ax in axes[1]:
        ax.set_xlabel("mean server time (ms)")
    fig.supylabel("% of tenants with recall@10 ≥ 0.98", fontsize=8, x=0.02)
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="upper center", ncol=2, bbox_to_anchor=(0.53, 1.12), columnspacing=1, handletextpad=0.4)
    fig.tight_layout(w_pad=0.6, h_pad=0.6)
    save(fig, "v2_tradeoff")


if __name__ == "__main__":
    r = np.random.default_rng(2)
    scatter(); policies(r); tradeoff()
    scatter("v3_source_bias", 0.74)
    (OUT / "v2_numbers.md").write_text("# Values drawn in the version-2 figures (ragbench.paper_figures_v2)\n\n" + "\n".join(f"- {x}" for x in NUM), encoding="utf-8")
    print("\n".join(NUM))

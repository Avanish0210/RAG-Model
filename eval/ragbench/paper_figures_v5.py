"""New figures of paper version 5 (three corpora, learned settings).

    python -m ragbench.paper_figures_v5    -> docs/paper/figures/v5_{source,policies,learned,shift}.png|pdf, v5_numbers.md
"""
import re

import numpy as np
import pandas as pd

from .paper_figures import BLUE, GRAY, INK, MUTED, ORANGE, OUT, RES, boot, plt, save
from .paper_figures_v2 import MODELS, runs

NUM = []
A = RES / "calib_analysis"
CORP = (("constructed", "constr.", ["run", "tenant"]), ("sites", "sites", ["tenant"]), ("hosts", "web hosts", ["tenant"]))
POL = [("default ef 40", "default (ef 40)"), ("stored vectors", "stored vectors"), ("stored x4", "stored vectors ×4"), ("own log (50)", "own log, 50 queries"),
       ("borrowed, one ef for all", "borrowed, one ef"), ("borrowed", "borrowed, per tenant"), ("fixed 320", "ef 320 for all")]


def source():
    fig, axes = plt.subplots(2, 3, figsize=(3.45, 3.0), sharey=True, sharex=True)
    for row, (folder, name) in zip(axes, (("calib_se", "sites"), ("calib_ms", "web hosts"))):
        for ax, m in zip(row, MODELS):
            use = runs(folder, m)
            use = use[:1] if folder == "calib_ms" else use
            d = pd.concat([pd.read_csv(RES / folder / r / "recall.csv") for r in use])
            w = d[d.ef == 40].groupby(["tenant", "source"])["recall@10"].mean().unstack()
            ax.plot([0.72, 1], [0.72, 1], color=MUTED, lw=0.7)
            for s, lab, col, mk in (("stored", "stored vectors", ORANGE, "s"), ("borrowed", "borrowed queries", BLUE, "o")):
                ax.scatter(w.own_eval, w[s], s=7, color=col, marker=mk, lw=0.3, edgecolor="white", label=lab, clip_on=False)
                NUM.append(f"source {name} {m} {s}: mean {w[s].mean():.3f}, own {w.own_eval.mean():.3f}; above own {(w[s] > w.own_eval).mean():.3f}; min {w[s].min():.3f}/{w.own_eval.min():.3f}; n={len(w)}")
            ax.set(xlim=(0.72, 1.005), ylim=(0.55, 1.005), xticks=(0.8, 0.9, 1.0))
            ax.set_title(f"{name}, {m}", loc="left", fontsize=7.5, pad=3)
    fig.supylabel("recall@10, calibration queries", fontsize=8, x=0.02)
    axes[1, 1].set_xlabel("recall@10, the tenant's own queries")
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="upper center", ncol=2, bbox_to_anchor=(0.55, 1.04), handletextpad=0.2)
    fig.tight_layout(w_pad=0.4, h_pad=0.4)
    save(fig, "v5_source")


def policies(rng):
    D = pd.concat([pd.read_csv(A / "final_policies.csv"), pd.read_csv(A / "hosts_policies.csv")])
    fig, axes = plt.subplots(3, 3, figsize=(3.45, 4.3), sharey=True, sharex=True)
    for row, m in zip(axes, MODELS):
        for ax, (corpus, title, unit) in zip(row, CORP):
            for t, col, mk, off, face in ((0.95, BLUE, "o", -0.16, BLUE), (0.98, ORANGE, "s", 0.16, "white")):
                d = D[(D.corpus == corpus) & (D.model == m) & (D.target == t)]
                for i, (p, _) in enumerate(POL):
                    x = d[d.policy == p]
                    v, lo, hi = boot(x.groupby(unit).met.mean(), rng)
                    ax.plot([100 * lo, 100 * hi], [i + off] * 2, color=col, lw=1.0)
                    ax.plot(100 * v, i + off, mk, color=col, mfc=face, ms=3.6, mew=0.8, label=f"target {t}" if i == 0 else None, clip_on=False)
                    NUM.append(f"policies {corpus} {m} {t} {p}: {v:.3f} [{lo:.3f}, {hi:.3f}] n={x.groupby(unit).ngroups} ms={x.ms.mean():.3f}")
            ax.set_yticks(range(len(POL)), [x[1] for x in POL])
            ax.set(xlim=(-4, 104), xticks=(0, 50, 100))
            ax.set_title(f"{title}, {m}", loc="left", fontsize=7, pad=3)
    axes[2, 1].set_xlabel("tenants meeting the target (%)")
    axes[0, 0].invert_yaxis()
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="upper center", ncol=2, bbox_to_anchor=(0.62, 1.025))
    fig.tight_layout(w_pad=0.3, h_pad=0.4)
    save(fig, "v5_policies")


def cases(name, n_log=40):
    """Per-case means from the report of ragbench.transfer."""
    out = []
    for b in (RES / "transfer" / f"{name}.md").read_text(encoding="utf-8").split("\n## ")[1:]:
        h = re.match(r"(.*), target ([\d.]+), (\d+) logged", b)
        for x in re.findall(r"^\| ([\w ]+) \| ([\d.]+) \[[^|]*\| ([\d.]+) \|", b, re.M):
            if int(h[3]) == n_log:
                out.append((h[1], float(h[2]), x[0], float(x[1]), float(x[2])))
    return pd.DataFrame(out, columns="model target policy met ms".split())


def dots(ax, y, v, col, mk="o", face=None, off=0, label=None):
    ax.plot(v, np.full(len(v), y + off), mk, color=col, mfc=face or col, ms=3.2, mew=0.6, alpha=0.75, clip_on=False, ls="none", label=label)
    ax.plot([np.mean(v)] * 2, [y + off - 0.3, y + off + 0.3], color=INK, lw=1.4)


def learned():
    d = cases("ms_sites")
    h = pd.read_csv(A / "hosts_policies.csv").groupby(["policy", "model", "target"])[["met", "ms"]].mean().reset_index()
    get = lambda p: h[h.policy == p] if p in ("stored x4", "pooled own logs, one ef for all", "own log (50)") else d[d.policy == p]
    P = [("stored", "stored vectors"), ("pooled own logs, one ef for all", "pooled mean of all logs"), ("fixed", "one learned ef"), ("transfer", "learned per tenant"), ("generated", "generated questions"),
         ("borrowed", "borrowed, per tenant"), ("stored x4", "stored vectors ×4"), ("ef 320", "ef 320 for all"), ("oracle", "best possible")]
    fig, (a, b) = plt.subplots(1, 2, figsize=(3.45, 2.35), sharey=True)
    for i, (p, _) in enumerate(P):
        x = get(p)
        assert len(x) == 6, p
        col = BLUE if p in ("fixed", "transfer") else GRAY
        dots(a, i, 100 * x.met.to_numpy(), col)
        dots(b, i, x.ms.to_numpy(), col)
        NUM.append(f"learned hosts {p}: met {x.met.mean():.3f} (worst {x.met.min():.3f}), ms {x.ms.mean():.3f}")
    a.axvline(95, color=MUTED, lw=0.7, ls=(0, (3, 2)))
    a.set_yticks(range(len(P)), [x[1] for x in P])
    a.set(xlim=(36, 101), xticks=(40, 60, 80, 95), xlabel="tenants meeting it (%)")
    b.set(xlim=(0, 1.95), xticks=(0, 0.5, 1, 1.5), xlabel="mean server time (ms)")
    a.invert_yaxis()
    fig.tight_layout(w_pad=0.6)
    save(fig, "v5_learned")


def shift():
    s = pd.read_csv(RES / "transfer" / "ext_shift.csv").groupby(["shift", "src_model", "corpus", "model", "target", "policy"]).met.mean().reset_index()
    g = pd.read_csv(RES / "transfer" / "ext_guard.csv").groupby(["split", "corpus", "model", "target", "policy"]).met.mean().reset_index()
    rows = [("tenants like the logged ones", lambda c, p: s[(s["shift"] == "none") & (s.corpus == c) & (s.policy == p)]),
            ("larger tenants", lambda c, p: g[(g.split == "size") & (g.corpus == c) & (g.policy == p)]),
            ("tenants of the other corpus", lambda c, p: s[(s["shift"] == "corpus") & (s.corpus == c) & (s.policy == p)]),
            ("another embedding model", lambda c, p: s[(s["shift"] == "model") & (s.corpus == c) & (s.policy == p)])]
    fig, axes = plt.subplots(1, 2, figsize=(3.45, 1.85), sharey=True)
    for ax, (c, title) in zip(axes, (("hosts", "used on web hosts"), ("sites", "used on sites"))):
        for i, (_, f) in enumerate(rows):
            for p, lab, col, mk, off, face in (("fixed", "one learned ef", BLUE, "o", -0.19, BLUE), ("transfer", "learned per tenant", ORANGE, "s", 0.19, "white")):
                v = 100 * f(c, p).met.to_numpy()
                ax.plot(v, np.full(len(v), i + off), mk, color=col, mfc=face, ms=3.2, mew=0.7, ls="none", clip_on=False, label=lab if i == 0 else None)
                ax.plot([v.mean()] * 2, [i + off - 0.17, i + off + 0.17], color=INK, lw=1.4)
                NUM.append(f"shift to {c}, {rows[i][0]}, {p}: mean {v.mean():.1f}, worst {v.min():.1f}, n={len(v)}, at least 95: {(v >= 95).sum()}")
        ax.axvline(95, color=MUTED, lw=0.7, ls=(0, (3, 2)))
        ax.set(xlim=(28, 101), xticks=(40, 60, 80, 95))
        ax.set_title(title, loc="left", fontsize=7.5, pad=3)
    axes[0].set_yticks(range(4), [r[0].replace("tenants like", "tenants like\n").replace("tenants of", "tenants of\n").replace("another ", "another\n") for r in rows])
    axes[0].invert_yaxis()
    fig.supxlabel("tenants meeting the target (%)", fontsize=8, x=0.62, y=0.075)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=2, bbox_to_anchor=(0.6, 1.07), handletextpad=0.2)
    fig.tight_layout(w_pad=0.6)
    save(fig, "v5_shift")


if __name__ == "__main__":
    source(); policies(np.random.default_rng(5)); learned(); shift()
    (OUT / "v5_numbers.md").write_text("# Values drawn in the version-5 figures (ragbench.paper_figures_v5)\n\n" + "\n".join(f"- {x}" for x in NUM), encoding="utf-8")
    print("\n".join(NUM))

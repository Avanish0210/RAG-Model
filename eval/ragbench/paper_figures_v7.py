"""New figure of paper version 7: throughput and latency with 16 clients, relative to ef_search 320, with generated questions (E58).

    python -m ragbench.paper_figures_v7    -> docs/paper/figures/v7_load.png|pdf
"""
import pandas as pd

from .paper_figures import AQUA, BLUE, INK, MUTED, ORANGE, RES, plt, save

A = pd.read_csv(RES / "calib_load_gen" / "summary.csv").set_index(["model", "clients", "arm"])
NAME = {"snowflake-arctic-embed": "arctic", "nomic-embed-text": "nomic", "msmarco-distilbert-cos-v5": "marco"}
CASES = [(m, g) for m in NAME for g in ("95", "98")]
fig, axes = plt.subplots(1, 2, figsize=(3.45, 1.75), sharey=True)
for ax, col, title in zip(axes, ("tps", "p95"), ("queries per second", "95th percentile latency")):
    for i, (m, g) in enumerate(CASES):
        v = {a: A.loc[(m, 16, a + g), col] / A.loc[(m, 16, "ef320"), col] for a in ("gen", "one", "bor")}
        ax.plot(list(v.values()), [i] * 3, color=MUTED, lw=0.7, zorder=1)
        ax.plot(v["gen"], i, "D", color=AQUA, ms=4, label="generated" if i == 0 else None)
        ax.plot(v["one"], i, "o", color=BLUE, ms=4, label="learned" if i == 0 else None)
        ax.plot(v["bor"], i, "s", color=ORANGE, mfc="white", ms=3.8, mew=0.9, label="borrowed" if i == 0 else None)
    ax.axvline(1, color=INK, lw=0.8, ls=(0, (3, 2)))
    ax.set_title(title, loc="left", fontsize=7.5, pad=3)
axes[0].set(xlim=(0, 2.9), xticks=(0, 1, 2))
axes[1].set(xlim=(0, 1.45), xticks=(0, 0.5, 1))
axes[0].set_yticks(range(6), [f"{NAME[m]} 0.{g}" for m, g in CASES])
axes[0].invert_yaxis()
fig.supxlabel("ratio to ef 320 for all (= 1)", fontsize=8, x=0.58, y=0.07)
fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=3, bbox_to_anchor=(0.58, 1.07), handletextpad=0.2, columnspacing=1)
fig.tight_layout(w_pad=0.8)
save(fig, "v7_load")

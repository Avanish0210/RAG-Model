"""Figures 4 and 5 of paper version 4: as in version 2, but from the 2,000 draws of ragbench.calib_final (E51).

    python -m ragbench.paper_figures_v4    -> docs/paper/figures/v4_{policies,tradeoff}.png|pdf, v4_numbers.md
"""
import numpy as np
import pandas as pd

from . import paper_figures_v2 as v2

D = pd.read_csv(v2.RES / "calib_analysis" / "final_policies.csv")
_save = v2.save
v2.policy = lambda c, m, t: D[(D.corpus == c) & (D.model == m) & (D.target == t)]
v2.save = lambda fig, name: _save(fig, name.replace("v2_", "v4_"))

if __name__ == "__main__":
    v2.policies(np.random.default_rng(2))
    v2.tradeoff()
    (v2.OUT / "v4_numbers.md").write_text("# Values drawn in the version-4 figures (ragbench.paper_figures_v4)\n\n" + "\n".join(f"- {x}" for x in v2.NUM), encoding="utf-8")

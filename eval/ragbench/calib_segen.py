"""E56: generated questions as calibration queries on the Stack Exchange sites, which the generator was not trained on.

    python -m ragbench.calib_segen generate
    python -m ragbench.calib_segen run --model M --query-variant V --timing      -> results/calib_se_gen

Generation, sampling, build, recall and timing are the functions of E52 and E45; only the folder differs. Seed 1 gives the same query split as E45.
"""
import argparse

from . import calib_ms, calib_se, config

ap = argparse.ArgumentParser()
ap.add_argument("step", choices=["generate", "run"])
ap.add_argument("--model", default=config.EMBED_MODEL)
ap.add_argument("--query-variant", default="plain")
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--timing", action="store_true")
ap.add_argument("--timing-queries", type=int, default=30)
ap.add_argument("--max-tenants", type=int, default=0, help="smoke runs only")

if __name__ == "__main__":
    a = ap.parse_args()
    calib_ms.ROOT = calib_se.ROOT
    calib_se.OUT, calib_se.EXTRA = "calib_se_gen", calib_ms.add_generated
    {"generate": calib_ms.generate, "run": calib_se.run}[a.step](a)

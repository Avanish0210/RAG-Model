"""CLI: download revision snapshots for a list of Wikipedia articles and build the benchmark.

    python -m ragbench.lifecycle.build_lifecycle --articles articles.txt --start 2022-01-01 --end 2026-11-30 --snapshots 8

articles.txt: one exact Wikipedia title per line. Choose articles with facts that change (populations, office holders, rankings,
statistics, product versions, records). Re-running reuses the raw-snapshot cache. Wikipedia text is CC BY-SA 4.0: keep attribution
(the build writes SOURCES.json with titles and revision ids) when you release the benchmark.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from .. import config
from . import build as B
from . import wiki


def load_or_fetch(title: str, dates: list[str], cache: Path, sleep: float, ua: str) -> list[wiki.Revision]:
    f = cache / (B.re.sub(r"[^A-Za-z0-9]+", "_", title) + ".json")
    if f.exists():
        return [wiki.Revision(**r) for r in json.loads(f.read_text(encoding="utf-8"))]
    revs = wiki.fetch_snapshots(title, dates, get=lambda p: wiki.http_get(p, ua), sleep=sleep)
    f.write_text(json.dumps([r.__dict__ for r in revs]), encoding="utf-8")
    return revs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--articles", required=True)
    ap.add_argument("--start", default="2022-01-01")
    ap.add_argument("--end", default="2026-11-30")
    ap.add_argument("--snapshots", type=int, default=8)
    ap.add_argument("--name", default="lifecycle-v0")
    ap.add_argument("--sleep", type=float, default=0.5, help="seconds between API calls (be polite)")
    ap.add_argument("--contact", default=os.environ.get("LIFECYCLE_CONTACT", ""), help="your email for the User-Agent")
    ap.add_argument("--max-changed", type=int, default=5)
    ap.add_argument("--max-stable", type=int, default=5)
    args = ap.parse_args(argv)
    ua = f"ragbench-lifecycle/0.1 (academic research; contact: {args.contact or 'unset'})"
    titles = [t.strip() for t in Path(args.articles).read_text(encoding="utf-8").splitlines() if t.strip() and not t.startswith("#")]
    dates = wiki.snapshot_dates(args.start, args.end, args.snapshots)
    cache = config.subdir("cache", "wiki_snapshots")
    arts = {}
    for i, t in enumerate(titles, 1):
        arts[t] = load_or_fetch(t, dates, cache, args.sleep, ua)
        print(f"[{i}/{len(titles)}] {t}: {len(arts[t])} snapshots")
    out = config.subdir("datasets", args.name)
    stats = B.build(arts, out, name=args.name, max_changed_per_article=args.max_changed,
                    max_stable_per_article=args.max_stable)
    (out / "SOURCES.json").write_text(json.dumps(
        {t: [{"revid": r.revid, "timestamp": r.timestamp} for r in revs] for t, revs in arts.items()}, indent=1), encoding="utf-8")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()

"""Wikipedia revision snapshots (MediaWiki API) and wikitext cleaning.

Network access is injected (`get`) so everything is testable offline. Respect the Wikimedia API etiquette:
send a descriptive User-Agent with contact info and keep the request rate low (see --sleep in build_lifecycle).
"""
from __future__ import annotations

import datetime as dt
import re
import time
from dataclasses import dataclass

API = "https://en.wikipedia.org/w/api.php"
USER_AGENT = "ragbench-lifecycle/0.1 (academic research; set your contact email in LIFECYCLE_UA)"


@dataclass
class Revision:
    revid: int
    timestamp: str          # ISO 8601, e.g. 2024-03-01T12:00:00Z
    text: str               # plain text after cleaning

    @property
    def epoch(self) -> float:
        return dt.datetime.fromisoformat(self.timestamp.replace("Z", "+00:00")).timestamp()


def http_get(params: dict, ua: str = USER_AGENT) -> dict:
    import requests
    r = requests.get(API, params=params, headers={"User-Agent": ua}, timeout=60)
    r.raise_for_status()
    return r.json()


def snapshot_dates(start: str, end: str, n: int) -> list[str]:
    """n evenly spaced ISO timestamps from start to end inclusive (YYYY-MM-DD inputs)."""
    a = dt.datetime.fromisoformat(start).replace(tzinfo=dt.timezone.utc)
    b = dt.datetime.fromisoformat(end).replace(tzinfo=dt.timezone.utc)
    if n < 2:
        return [b.strftime("%Y-%m-%dT%H:%M:%SZ")]
    return [(a + (b - a) * i / (n - 1)).strftime("%Y-%m-%dT%H:%M:%SZ") for i in range(n)]


def fetch_revision_at(title: str, ts: str, get=http_get) -> tuple[int, str, str] | None:
    """The revision that was current at `ts` (newest revision at or before it). None if the page did not exist."""
    data = get({"action": "query", "format": "json", "formatversion": "2", "prop": "revisions", "titles": title,
                "rvprop": "ids|timestamp|content", "rvslots": "main", "rvlimit": 1, "rvdir": "older", "rvstart": ts})
    pages = data.get("query", {}).get("pages", [])
    if not pages or pages[0].get("missing") or not pages[0].get("revisions"):
        return None
    rev = pages[0]["revisions"][0]
    return rev["revid"], rev["timestamp"], rev["slots"]["main"]["content"]


def fetch_snapshots(title: str, dates: list[str], get=http_get, sleep: float = 0.0) -> list[Revision]:
    """One cleaned revision per date; consecutive identical revisions are collapsed."""
    out: list[Revision] = []
    for ts in dates:
        got = fetch_revision_at(title, ts, get)
        if sleep:
            time.sleep(sleep)
        if got is None:
            continue
        revid, rts, wikitext = got
        if out and out[-1].revid == revid:
            continue
        out.append(Revision(revid, rts, clean_wikitext(wikitext)))
    return out


def _strip_nested(text: str, open_: str, close: str) -> str:
    """Remove nested {{templates}} / {|tables|} by repeatedly deleting innermost pairs."""
    pat = re.compile(re.escape(open_) + r"(?:(?!" + re.escape(open_) + "|" + re.escape(close) + r").)*" + re.escape(close), re.S)
    prev = None
    while prev != text:
        prev, text = text, pat.sub("", text)
    return text


def clean_wikitext(text: str) -> str:
    """Wikitext -> readable plain text, paragraphs separated by blank lines. Deliberately simple and deterministic."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<ref[^>/]*/>|<ref[^>]*>.*?</ref>", "", text, flags=re.S)
    text = _strip_nested(text, "{{", "}}")
    text = _strip_nested(text, "{|", "|}")
    text = re.sub(r"\[\[(?:File|Image|Category):[^\]]*(?:\[\[[^\]]*\]\][^\]]*)*\]\]", "", text, flags=re.I)
    text = re.sub(r"\[\[[^\]|]*\|([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"\[\[([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"\[https?://\S+ ([^\]]*)\]", r"\1", text)
    text = re.sub(r"\[https?://\S+\]", "", text)
    text = re.sub(r"'{2,5}", "", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"^=+\s*(.*?)\s*=+\s*$", "", text, flags=re.M)      # headings are dropped, not passages
    text = re.sub(r"^[*#:;]+\s*", "", text, flags=re.M)
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def split_passages(text: str, min_words: int = 20, max_words: int = 110) -> list[str]:
    """Paragraphs, long ones cut at sentence boundaries; passages under `min_words` are dropped."""
    out: list[str] = []
    for para in re.split(r"\n\s*\n", text):
        para = " ".join(para.split())
        words = para.split()
        if len(words) <= max_words:
            if len(words) >= min_words:
                out.append(para)
            continue
        cur: list[str] = []
        for sent in re.split(r"(?<=[.!?])\s+", para):
            if cur and len(" ".join(cur + [sent]).split()) > max_words:
                chunk = " ".join(cur)
                if len(chunk.split()) >= min_words:
                    out.append(chunk)
                cur = []
            cur.append(sent)
        chunk = " ".join(cur)
        if len(chunk.split()) >= min_words:
            out.append(chunk)
    return out

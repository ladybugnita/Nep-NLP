"""A polite, config-driven collector for APPROVED public sources (RSS/Atom feeds).

Rules it enforces (see docs/DATA_COLLECTION.md):
* identifies itself: the User-Agent must contain a contact (URL or e-mail);
* respects robots.txt for every URL it fetches;
* rate-limits per host (default: at most one request every 2 s);
* anonymizes text (e-mails, URLs, handles, phone numbers) before storing;
* stores provenance: source name, URL, fetch timestamp.

Feeds only (no HTML scraping): feeds are published for machine consumption. Which sources
are allowed is a HUMAN decision — the default config has none (TODO(human)).

    python -m datatools.collect --config datatools/sources.json --out data/raw/collected.jsonl
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .anonymize import anonymize

Fetch = Callable[[str, str], bytes]   # (url, user_agent) -> body


def http_fetch(url: str, user_agent: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


@dataclass
class PoliteCollector:
    user_agent: str
    min_interval_s: float = 2.0
    fetch: Fetch = http_fetch
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.monotonic
    _last: dict = field(default_factory=dict)
    _robots: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not any(t in self.user_agent for t in ("http", "@")):
            raise ValueError("User-Agent must include a contact URL or e-mail")

    def allowed(self, url: str) -> bool:
        parts = urllib.parse.urlsplit(url)
        root = f"{parts.scheme}://{parts.netloc}"
        if root not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                self._wait(parts.netloc)
                rp.parse(self.fetch(root + "/robots.txt", self.user_agent).decode("utf-8", "replace").splitlines())
            except Exception:
                rp.parse([])  # no robots.txt reachable -> treated as allow-all (standard behaviour)
            self._robots[root] = rp
        return self._robots[root].can_fetch(self.user_agent, url)

    def _wait(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            gap = self.clock() - last
            if gap < self.min_interval_s:
                self.sleep(self.min_interval_s - gap)
        self._last[host] = self.clock()

    def get(self, url: str) -> bytes | None:
        if not self.allowed(url):
            return None
        self._wait(urllib.parse.urlsplit(url).netloc)
        return self.fetch(url, self.user_agent)


def parse_feed(xml_bytes: bytes) -> list[dict]:
    """Items from RSS 2.0 or Atom: title, summary text, link."""
    root = ET.fromstring(xml_bytes)
    out = []
    for item in root.iter():
        tag = item.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue
        get = {c.tag.split("}")[-1]: c for c in item}
        title = (get["title"].text or "") if "title" in get else ""
        # NB: an Element without children is falsy, so never chain elements with `or`.
        body_el = next((get[k] for k in ("description", "summary", "content") if k in get), None)
        body = "".join(body_el.itertext()) if body_el is not None else ""
        link_el = get.get("link")
        link = (link_el.get("href") or link_el.text or "") if link_el is not None else ""
        out.append({"title": title.strip(), "text": body.strip(), "link": link.strip()})
    return out


def collect(config: dict, collector: PoliteCollector | None = None) -> list[dict]:
    c = collector or PoliteCollector(config["user_agent"], config.get("min_interval_s", 2.0))
    records = []
    for src in config.get("sources", []):
        if not src.get("approved"):
            continue  # a human must mark each source approved (ToS + robots checked)
        body = c.get(src["feed_url"])
        if body is None:
            records.append({"source": src["name"], "skipped": "disallowed by robots.txt"})
            continue
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for it in parse_feed(body):
            text, removed = anonymize(" ".join(x for x in (it["title"], it["text"]) if x))
            records.append({"source": src["name"], "url": it["link"], "fetched_at": now,
                            "text": text, "anonymized": removed})
    return records


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config", type=Path, default=Path(__file__).with_name("sources.json"))
    ap.add_argument("--out", type=Path, required=True, help="JSONL output (keep under data/raw/, git-ignored)")
    args = ap.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    if not any(s.get("approved") for s in config.get("sources", [])):
        print("No approved sources in the config — see TODO(human) in datatools/sources.json.")
        return 1
    records = collect(config)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("a", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"wrote {len(records)} record(s) to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

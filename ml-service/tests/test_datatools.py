"""Tests for datatools: kappa, dedup, splits, anonymize, collector. No network.

Run:  pytest tests/test_datatools.py
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from datatools.anonymize import anonymize  # noqa: E402
from datatools.collect import PoliteCollector, collect, parse_feed  # noqa: E402
from datatools.dedup import canonical, dedup_report, find_duplicates, jaccard, shingles  # noqa: E402
from datatools.kappa import agreement, bootstrap_ci, cohen_kappa, confusion  # noqa: E402
from datatools.splits import group_split  # noqa: E402


# ------------------------------------------------------------------------ kappa
def test_kappa_matches_sklearn_on_random_labels():
    from sklearn.metrics import cohen_kappa_score
    rng = random.Random(0)
    labels = ["pos", "neg", "neu"]
    for _ in range(20):
        a = [rng.choice(labels) for _ in range(60)]
        b = [x if rng.random() < 0.7 else rng.choice(labels) for x in a]
        assert abs(cohen_kappa(a, b) - cohen_kappa_score(a, b)) < 1e-12


def test_kappa_edge_cases():
    assert cohen_kappa(["a", "b", "a"], ["a", "b", "a"]) == 1.0
    assert cohen_kappa(["a"] * 5, ["a"] * 5) == 1.0          # single shared label
    assert cohen_kappa(["a", "b"], ["b", "a"]) < 0            # systematic disagreement


def test_bootstrap_ci_brackets_the_estimate_and_is_deterministic():
    rng = random.Random(1)
    a = [rng.choice("xyz") for _ in range(80)]
    b = [x if rng.random() < 0.8 else rng.choice("xyz") for x in a]
    k = cohen_kappa(a, b)
    lo, hi = bootstrap_ci(a, b, n_boot=500)
    assert lo <= k <= hi and (lo, hi) == bootstrap_ci(a, b, n_boot=500)


def test_agreement_withholds_kappa_for_tiny_samples():
    assert agreement(["a", "b"], ["a", "a"]).kappa is None
    assert confusion(["a", "b"], ["a", "a"]) == {"a": {"a": 1, "b": 0}, "b": {"a": 1, "b": 0}}


# ------------------------------------------------------------------------ dedup
def test_canonical_and_shingles():
    assert canonical("  नमस्ते,\u200d  World!! ") == "नमस्ते world"
    assert jaccard(shingles("abcdefg"), shingles("abcdefg")) == 1.0


def test_exact_and_near_duplicates_cluster_together():
    texts = [
        "यो चलचित्र साह्रै राम्रो र मनोरञ्जक लाग्यो।",
        "यो चलचित्र साह्रै राम्रो र मनोरञ्जक लाग्यो ।",        # punctuation only -> exact
        "आज यो चलचित्र साह्रै राम्रो र मनोरञ्जक लाग्यो।",       # template prefix -> near
        "सेवा एकदमै ढिलो र नराम्रो थियो।",                     # different
    ]
    ids = find_duplicates(texts)
    assert ids[0] == ids[1] == ids[2] != ids[3]
    rep = dedup_report(texts)
    assert rep["unique_after_dedup"] == 2 and rep["largest_cluster"] == 3


def test_threshold_is_enforced_exactly():
    a, b = "abcdefghijklmnopqrstuvwxyz", "abcdefghijklmXXXXXXXXXXXXX"
    assert jaccard(shingles(a), shingles(b)) < 0.8
    ids = find_duplicates([a, b])
    assert ids[0] != ids[1]


# ------------------------------------------------------------------------ splits
def test_group_split_is_stratified_group_safe_and_deterministic():
    rows = []
    for i in range(300):
        rows.append({"id": i, "label": ["pos", "neg", "neu"][i % 3],
                     "script": "rom" if i % 10 == 0 else "dev", "group": i // 3 if i < 60 else i})
    strat = lambda r: (r["label"], r["script"])  # noqa: E731
    s1 = group_split(rows, group=lambda r: r["group"], stratum=strat)
    s2 = group_split(rows, group=lambda r: r["group"], stratum=strat)
    assert s1 == s2
    # every group entirely inside one split
    by_group = {}
    for r, s in zip(rows, s1):
        by_group.setdefault(r["group"], set()).add(s)
    assert all(len(v) == 1 for v in by_group.values())
    # roughly 80/10/10 overall
    counts = {k: s1.count(k) for k in ("train", "dev", "test")}
    assert 225 <= counts["train"] <= 255 and 20 <= counts["test"] <= 40


# --------------------------------------------------------------------- anonymize
def test_anonymize_removes_contacts_and_reports_counts():
    text = ("मलाई 9841-234567 मा फोन गर्नुस्, वा +977 9812345678, ०१-४४१२३४५ | "
            "mail a.b@example.com, @ram_bahadur, https://x.y/z")
    out, counts = anonymize(text)
    for secret in ["9841", "9812345678", "४४१२३४५", "a.b@example.com", "ram_bahadur", "https://"]:
        assert secret not in out, secret
    assert counts == {"email": 1, "url": 1, "handle": 1, "phone": 3}
    assert anonymize("सन् २०२४ मा १२ जना आए")[1] == {}   # years / small numbers untouched


# ---------------------------------------------------------------------- collector
FEED = b"""<?xml version="1.0"?><rss><channel>
<item><title>Nepal wins</title><description>Call 9841234567 now</description><link>https://ex.org/a</link></item>
<item><title>Second</title><description>ok</description><link>https://ex.org/b</link></item>
</channel></rss>"""


class FakeNet:
    def __init__(self, robots=b"User-agent: *\nDisallow: /private\n"):
        self.robots, self.calls = robots, []

    def __call__(self, url, ua):
        self.calls.append(url)
        return self.robots if url.endswith("/robots.txt") else FEED


def make(net, sleeps):
    t = [0.0]
    return PoliteCollector("NepNLP-test (+mailto:me@example.com)", 2.0, fetch=net,
                           sleep=lambda s: (sleeps.append(s), t.__setitem__(0, t[0] + s)),
                           clock=lambda: t[0])


def test_collector_requires_contact_in_user_agent():
    try:
        PoliteCollector("anonymous-bot")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_collector_respects_robots_and_rate_limits():
    net, sleeps = FakeNet(), []
    c = make(net, sleeps)
    assert c.get("https://ex.org/private/feed") is None
    assert c.get("https://ex.org/feed") == FEED
    assert net.calls.count("https://ex.org/robots.txt") == 1       # cached per host
    assert sleeps and all(abs(s - 2.0) < 1e-9 for s in sleeps)      # waited between requests


def test_parse_feed_and_collect_only_approved_sources_with_anonymization():
    items = parse_feed(FEED)
    assert [i["link"] for i in items] == ["https://ex.org/a", "https://ex.org/b"]
    cfg = {"user_agent": "x (+mailto:me@example.com)", "sources": [
        {"name": "ok", "feed_url": "https://ex.org/feed", "approved": True},
        {"name": "not-approved", "feed_url": "https://ex.org/feed", "approved": False}]}
    recs = collect(cfg, make(FakeNet(), []))
    assert {r["source"] for r in recs} == {"ok"} and len(recs) == 2
    assert "9841234567" not in recs[0]["text"] and recs[0]["anonymized"] == {"phone": 1}
    assert recs[0]["url"] == "https://ex.org/a" and recs[0]["fetched_at"]

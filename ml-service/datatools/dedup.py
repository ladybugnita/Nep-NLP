"""Exact and near-duplicate detection (MinHash + LSH over character shingles).

Near-duplicates matter twice: they inflate a dataset's apparent size, and when copies land
in both train and test they inflate test scores (leakage). ``splits.group_split`` keeps
each duplicate cluster inside a single split.

Deterministic: hash functions are derived from a fixed seed.
"""

from __future__ import annotations

import hashlib
import random
import re
import unicodedata
from collections import defaultdict

_PRIME = (1 << 61) - 1
_NON_WORD = re.compile(r"[^\wऀ-ॿ]+")


def canonical(text: str) -> str:
    """Comparison form: NFC, zero-width chars removed, lower-cased, punctuation → space."""
    t = unicodedata.normalize("NFC", text)
    t = re.sub("[\u200b\u200c\u200d\ufeff\u00ad]", "", t).lower()
    return " ".join(_NON_WORD.sub(" ", t).split())


def shingles(text: str, k: int = 5) -> set[str]:
    t = canonical(text)
    if len(t) <= k:
        return {t} if t else set()
    return {t[i:i + k] for i in range(len(t) - k + 1)}


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def _h(s: str) -> int:
    return int.from_bytes(hashlib.blake2b(s.encode("utf-8"), digest_size=8).digest(), "big")


class MinHasher:
    def __init__(self, num_perm: int = 128, seed: int = 13) -> None:
        rng = random.Random(seed)
        self.params = [(rng.randrange(1, _PRIME), rng.randrange(0, _PRIME)) for _ in range(num_perm)]

    def signature(self, sh: set[str]) -> tuple[int, ...]:
        hashes = [_h(s) for s in sh] or [0]
        return tuple(min((a * x + b) % _PRIME for x in hashes) for a, b in self.params)


def find_duplicates(texts: list[str], threshold: float = 0.8, k: int = 5,
                    num_perm: int = 128, bands: int = 32) -> list[int]:
    """Cluster id per text: equal ids = exact or near duplicates (Jaccard ≥ threshold).

    LSH proposes candidate pairs; each is verified with the exact Jaccard similarity, so
    the threshold is enforced exactly (LSH only affects recall, not precision).
    """
    n = len(texts)
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[max(ri, rj)] = min(ri, rj)

    # exact duplicates on the canonical form
    seen: dict[str, int] = {}
    for i, t in enumerate(texts):
        c = canonical(t)
        if c in seen:
            union(i, seen[c])
        else:
            seen[c] = i

    sh = [shingles(t, k) for t in texts]
    mh = MinHasher(num_perm)
    rows = num_perm // bands
    buckets: dict[tuple, list[int]] = defaultdict(list)
    for i, s in enumerate(sh):
        sig = mh.signature(s)
        for b in range(bands):
            buckets[(b, sig[b * rows:(b + 1) * rows])].append(i)
    checked = set()
    for members in buckets.values():
        for x in range(len(members)):
            for y in range(x + 1, len(members)):
                i, j = members[x], members[y]
                if (i, j) in checked or find(i) == find(j):
                    continue
                checked.add((i, j))
                if jaccard(sh[i], sh[j]) >= threshold:
                    union(i, j)
    return [find(i) for i in range(n)]


def dedup_report(texts: list[str], **kw) -> dict:
    ids = find_duplicates(texts, **kw)
    sizes = defaultdict(int)
    for c in ids:
        sizes[c] += 1
    clusters = [c for c, s in sizes.items() if s > 1]
    return {"n": len(texts), "unique_after_dedup": len(sizes),
            "duplicate_clusters": len(clusters),
            "rows_in_duplicate_clusters": sum(sizes[c] for c in clusters),
            "largest_cluster": max(sizes.values()) if sizes else 0}


__all__ = ["canonical", "shingles", "jaccard", "MinHasher", "find_duplicates", "dedup_report"]

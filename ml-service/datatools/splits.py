"""Stratified, group-aware train/dev/test splits (deterministic).

* **Stratified** by a key (default: label + script) so every split has the same mix —
  important when Romanized examples are rare.
* **Group-aware**: all rows of a group (e.g. a near-duplicate cluster from ``dedup``) go to
  the same split, so a test sentence never has a near-copy in train.
"""

from __future__ import annotations

import random
from collections import defaultdict
from typing import Callable, Hashable, Sequence

SPLITS = ("train", "dev", "test")


def group_split(rows: Sequence[dict], *, group: Callable[[dict], Hashable],
                stratum: Callable[[dict], Hashable], ratios=(0.8, 0.1, 0.1),
                seed: int = 42) -> list[str]:
    """Return the split name for each row."""
    if abs(sum(ratios) - 1.0) > 1e-9:
        raise ValueError("ratios must sum to 1")
    groups: dict[Hashable, list[int]] = defaultdict(list)
    for i, r in enumerate(rows):
        groups[group(r)].append(i)

    # A group's stratum = the stratum of its first row (duplicates share a label in practice).
    by_stratum: dict[Hashable, list[Hashable]] = defaultdict(list)
    for g, idx in groups.items():
        by_stratum[stratum(rows[idx[0]])].append(g)

    rng = random.Random(seed)
    out = [""] * len(rows)
    for s in sorted(by_stratum, key=repr):
        gs = sorted(by_stratum[s], key=repr)
        rng.shuffle(gs)
        total = sum(len(groups[g]) for g in gs)
        filled = [0, 0, 0]
        for g in sorted(gs, key=lambda g: -len(groups[g])):  # big groups first, then fill
            deficits = [ratios[k] * total - filled[k] for k in range(3)]
            k = max(range(3), key=lambda k: (deficits[k], -k))
            filled[k] += len(groups[g])
            for i in groups[g]:
                out[i] = SPLITS[k]
    return out


__all__ = ["group_split", "SPLITS"]

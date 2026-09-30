"""Inter-annotator agreement: Cohen's kappa with a bootstrap confidence interval.

    kappa = (p_o - p_e) / (1 - p_e)

p_o = observed agreement, p_e = agreement expected by chance from each annotator's own
label distribution. Reported per slice (e.g. per script type), because agreement on
Romanized / code-mixed text may well be lower than on Devanagari — itself a finding.
"""

from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass


def cohen_kappa(a: list[str], b: list[str]) -> float:
    if len(a) != len(b):
        raise ValueError("annotator label lists differ in length")
    n = len(a)
    if n == 0:
        raise ValueError("no items")
    p_o = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    p_e = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    if p_e == 1.0:  # both annotators used one identical label for everything
        return 1.0 if p_o == 1.0 else 0.0
    return (p_o - p_e) / (1 - p_e)


def bootstrap_ci(a: list[str], b: list[str], n_boot: int = 2000, seed: int = 42,
                 alpha: float = 0.05) -> tuple[float, float]:
    """Percentile bootstrap CI over items (resampled with replacement)."""
    rng = random.Random(seed)
    n = len(a)
    stats = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        stats.append(cohen_kappa([a[i] for i in idx], [b[i] for i in idx]))
    stats.sort()
    lo = stats[int((alpha / 2) * (n_boot - 1))]
    hi = stats[int((1 - alpha / 2) * (n_boot - 1))]
    return lo, hi


def confusion(a: list[str], b: list[str]) -> dict[str, dict[str, int]]:
    labels = sorted(set(a) | set(b))
    m = {x: {y: 0 for y in labels} for x in labels}
    for x, y in zip(a, b):
        m[x][y] += 1
    return m


def interpret(k: float) -> str:
    """Bands used in docs/DATA_COLLECTION.md (a rule of thumb, not a statistical test)."""
    if k > 0.8:
        return "excellent"
    if k >= 0.6:
        return "good"
    return "low — revise guidelines"


@dataclass
class Agreement:
    n: int
    observed: float
    kappa: float | None
    ci95: tuple[float, float] | None

    def to_dict(self) -> dict:
        return {"n": self.n, "observed_agreement": round(self.observed, 4),
                "kappa": None if self.kappa is None else round(self.kappa, 4),
                "kappa_ci95": None if self.ci95 is None else [round(x, 4) for x in self.ci95],
                "interpretation": None if self.kappa is None else interpret(self.kappa)}


def agreement(a: list[str], b: list[str], min_n: int = 10, n_boot: int = 2000) -> Agreement:
    """Kappa + CI; kappa is withheld (None) below ``min_n`` items — too few to mean anything."""
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n if n else 0.0
    if n < min_n:
        return Agreement(n, observed, None, None)
    return Agreement(n, observed, cohen_kappa(a, b), bootstrap_ci(a, b, n_boot=n_boot))


__all__ = ["cohen_kappa", "bootstrap_ci", "confusion", "interpret", "agreement", "Agreement"]

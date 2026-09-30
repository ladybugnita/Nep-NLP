"""Classification metrics and paired significance tests (standard library only).

* accuracy, per-class precision/recall/F1, macro-F1
* ECE — expected calibration error of the top-class probability (equal-width bins)
* percentile bootstrap CI over items
* McNemar's exact test for two classifiers on the same items (paired correctness)
* Holm–Bonferroni step-down correction for multiple comparisons
"""

from __future__ import annotations

import math
import random
from typing import Callable, Sequence


def accuracy(y: Sequence[str], p: Sequence[str]) -> float:
    return sum(a == b for a, b in zip(y, p)) / len(y) if y else 0.0


def per_class(y: Sequence[str], p: Sequence[str], labels: Sequence[str] | None = None) -> dict:
    labels = list(labels) if labels is not None else sorted(set(y) | set(p))
    out = {}
    for c in labels:
        tp = sum(a == c and b == c for a, b in zip(y, p))
        fp = sum(a != c and b == c for a, b in zip(y, p))
        fn = sum(a == c and b != c for a, b in zip(y, p))
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        out[c] = {"precision": prec, "recall": rec, "f1": f1, "support": tp + fn}
    return out


def macro_f1(y: Sequence[str], p: Sequence[str], labels: Sequence[str] | None = None) -> float:
    """Mean F1 over the gold labels present (classes absent from gold are not averaged)."""
    labels = labels if labels is not None else sorted(set(y))
    pc = per_class(y, p, labels)
    return sum(pc[c]["f1"] for c in labels) / len(labels) if labels else 0.0


def ece(y: Sequence[str], probs: Sequence[dict[str, float]], bins: int = 15) -> float:
    conf, correct = [], []
    for gold, pr in zip(y, probs):
        label = max(pr, key=pr.get)
        conf.append(pr[label])
        correct.append(label == gold)
    n, total = len(conf), 0.0
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, c in enumerate(conf) if (lo < c <= hi) or (b == 0 and c == 0)]
        if idx:
            acc = sum(correct[i] for i in idx) / len(idx)
            avg = sum(conf[i] for i in idx) / len(idx)
            total += len(idx) / n * abs(acc - avg)
    return total


def bootstrap_ci(metric: Callable[[list, list], float], y: Sequence, p: Sequence,
                 n_boot: int = 1000, seed: int = 0, alpha: float = 0.05) -> tuple[float, float]:
    rng = random.Random(seed)
    n = len(y)
    vals = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        vals.append(metric([y[i] for i in idx], [p[i] for i in idx]))
    vals.sort()
    return vals[int(alpha / 2 * (n_boot - 1))], vals[int((1 - alpha / 2) * (n_boot - 1))]


def mcnemar_exact(correct_a: Sequence[bool], correct_b: Sequence[bool]) -> dict:
    """Two-sided exact McNemar test on discordant pairs (b = A right/B wrong, c = reverse)."""
    b = sum(x and not y for x, y in zip(correct_a, correct_b))
    c = sum(y and not x for x, y in zip(correct_a, correct_b))
    n = b + c
    if n == 0:
        return {"b": b, "c": c, "p": 1.0}
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return {"b": b, "c": c, "p": min(1.0, 2 * tail)}


def holm(pvalues: Sequence[float]) -> list[float]:
    """Holm–Bonferroni adjusted p-values (same order as input)."""
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    adjusted = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


__all__ = ["accuracy", "per_class", "macro_f1", "ece", "bootstrap_ci", "mcnemar_exact", "holm"]

"""String-level quality metrics for conversion / transliteration gold sets."""

from __future__ import annotations

import unicodedata


def edit_distance(a: str, b: str) -> int:
    """Levenshtein distance over Unicode code points."""
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s.strip())


def cer(predictions: list[str], references: list[str]) -> float:
    """Character error rate = total edits / total reference characters (NFC)."""
    if len(predictions) != len(references):
        raise ValueError("predictions and references differ in length")
    edits = sum(edit_distance(_nfc(p), _nfc(r)) for p, r in zip(predictions, references))
    chars = sum(len(_nfc(r)) for r in references)
    return edits / chars if chars else 0.0


def exact_match(predictions: list[str], references: list[str]) -> float:
    if len(predictions) != len(references):
        raise ValueError("predictions and references differ in length")
    if not references:
        return 0.0
    return sum(_nfc(p) == _nfc(r) for p, r in zip(predictions, references)) / len(references)


def word_accuracy(predictions: list[str], references: list[str]) -> float:
    """Share of reference words reproduced exactly at the same position."""
    hit = total = 0
    for p, r in zip(predictions, references):
        pw, rw = _nfc(p).split(), _nfc(r).split()
        total += len(rw)
        hit += sum(1 for a, b in zip(pw, rw) if a == b)
    return hit / total if total else 0.0


__all__ = ["edit_distance", "cer", "exact_match", "word_accuracy"]

"""Bundled-data helpers shared by the detector and the LM builder."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

PKG_DATA = Path(__file__).resolve().parent / "data"


def read_lexicon(path: Path) -> list[str]:
    """Whitespace-separated words, '#' comments; lower-cased, de-duplicated, order kept."""
    words: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        words.extend(w.lower() for w in line.split("#", 1)[0].split())
    return list(dict.fromkeys(words))


def trigrams(word: str) -> list[str]:
    padded = f"^^{word}$"
    return [padded[i - 2 : i + 1] for i in range(2, len(padded))]


@lru_cache(maxsize=1)
def nepali_wordfreq() -> dict[str, int]:
    """Devanagari wordlist (``nepali_words.txt``: word<TAB>frequency-rank score)."""
    freq: dict[str, int] = {}
    for line in (PKG_DATA / "nepali_words.txt").read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if parts and parts[0].strip():
            score = int(parts[1]) if len(parts) > 1 and parts[1].strip().isdigit() else 1
            freq[parts[0].strip()] = max(score, freq.get(parts[0].strip(), 0))
    return freq

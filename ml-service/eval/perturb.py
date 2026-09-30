"""Controlled perturbations of clean Devanagari text (deterministic given an rng).

Each function returns ``(perturbed_text, meta)``; ``meta`` records what was actually done
(e.g. the achieved code-mixing rate), because a target rate can't always be met.

CIRCULARITY WARNING — three perturbations are generated from the same resources that
nepnorm uses to undo them, so recovery on them is an optimistic upper bound:
  * ``spelling``  uses nepnorm's confusion model (data/confusions.tsv)
  * ``preeti``    uses the inverse of nepnorm's Preeti key map
  * ``romanize``  uses nepnorm.romanize, whose output the transliterator was tuned on
Results are flagged accordingly; the natural (human) test subsets are the real test.
"""

from __future__ import annotations

import random
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from nepnorm.legacy import unicode_to_preeti
from nepnorm.romanize import romanize as _romanize
from nepnorm.spell import SUFFIXES, load_confusions

_DEV_WORD = re.compile(r"[ऀ-ॣॱ-ॿ]+")
CIRCULAR = {"spelling", "preeti", "romanize", "code_mix"}


@lru_cache(maxsize=1)
def en_subs() -> dict[str, str]:
    subs = {}
    for line in (Path(__file__).parent / "data" / "en_subs.tsv").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            dev, en = line.split("\t")
            subs[dev.strip()] = en.strip()
    return subs


def _words(text: str) -> list[re.Match]:
    return list(_DEV_WORD.finditer(text))


def _replace_spans(text: str, repl: dict[int, tuple[int, str]]) -> str:
    out, pos = [], 0
    for start in sorted(repl):
        end, new = repl[start]
        out.append(text[pos:start])
        out.append(new)
        pos = end
    out.append(text[pos:])
    return "".join(out)


def clean(text: str, rng: random.Random) -> tuple[str, dict]:
    return text, {}


def unicode_noise(text: str, rng: random.Random, rate: float = 0.3) -> tuple[str, dict]:
    """Invisible / visually identical variants: ZWJ/ZWNJ inserted after halants, ो typed as
    ा+े, NFD, and '|' for the danda. Meaning and appearance unchanged."""
    words = _words(text)
    repl, n = {}, 0
    for m in words:
        if rng.random() >= rate:
            continue
        w = m.group()
        choice = rng.randrange(3)
        if choice == 0 and "्" in w:
            w = w.replace("्", "्" + rng.choice(["\u200d", "\u200c"]), 1)
        elif choice == 1 and ("ो" in w or "ौ" in w):
            w = w.replace("ो", "ा" + "े").replace("ौ", "ा" + "ै")
        else:
            w = unicodedata.normalize("NFD", w) + "\u200b"
        repl[m.start()] = (m.end(), w)
        n += 1
    out = _replace_spans(text, repl).replace("।", "|")
    return out, {"words_changed": n, "words": len(words)}


def preeti(text: str, rng: random.Random) -> tuple[str, dict]:
    out = unicode_to_preeti(text)
    left = sum(1 for c in out if "ऀ" <= c <= "ॿ")   # chars with no Preeti key (e.g. ॉ)
    return out, {"unencodable_chars": left}


def spelling(text: str, rng: random.Random, rate: float = 0.1) -> tuple[str, dict]:
    """Per word with probability ``rate``: one confusion from nepnorm's confusion model."""
    pairs = [(a, b) for (a, b) in load_confusions()]
    words = _words(text)
    repl, n = {}, 0
    for m in words:
        if rng.random() >= rate:
            continue
        w = m.group()
        options = [(a, b, i) for a, b in pairs for i in [w.find(a)] if i >= 0]
        if not options:
            continue
        a, b, i = rng.choice(options)
        repl[m.start()] = (m.end(), w[:i] + b + w[i + len(a):])
        n += 1
    return _replace_spans(text, repl), {"words_changed": n, "words": len(words),
                                        "achieved_rate": n / len(words) if words else 0.0}


def romanize(text: str, rng: random.Random) -> tuple[str, dict]:
    """Chat-style Romanization with sampled spelling variants (chh/ch/x, i/ee, …)."""
    return _romanize(text, "chat", rng), {}


def _english_for(word: str) -> str | None:
    subs = en_subs()
    if word in subs:
        return subs[word]
    for suf in SUFFIXES:
        if word.endswith(suf) and word[: -len(suf)] in subs:
            return f"{subs[word[:-len(suf)]]} {_romanize(suf)}"   # "सरकारले" -> "government le"
    return None


def code_mix(text: str, rng: random.Random, rate: float = 0.25) -> tuple[str, dict]:
    """Romanized Nepali with a share ``rate`` of the words replaced by English equivalents
    (only words with an entry in data/en_subs.tsv can be replaced)."""
    words = _words(text)
    candidates = [m for m in words if _english_for(m.group())]
    k = min(len(candidates), round(rate * len(words)))
    chosen = {m.start() for m in rng.sample(candidates, k)} if k else set()
    repl = {}
    for m in words:
        repl[m.start()] = (m.end(), _english_for(m.group()) if m.start() in chosen
                           else _romanize(m.group(), "chat", rng))
    out = _replace_spans(text, repl)
    out = _romanize(out, "chat", rng)  # remaining punctuation/digits
    return out, {"target_rate": rate, "achieved_rate": k / len(words) if words else 0.0,
                 "english_words": k, "words": len(words)}


PERTURBATIONS = {
    "clean": clean,
    "unicode_noise": unicode_noise,
    "preeti": preeti,
    "spelling": spelling,
    "romanize": romanize,
    "code_mix": code_mix,
}

__all__ = ["PERTURBATIONS", "CIRCULAR", "en_subs"]

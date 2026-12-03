"""Akshara (orthographic syllable) segmentation for Devanagari.

An akshara is the unit a reader sees as one "letter block": a consonant cluster joined by
halants, plus at most one vowel sign, plus nasal/visarga marks — e.g. विद्यालय =
वि | द्या | ल | य, and गर्छन् = ग | र्छ | न्. Editing at this level (change the vowel sign of
an akshara, add/remove a halant between aksharas, swap two aksharas) always yields
well-formed Devanagari, unlike raw code-point edits that can put a vowel sign in the middle
of a cluster.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

CONSONANT = "[क-हक़-य़ॸ-ॿ]"
NUKTA = "़"
HALANT = "्"
MATRA = "[ा-ौॕ-ॗॢॣॎॏ]"
MODIFIER = "[ऀ-ः]"            # inverted candrabindu, candrabindu, anusvara, visarga
INDEPENDENT = "[ऄ-औॠॡॲ-ॷ]"

_AKSHARA_RE = re.compile(
    rf"(?P<cons>(?:{CONSONANT}{NUKTA}?{HALANT})*{CONSONANT}{NUKTA}?)"
    rf"(?P<vowel>{HALANT}(?!{CONSONANT})|{MATRA})?(?P<mods>{MODIFIER}*)"
    rf"|(?P<indep>{INDEPENDENT})(?P<imods>{MODIFIER}*)"
    rf"|(?P<other>.)",
    re.S,
)


@dataclass(frozen=True)
class Akshara:
    base: str        # consonant cluster (with internal halants) or independent vowel
    vowel: str = ""  # vowel sign, a word-final halant, or "" (inherent 'a')
    mods: str = ""   # ं ँ ः
    kind: str = "consonant"   # consonant | vowel | other

    @property
    def text(self) -> str:
        return self.base + self.vowel + self.mods

    def replace(self, **kw) -> "Akshara":
        return Akshara(**{**self.__dict__, **kw})


def segment(word: str) -> list[Akshara]:
    out = []
    for m in _AKSHARA_RE.finditer(word):
        if m.group("cons"):
            out.append(Akshara(m.group("cons"), m.group("vowel") or "", m.group("mods")))
        elif m.group("indep"):
            out.append(Akshara(m.group("indep"), "", m.group("imods"), "vowel"))
        else:
            out.append(Akshara(m.group("other"), kind="other"))
    return out


def join(aksharas: list[Akshara]) -> str:
    return "".join(a.text for a in aksharas)


__all__ = ["Akshara", "segment", "join", "HALANT"]

"""Romanized Nepali -> Devanagari, dictionary-guided and code-mix aware.

Romanized Nepali is ambiguous: ``a`` may be the inherent vowel or ा, ``t`` may be त or ट,
``n`` may be न, ं or ँ, ``i`` may be ि or ी. The pure rule engine
(``translit_rules.transliterate``) always takes the first reading, so ``ramro`` becomes
रम्रो instead of राम्रो.

``SmartTransliterator`` resolves this per word, in order:

1. **Lexicon** — hand-curated overrides for chat shorthand and very common words
   (``k`` -> के, ``xa`` -> छ, ``khana`` -> खाना); ``data/roman_to_dev.tsv``.
2. **Dictionary-guided search** — a beam search over the alternative readings of every
   ambiguous unit, pruned to strings that are prefixes of real Nepali words
   (``data/nepali_words.txt``). The winner is the in-dictionary candidate with the fewest
   deviations from the default reading, then the highest frequency.
3. **Rules** — the plain rule-engine output when nothing is found.

Its "all defaults" path reproduces ``translit_rules.transliterate`` exactly (tested).

Pluggable: anything with ``name`` and ``transliterate_word(word) -> str`` is a
``Transliterator`` — e.g. a learned model (IndicXlit) can be dropped in later without touching
the pipeline. None is bundled: no untested adapters.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

from . import translit_rules as rules
from ._data import PKG_DATA, nepali_wordfreq

HALANT = rules.HALANT

# Alternative readings, tried after the rule engine's default (index 0).
CONSONANT_ALTS: dict[str, tuple[str, ...]] = {
    "ch": ("छ",), "t": ("ट",), "th": ("ठ",), "d": ("ड",), "dh": ("ढ",), "n": ("ण",),
    "sh": ("ष", "स"), "s": ("श", "ष"), "b": ("व",), "v": ("ब", "भ"), "w": ("ब",),
    "x": ("छ",), "z": ("झ",),
}
MATRA_ALTS: dict[str, tuple[str, ...]] = {"a": ("ा",), "i": ("ी",), "u": ("ू",)}
INDEPENDENT_ALTS: dict[str, tuple[str, ...]] = {"a": ("आ",), "i": ("ई",), "u": ("ऊ",)}
NASALS = ("ं", "ँ")  # 'n' after a vowel may be a nasal mark rather than न

# Postpositions / plural typed attached to a noun, tried longest first. Their own table:
# as suffixes "ma" is मा (in) and "ki" is की (of), not the free words म / कि.
SUFFIXES: dict[str, str] = {
    "haru": "हरू", "bata": "बाट", "dekhi": "देखि", "samma": "सम्म", "sanga": "सँग",
    "lai": "लाई", "le": "ले", "ko": "को", "ka": "का", "ki": "की", "ma": "मा", "nai": "नै",
}

_CONS_KEYS = sorted(rules.CONSONANTS, key=len, reverse=True)
_VOWEL_KEYS = sorted(rules.VOWELS_MATRA, key=len, reverse=True)


class Transliterator(Protocol):
    name: str

    def transliterate_word(self, word: str) -> str: ...


class RuleTransliterator:
    """The deterministic rule engine alone (the ablation baseline)."""

    name = "rule"

    def transliterate_word(self, word: str) -> str:
        return rules.transliterate(word)


def _units(word: str) -> list[tuple[str, str]]:
    """Split into ('c', key) consonant, ('v', key) vowel or ('o', char) units, greedily —
    exactly as the rule engine does."""
    out, i, s = [], 0, word.lower()
    while i < len(s):
        for key in _CONS_KEYS:
            if s.startswith(key, i):
                out.append(("c", key))
                i += len(key)
                break
        else:
            for key in _VOWEL_KEYS:
                if s.startswith(key, i):
                    out.append(("v", key))
                    i += len(key)
                    break
            else:
                out.append(("o", word[i]))
                i += 1
    return out


@dataclass(frozen=True)
class _State:
    out: str
    pending: bool   # a consonant is waiting for a vowel or a cluster
    dev: int        # number of non-default choices made


def _expand(st: _State, kind: str, key: str) -> list[_State]:
    if kind == "o":
        return [_State(st.out + key, False, st.dev)]
    if kind == "c":
        opts = (rules.CONSONANTS[key],) + CONSONANT_ALTS.get(key, ())
        # After a pending consonant the default is a cluster (halant); the alternative is
        # that the typist omitted the inherent 'a' ("sarkar" for सरकार, not सर्कर).
        links = ((HALANT, 0), ("", 1)) if st.pending else (("", 0),)
        nxt = [_State(st.out + link + c, True, st.dev + extra + (i > 0))
               for link, extra in links for i, c in enumerate(opts)]
        if key == "n" and not st.pending:
            nxt += [_State(st.out + m, False, st.dev + 1) for m in NASALS]
        return nxt
    if st.pending:
        opts = (rules.VOWELS_MATRA[key],) + MATRA_ALTS.get(key, ())
    else:
        opts = (rules.VOWELS_INDEPENDENT[key],) + INDEPENDENT_ALTS.get(key, ())
    return [_State(st.out + v, False, st.dev + (i > 0)) for i, v in enumerate(opts)]


@lru_cache(maxsize=1)
def _prefixes() -> frozenset[str]:
    return frozenset(w[:i] for w in nepali_wordfreq() for i in range(1, len(w) + 1))


@lru_cache(maxsize=1)
def load_lexicon() -> dict[str, str]:
    lex: dict[str, str] = {}
    for line in (PKG_DATA / "roman_to_dev.tsv").read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].rstrip()
        if line.strip():
            roman, dev = line.split("\t")
            lex[roman.strip().lower()] = dev.strip()
    return lex


class SmartTransliterator:
    def __init__(self, *, use_lexicon: bool = True, use_dictionary: bool = True,
                 beam: int = 64, max_deviations: int = 4) -> None:
        self.use_lexicon = use_lexicon
        self.use_dictionary = use_dictionary
        self.beam = beam
        self.max_deviations = max_deviations
        parts = ["rule"] + (["lexicon"] if use_lexicon else []) + (["dictionary"] if use_dictionary else [])
        self.name = "+".join(parts)

    def transliterate_word(self, word: str) -> str:
        return self.explain(word)[0]

    def explain(self, word: str) -> tuple[str, str]:
        """Return (devanagari, source); source is 'lexicon', 'dictionary', 'suffix' or 'rule'."""
        found = self._lookup(word)
        if found:
            return found
        if self.use_lexicon or self.use_dictionary:
            split = self._split_suffix(word.lower())
            if split:
                return split, "suffix"
        return rules.transliterate(word), "rule"

    def _lookup(self, word: str) -> tuple[str, str] | None:
        if self.use_lexicon:
            hit = load_lexicon().get(word.lower())
            if hit:
                return hit, "lexicon"
        if self.use_dictionary:
            best = self._search(word)
            if best is not None:
                return best, "dictionary"
        return None

    def _split_suffix(self, word: str, depth: int = 0) -> str | None:
        """stem + postposition, e.g. nepal+ko -> नेपालको, gaun+ma -> गाउँमा (max 2 suffixes)."""
        for suf in sorted(SUFFIXES, key=len, reverse=True):
            stem = word[: -len(suf)]
            if not word.endswith(suf) or len(stem) < 2:
                continue
            head = self._lookup(stem)
            if head is None and depth < 1:
                inner = self._split_suffix(stem, depth + 1)
                head = (inner, "suffix") if inner else None
            if head:
                return head[0] + SUFFIXES[suf]
        return None

    def _search(self, word: str) -> str | None:
        prefixes, freq = _prefixes(), nepali_wordfreq()
        beam = [_State("", False, 0)]
        for kind, key in _units(word):
            nxt: dict[tuple[str, bool], _State] = {}
            for st in beam:
                for cand in _expand(st, kind, key):
                    if cand.dev > self.max_deviations or cand.out not in prefixes:
                        continue
                    k = (cand.out, cand.pending)
                    if k not in nxt or cand.dev < nxt[k].dev:
                        nxt[k] = cand
            beam = sorted(nxt.values(), key=lambda s: s.dev)[: self.beam]
            if not beam:
                return None
        finals = []
        for st in beam:
            finals.append(st)
            if st.pending:                   # word-final consonant may take an explicit halant
                finals.append(_State(st.out + HALANT, False, st.dev + 1))
        found = [s for s in finals if s.out in freq]
        if not found:
            return None
        return min(found, key=lambda s: (s.dev, -freq[s.out])).out


# Words whose reading depends on the previous word. A standalone "ma" right after another
# word is almost always the postposition मा ("sansad ma" = संसदमा), not the pronoun म
# ("I") — unless that previous word is a conjunction/particle ("ra ma" = र म).
_MA_PRONOUN_AFTER = {"ra", "ani", "tara", "ki", "ta", "ni", "pani", "ra,", "hoina", "haina"}
CONTEXT_RULES = {"ma": "मा", "maa": "मा"}


def contextual_override(prev_word: str | None, word: str) -> str | None:
    """Devanagari for ``word`` given the previous word, or None if context does not decide."""
    w = word.lower()
    if w in CONTEXT_RULES and prev_word and prev_word.lower() not in _MA_PRONOUN_AFTER:
        return CONTEXT_RULES[w]
    return None


@lru_cache(maxsize=1)
def default_transliterator() -> SmartTransliterator:
    return SmartTransliterator()


def transliterate(text: str) -> str:
    """Transliterate every Latin word in ``text`` (no script detection — see the pipeline's
    ``TransliterateStep`` for the code-mix-aware version)."""
    from .detect import _TOKEN_RE  # tokenizer shared with detection

    t = default_transliterator()
    return "".join(t.transliterate_word(m.group()) if m.lastgroup == "lat" else m.group()
                   for m in _TOKEN_RE.finditer(text))


__all__ = ["Transliterator", "RuleTransliterator", "SmartTransliterator",
           "default_transliterator", "load_lexicon", "transliterate"]

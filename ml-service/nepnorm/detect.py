"""Token-level script detection: Devanagari / Romanized Nepali / English / other.

Devanagari and "other" (digits, punctuation, emoji, whitespace) are decided by Unicode
range. The hard case is a Latin-letter word: is ``ramro`` Nepali or English? Each Latin
word gets a log-odds score (positive = Romanized Nepali) from four signals:

1. **Lexicons** — hand-curated high-frequency word lists. A word in exactly one list gets a
   strong push; a word in both (``man``, ``u``) is ambiguous and gets none.
2. **Character-trigram language models** — mean per-character log-likelihood ratio between
   a Romanized-Nepali model and an English model (see ``lm_build.py``). This generalizes
   to words in neither lexicon (``bhannubhayo`` vs ``installation``).
3. **Morphology cues** — Nepali verb/postposition endings (-chha, -eko, -haru…) vs English
   ones (-tion, -ing, -ness…), and all-caps acronyms (``USA``, ``AI``) as English.
4. **Context** — Latin neighbours' scores are blended in, and when a sentence is mostly
   Devanagari its Latin words lean English (people rarely mix Devanagari with Romanized
   Nepali, but "मलाई yo phone" -> English loanword is common).

The weights are set by hand; they have NOT been fitted or evaluated on labelled data yet.
Accuracy must be measured on a human-labelled token gold set before any claim is made
(TODO(human), evaluated in Step 9).
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from ._data import PKG_DATA, read_lexicon, trigrams
from .structs import Detection, Script, Token

_TOKEN_RE = re.compile(
    r"(?P<dev>[ऀ-ॣॱ-ॿ\u200c\u200d]+)"
    r"|(?P<lat>[A-Za-z]+(?:['’][A-Za-z]+)*)"
    r"|(?P<num>[0-9०-९]+(?:[.,:][0-9०-९]+)*)"
    r"|(?P<ws>\s+)"
    r"|(?P<other>.)",
    re.S,
)

NEPALI_SUFFIXES = ("chha", "chhu", "chhau", "chhan", "xa", "xu", "xau", "xan", "eko", "yeko",
                   "daina", "dina", "dai", "haru", "lai", "laai", "nus", "yo", "era", "nu")
ENGLISH_SUFFIXES = ("tion", "sion", "ing", "ness", "ment", "able", "ible", "ity", "ous",
                    "ful", "less", "ly", "ght", "ed", "er", "est", "ship", "ism", "ist")


class CharTrigramLM:
    """Interpolated char-trigram model over ^^word$ (Jelinek–Mercer, fixed lambdas)."""

    def __init__(self, tri_counts: dict[str, int], lambdas=(0.6, 0.3, 0.1)) -> None:
        self.l3, self.l2, self.l1 = lambdas
        self.tri = tri_counts
        self.ctx2: Counter = Counter()
        self.bi: Counter = Counter()
        self.ctx1: Counter = Counter()
        self.uni: Counter = Counter()
        for t, c in tri_counts.items():
            self.ctx2[t[:2]] += c
            self.bi[t[1:]] += c
            self.ctx1[t[1]] += c
            self.uni[t[2]] += c
        self.total = sum(self.uni.values())
        self.vocab = len(self.uni) + 1

    def avg_logprob(self, word: str) -> float:
        grams = trigrams(word.lower())
        lp = 0.0
        for g in grams:
            ab, b, bc, c = g[:2], g[1], g[1:], g[2]
            p3 = self.tri.get(g, 0) / self.ctx2[ab] if self.ctx2[ab] else 0.0
            p2 = self.bi[bc] / self.ctx1[b] if self.ctx1[b] else 0.0
            p1 = (self.uni[c] + 1) / (self.total + self.vocab)
            lp += math.log(self.l3 * p3 + self.l2 * p2 + self.l1 * p1)
        return lp / len(grams)


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


class ScriptDetector:
    def __init__(
        self,
        nepali_lexicon: set[str],
        english_lexicon: set[str],
        nepali_lm: CharTrigramLM,
        english_lm: CharTrigramLM,
        *,
        lexicon_weight: float = 2.5,
        lm_weight: float = 1.5,
        suffix_weight: float = 0.75,
        acronym_score: float = -3.0,
        context_weight: float = 0.35,
        devanagari_bias: float = 1.0,
    ) -> None:
        self.ne_lex = nepali_lexicon
        self.en_lex = english_lexicon
        self.ne_lm = nepali_lm
        self.en_lm = english_lm
        self.lexicon_weight = lexicon_weight
        self.lm_weight = lm_weight
        self.suffix_weight = suffix_weight
        self.acronym_score = acronym_score
        self.context_weight = context_weight
        self.devanagari_bias = devanagari_bias

    @classmethod
    def from_dir(cls, data_dir: Path) -> "ScriptDetector":
        lm = json.loads((data_dir / "detector_lm.json").read_text(encoding="utf-8"))
        return cls(
            set(read_lexicon(data_dir / "roman_nepali.txt")),
            set(read_lexicon(data_dir / "english_common.txt")),
            CharTrigramLM(lm["roman_nepali"]),
            CharTrigramLM(lm["english"]),
        )

    # ------------------------------------------------------------------ scoring
    def score_latin(self, word: str) -> tuple[float, dict]:
        """Log-odds that a Latin word is Romanized Nepali (>0) rather than English (<0)."""
        if len(word) >= 2 and word.isupper():
            return self.acronym_score, {"acronym": True}
        w = word.lower().replace("’", "'")
        in_ne, in_en = w in self.ne_lex, w in self.en_lex
        lex = self.lexicon_weight * ((in_ne and not in_en) - (in_en and not in_ne))
        letters = "".join(c for c in w if c.isalpha())
        lm = self.lm_weight * (self.ne_lm.avg_logprob(letters) - self.en_lm.avg_logprob(letters))
        suf = 0.0
        if len(w) > 3:
            suf = self.suffix_weight * (
                any(w.endswith(s) for s in NEPALI_SUFFIXES)
                - any(w.endswith(s) for s in ENGLISH_SUFFIXES)
            )
        return lex + lm + suf, {"lexicon": lex, "lm": round(lm, 3), "suffix": suf}

    # ---------------------------------------------------------------- detection
    def detect(self, text: str) -> Detection:
        tokens: list[Token] = []
        for m in _TOKEN_RE.finditer(text):
            kind = m.lastgroup
            if kind == "dev":
                script, is_word = Script.DEVANAGARI, True
            elif kind == "lat":
                script, is_word = Script.ENGLISH, True  # provisional, decided below
            else:
                script, is_word = Script.OTHER, False
            tokens.append(Token(m.group(), m.start(), m.end(), script, is_word))

        words = [t for t in tokens if t.is_word]
        latin = [i for i, t in enumerate(words) if t.script is not Script.DEVANAGARI]
        if not latin:
            return Detection(tokens)

        dev_ratio = (len(words) - len(latin)) / len(words)
        base = {i: self.score_latin(words[i].text)[0] for i in latin}
        for i in latin:
            neigh = [base[j] for j in latin if j != i and abs(j - i) <= 2]
            s = base[i]
            if neigh:
                s += self.context_weight * sum(neigh) / len(neigh)
            s -= self.devanagari_bias * dev_ratio
            words[i].script = Script.ROMAN_NEPALI if s > 0 else Script.ENGLISH
            words[i].confidence = _sigmoid(abs(s))
        return Detection(tokens)


@lru_cache(maxsize=1)
def default_detector() -> ScriptDetector:
    """The detector built from the bundled data (loaded once)."""
    return ScriptDetector.from_dir(PKG_DATA)


def detect_scripts(text: str) -> Detection:
    """Detect scripts with the bundled default detector."""
    return default_detector().detect(text)


__all__ = ["ScriptDetector", "CharTrigramLM", "default_detector", "detect_scripts"]

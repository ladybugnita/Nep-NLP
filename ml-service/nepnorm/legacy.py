"""Legacy-font (Preeti) detection and conversion to Unicode Devanagari.

Before Unicode was common, most Nepali was typed in *Preeti*: an ASCII font whose glyphs
look Devanagari. The stored bytes are Latin characters — नेपाल is stored as ``g]kfn`` — so
without conversion every NLP tool sees gibberish. Lots of government notices, older news
archives and office documents are still in Preeti.

Conversion = (1) longest-match key mapping, then (2) reordering rules, because Preeti is
typed in *visual* order while Unicode is in *logical* order:

* ि is typed BEFORE the consonant cluster it follows:  ``ln`` -> ि ल -> लि
* reph ``{`` (the र् drawn on top) is typed AFTER the syllable: ``sd{`` -> क म र् -> कर्म
* half consonant + ा-stroke makes a full letter:        ``if`` -> ष् ा -> ष
* vowel signs combine visually:                          ``f]`` -> ा े -> ो

VERIFICATION STATUS: the key map below was written from knowledge of the standard Preeti
layout. It has NOT yet been checked against the actual Preeti font or against real
human-typed Preeti text (TODO(human) — see ``research/lab_notebook.md``). The
``EXTENDED`` (Alt-code) table is lower-confidence than the core table.

Detection: a line is treated as Preeti when converting it produces mostly real Nepali
words (dictionary hit-rate) and it does not read as Romanized Nepali/English, or when it
is full of Preeti signature characters inside words (``g]kfn``, ``d]/f]``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ._data import nepali_wordfreq

# ------------------------------------------------------------------------ key maps
# Multi-character sequences first (longest match wins).
SEQUENCES: dict[str, str] = {
    "cf}": "औ", "cf]": "ओ", "cf": "आ",
    "O{": "ई", "P]": "ऐ", "pm": "ऊ",
    "Em": "झ्", "em": "झ", "Km": "फ्", "km": "फ",
}

CORE: dict[str, str] = {
    # lower-case row keys
    "a": "ब", "b": "द", "c": "अ", "d": "म", "e": "भ", "f": "ा", "g": "न", "h": "ज",
    "i": "ष्", "j": "व", "k": "प", "l": "ि", "m": "ः", "n": "ल", "o": "य", "p": "उ",
    "q": "त्र", "r": "च", "s": "क", "t": "त", "u": "ग", "v": "ख", "w": "ध", "x": "ह",
    "y": "थ", "z": "श",
    # shifted letters: mostly half forms
    "A": "ब्", "B": "द्य", "C": "ऋ", "D": "म्", "E": "भ्", "F": "ँ", "G": "न्", "H": "ज्",
    "I": "क्ष्", "J": "व्", "K": "प्", "L": "ी", "M": "ः", "N": "ल्", "O": "इ", "P": "ए",
    "Q": "त्त", "R": "च्", "S": "क्", "T": "त्", "U": "ग्", "V": "ख्", "W": "ध्", "X": "ह्",
    "Y": "थ्", "Z": "श्",
    # number row: unshifted = letters, shifted = Devanagari digits
    "1": "ज्ञ", "2": "द्द", "3": "घ", "4": "द्ध", "5": "छ", "6": "ट", "7": "ठ", "8": "ड",
    "9": "ढ", "0": "ण्",
    "!": "१", "@": "२", "#": "३", "$": "४", "%": "५", "^": "६", "&": "७", "*": "८",
    "(": "९", ")": "०",
    # punctuation keys
    "`": "ञ", "~": "ञ्", "-": "(", "_": ")", "=": ".", "+": "ं",
    "[": "ृ", "{": "",  # reph placeholder, resolved by the reordering rules
    "]": "े", "}": "ै", "\\": "्", "|": "्र",
    ";": "स", ":": "स्", "'": "ु", '"': "ू",
    ",": ",", "<": "?", ".": "।", ">": "श्र", "/": "र", "?": "रु",
}

# Alt-code characters. LOWER CONFIDENCE — verify each against the font before relying on it.
EXTENDED: dict[str, str] = {
    "¿": "रू", "å": "द्व", "ç": "ॐ", "Ø": "्य", "ø": "य्", "§": "ट्ट", "Í": "ङ्क",
    "˜": "ऽ", "÷": "/", "Ö": "=", "Ü": "%", "Æ": "”", "æ": "“", "Ú": "’", "…": "‘",
    "Ù": ";", "Û": "!", "ª": "ङ",
}

KEYMAP: dict[str, str] = {**CORE, **EXTENDED, **SEQUENCES}
_KEYS = sorted(KEYMAP, key=len, reverse=True)
_KEY_RE = re.compile("|".join(re.escape(k) for k in _KEYS))

_REPH = ""
_CONS = "क-हक़-य़"  # consonants क–ह and the nukta letters
_SIGNS = "ािीुूृेैोौंःँ"
_I_RE = re.compile(rf"ि((?:[{_CONS}]्)*[{_CONS}])")
_REPH_RE = re.compile(rf"((?:[{_CONS}]्)*[{_CONS}][{_SIGNS}]*){_REPH}")


def preeti_to_unicode(text: str) -> str:
    """Convert Preeti-encoded text to Unicode Devanagari. Unknown characters pass through."""
    out = _KEY_RE.sub(lambda m: KEYMAP[m.group()], text)
    out = out.replace("्ा", "")          # half form + ा-stroke = full consonant
    out = _I_RE.sub(r"\1ि", out)          # ि typed before its cluster
    out = _REPH_RE.sub(r"र्\1", out)      # reph typed after its syllable
    out = out.replace(_REPH, "र्")        # stray reph (malformed input)
    for a, b in (("ाे", "ो"), ("ाै", "ौ"), ("अा", "आ"), ("आे", "ओ"), ("आै", "औ")):
        out = out.replace(a, b)
    return out


# ------------------------------------------------------------------------ detection
_SIGNATURE = set("]}{[;'\"/|\\")
_DEV_WORD_RE = re.compile(r"[ऀ-ॣॱ-ॿ]+")
_LATIN_RE = re.compile(r"[A-Za-z]")


@dataclass
class LegacyScore:
    is_legacy: bool
    dict_hit_rate: float     # share of converted words that are real Nepali words
    latin_hit_rate: float    # share of the raw words known as Romanized Nepali/English
    signature_rate: float    # share of raw words with a Preeti signature char inside
    n_words: int

    def to_dict(self) -> dict:
        return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in self.__dict__.items()}


def score_line(line: str) -> LegacyScore:
    """Decide whether one line of text is Preeti-encoded."""
    raw_words = line.split()
    if not raw_words or not _LATIN_RE.search(line) or _DEV_WORD_RE.search(line):
        return LegacyScore(False, 0.0, 0.0, 0.0, len(raw_words))

    from .detect import default_detector  # local import: detect is heavier to load

    det = default_detector()
    latin_words = [re.sub(r"[^A-Za-z']", "", w).lower() for w in raw_words]
    latin_known = sum(1 for w in latin_words if w and (w in det.ne_lex or w in det.en_lex))
    signature = sum(1 for w in raw_words if any(c in _SIGNATURE for c in w[1:-1] or ""))

    converted = _DEV_WORD_RE.findall(preeti_to_unicode(line))
    vocab = nepali_wordfreq()
    hits = sum(1 for w in converted if w in vocab)

    n = len(raw_words)
    dict_rate = hits / len(converted) if converted else 0.0
    latin_rate = latin_known / n
    sig_rate = signature / n
    is_legacy = (
        (dict_rate >= 0.5 and dict_rate - latin_rate >= 0.2 and n >= 2)
        or (sig_rate >= 0.3 and dict_rate >= 0.3)
    )
    return LegacyScore(is_legacy, dict_rate, latin_rate, sig_rate, n)


def convert_legacy(text: str) -> tuple[str, dict]:
    """Convert every line detected as Preeti; leave other lines untouched."""
    lines = text.split("\n")
    out, converted, scores = [], [], []
    for i, line in enumerate(lines):
        s = score_line(line)
        scores.append(s.to_dict())
        if s.is_legacy:
            out.append(preeti_to_unicode(line))
            converted.append(i)
        else:
            out.append(line)
    return "\n".join(out), {"font": "preeti", "lines_converted": converted, "line_scores": scores}


# ------------------------------------------------------------------------ encoder
# Unicode -> Preeti, the inverse of the key map above. Used ONLY to generate legacy-font
# test inputs for the evaluation harness. Because it is derived from the same key map,
# "convert(encode(x)) == x" measures internal consistency, not agreement with the real font.

_INDEP_TO_PREETI = {"अ": "c", "आ": "cf", "इ": "O", "ई": "O{", "उ": "p", "ऊ": "pm", "ऋ": "C",
                    "ए": "P", "ऐ": "P]", "ओ": "cf]", "औ": "cf}"}
_SIGN_TO_PREETI = {"ा": "f", "ी": "L", "ु": "'", "ू": '"', "ृ": "[", "े": "]", "ै": "}",
                   "ो": "f]", "ौ": "f}", "्": "\\"}
_MOD_TO_PREETI = {"ं": "+", "ँ": "F", "ः": "M"}
_PUNCT_TO_PREETI = {"।": ".", "?": "<", "(": "-", ")": "_", ".": "=", ",": ","}
_PUNCT_TO_PREETI.update({chr(0x0966 + i): k for k, v in CORE.items() for i in range(10)
                         if v == chr(0x0966 + i)})
# ASCII characters that are LETTER keys in Preeti (":" = स्, "/" = र, "2" = द्द …) are typed
# with the font's own punctuation keys instead; digits become Devanagari digits.
_PUNCT_TO_PREETI.update({":": "M", "/": "÷", ";": "Ù", "!": "Û", "%": "Ü", "=": "Ö",
                         "-": "–", "'": "Ú", '"': "Æ", "‘": "…", "’": "Ú",
                         "“": "æ", "”": "Æ"})
_PUNCT_TO_PREETI.update({str(i): _PUNCT_TO_PREETI[chr(0x0966 + i)] for i in range(10)})

# Devanagari cluster pieces -> Preeti keys (longest first): full letters, conjunct keys and
# half forms; "X्" + "f" is used for full letters that only have a half-form key (ष, ण, क्ष).
_REV: dict[str, str] = {}
for _k, _v in {**CORE, **SEQUENCES}.items():
    if _v and _v != _REPH and len(_v) >= 1 and not _v.startswith(("ा", "ि", "ी", "ु", "ू", "ृ", "े", "ै", "ो", "ौ", "ं", "ँ", "ः", "्")):
        _REV.setdefault(_v, _k)
for _v, _k in list(_REV.items()):
    if _v.endswith("्") and _v[:-1] not in _REV:
        _REV[_v[:-1]] = _k + "f"
_REV["्र"] = "|"
_REV.setdefault("ङ", "ª")   # Alt-code keys: lower confidence, see EXTENDED
_REV.setdefault("ऽ", "˜")
for _v, _k in list(_REV.items()):  # typists write प्र as "k|" (letter + ्र key), not "K/"
    if len(_v) == 1 and "क" <= _v <= "ह":
        _REV.setdefault(_v + "्र", _k + "|")
_REV_KEYS = sorted(_REV, key=len, reverse=True)


def _encode_cluster(cluster: str) -> str:
    out, i = [], 0
    while i < len(cluster):
        for k in _REV_KEYS:
            if cluster.startswith(k, i):
                out.append(_REV[k])
                i += len(k)
                break
        else:
            ch = cluster[i]
            out.append(_SIGN_TO_PREETI.get(ch, ch))
            i += 1
    return "".join(out)


def unicode_to_preeti(text: str) -> str:
    """Encode Unicode Devanagari in Preeti (visual order: ि first, reph after the syllable)."""
    from .akshara import segment  # local import avoids a cycle at package import time

    out = []
    for a in segment(text):
        if a.kind == "consonant":
            base, reph = a.base, False
            if base.startswith("र्") and len(base) > 2:
                base, reph = base[2:], True
            enc = _encode_cluster(base)
            if a.vowel == "ि":
                enc = "l" + enc
            elif a.vowel:
                enc += _SIGN_TO_PREETI.get(a.vowel, a.vowel)
            if reph:
                enc += "{"
            out.append(enc + "".join(_MOD_TO_PREETI.get(m, m) for m in a.mods))
        elif a.kind == "vowel":
            out.append(_INDEP_TO_PREETI.get(a.base, a.base) + "".join(_MOD_TO_PREETI.get(m, m) for m in a.mods))
        else:  # punctuation, digits, or a stray sign after an independent vowel
            t = a.text
            out.append(_PUNCT_TO_PREETI.get(t) or _SIGN_TO_PREETI.get(t) or _MOD_TO_PREETI.get(t) or _REV.get(t, t))
    return "".join(out)


__all__ = ["preeti_to_unicode", "unicode_to_preeti", "score_line", "convert_legacy", "LegacyScore", "KEYMAP"]

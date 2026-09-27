"""Devanagari -> Latin romanization, the way Nepali is typed on phones.

The inverse direction of ``app.transliterate``. Used for:

* training the script detector's Romanized-Nepali character model (from the Devanagari
  wordlist), and
* generating controlled *Romanization perturbations* for the evaluation harness.

Two schemes:

``chat``   the common, lossy spelling people actually type: ा -> a, ी -> i, ू -> u
           (राम्रो -> ramro, खाना -> khana, नाम -> nam).
``strict`` long vowels doubled (ा -> aa, ी/ई -> ee, ू/ऊ -> oo) so that simple words
           round-trip through ``app.transliterate`` (नाम -> naam -> नाम).

Pass ``rng`` (a ``random.Random``) to sample among common spelling variants instead of the
canonical one (छ -> chh / ch / x, भ -> bh / v, व -> w / b / v, ी -> i / ee, …).

Inherent-vowel ("schwa") rule: a consonant with no vowel sign gets an 'a', except the last
consonant of a multi-akshara word when it is not part of a conjunct (नेपाल -> nepal, but
छ -> chha and गर्छ -> garchha). Nepali has little word-medial schwa deletion, so medial
consonants always keep their 'a'.
"""

from __future__ import annotations

import random

HALANT = "्"
NUKTA = "़"
_ZW = "\u200c\u200d"

CONSONANTS: dict[str, tuple[str, ...]] = {
    "क": ("k",), "ख": ("kh",), "ग": ("g",), "घ": ("gh",), "ङ": ("ng",),
    "च": ("ch", "c"), "छ": ("chh", "ch", "x"), "ज": ("j",), "झ": ("jh",), "ञ": ("n",),
    "ट": ("t",), "ठ": ("th",), "ड": ("d",), "ढ": ("dh",), "ण": ("n",),
    "त": ("t",), "थ": ("th",), "द": ("d",), "ध": ("dh",), "न": ("n",),
    "प": ("p",), "फ": ("ph", "f"), "ब": ("b",), "भ": ("bh", "v"), "म": ("m",),
    "य": ("y",), "र": ("r",), "ल": ("l",), "व": ("w", "b", "v"),
    "श": ("sh", "s"), "ष": ("sh", "s"), "स": ("s",), "ह": ("h",),
}
# Conjuncts whose pronunciation is not the sum of their parts.
CONJUNCTS: dict[str, tuple[str, ...]] = {
    "क्ष": ("chh", "ksh", "x"),
    "ज्ञ": ("gy",),
}

_MATRAS_CHAT: dict[str, tuple[str, ...]] = {
    "ा": ("a", "aa"), "ि": ("i",), "ी": ("i", "ee"), "ु": ("u",), "ू": ("u", "oo"),
    "ृ": ("ri",), "े": ("e",), "ै": ("ai",), "ो": ("o",), "ौ": ("au",),
    "ॅ": ("e",), "ॉ": ("o",),
}
_INDEP_CHAT: dict[str, tuple[str, ...]] = {
    "अ": ("a",), "आ": ("a", "aa"), "इ": ("i",), "ई": ("i", "ee"), "उ": ("u",),
    "ऊ": ("u", "oo"), "ऋ": ("ri",), "ए": ("e",), "ऐ": ("ai",), "ओ": ("o",),
    "औ": ("au",), "ऑ": ("o",), "ॐ": ("om",),
}
_STRICT_OVERRIDES = {"ा": ("aa",), "ी": ("ee",), "ू": ("oo",),
                     "आ": ("aa",), "ई": ("ee",), "ऊ": ("oo",)}

MARKS: dict[str, tuple[str, ...]] = {
    "ं": ("n", "m"),   # anusvara
    "ँ": ("n", ""),    # chandrabindu (often dropped when typing)
    "ः": ("h", ""),    # visarga
}

_DEV_DIGITS = {chr(0x0966 + i): str(i) for i in range(10)}
_PUNCT = {"।": ".", "॥": "."}


def _is_dev_word_char(ch: str) -> bool:
    return "ऀ" <= ch <= "ॣ" or "ॱ" <= ch <= "ॿ" or ch in _ZW


def _tables(scheme: str) -> tuple[dict, dict]:
    if scheme == "chat":
        return _MATRAS_CHAT, _INDEP_CHAT
    if scheme == "strict":
        matras = {k: _STRICT_OVERRIDES.get(k, v) for k, v in _MATRAS_CHAT.items()}
        indep = {k: _STRICT_OVERRIDES.get(k, v) for k, v in _INDEP_CHAT.items()}
        return matras, indep
    raise ValueError(f"unknown scheme {scheme!r} (expected 'chat' or 'strict')")


def romanize(text: str, scheme: str = "chat", rng: random.Random | None = None) -> str:
    """Romanize Devanagari; non-Devanagari characters pass through unchanged."""
    matras, indep = _tables(scheme)

    def pick(options: tuple[str, ...]) -> str:
        return options[0] if rng is None else rng.choice(options)

    out: list[str] = []
    n = len(text)
    i = 0
    aksharas = 0          # aksharas emitted so far in the current word
    after_halant = False  # previous consonant was joined by a halant (conjunct)

    while i < n:
        unit = text[i : i + 3]
        if unit in CONJUNCTS:
            roman, i = pick(CONJUNCTS[unit]), i + 3
        elif text[i] in CONSONANTS:
            roman, i = pick(CONSONANTS[text[i]]), i + 1
        else:
            roman = None

        if roman is not None:
            while i < n and text[i] == NUKTA:
                i += 1
            nxt = text[i] if i < n else ""
            if nxt in matras:
                out.append(roman + pick(matras[nxt]))
                i += 1
                aksharas += 1
                after_halant = False
            elif nxt == HALANT:
                out.append(roman)
                i += 1
                after_halant = True
            else:
                word_final = not _is_dev_word_char(nxt) if nxt else True
                drop_schwa = word_final and aksharas >= 1 and not after_halant
                out.append(roman if drop_schwa else roman + "a")
                aksharas += 1
                after_halant = False
            continue

        ch = text[i]
        i += 1
        if ch in indep:
            out.append(pick(indep[ch]))
            aksharas += 1
            after_halant = False
        elif ch in MARKS:
            out.append(pick(MARKS[ch]))
        elif ch in matras:            # stray vowel sign (malformed input)
            out.append(pick(matras[ch]))
        elif ch in (HALANT, NUKTA) or ch in _ZW:
            continue
        elif ch in _DEV_DIGITS:
            out.append(_DEV_DIGITS[ch])
            aksharas, after_halant = 0, False
        else:
            out.append(_PUNCT.get(ch, ch))
            aksharas, after_halant = 0, False

    return "".join(out)


__all__ = ["romanize", "CONSONANTS", "CONJUNCTS", "MARKS"]

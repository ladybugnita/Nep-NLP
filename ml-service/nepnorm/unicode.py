"""Unicode-level normalization for Nepali text.

The same Nepali word can be stored as several different code-point sequences. These are
invisible to a reader but make a model see different tokens:

* composed vs decomposed forms            -> NFC
* stray zero-width characters             -> removed (ZWSP, ZWNJ, ZWJ, BOM, soft hyphen)
* ASCII pipe typed instead of danda (।)   -> real danda, only right after Devanagari
* two vowel signs typed for one (ा+े)     -> the single sign (ो); they render identically

Note on ZWJ/ZWNJ: removing them changes the *glyph* of a few conjuncts (e.g. the "eyelash"
ra in गर्\u200dयो -> गर्यो) but not the word; keyboards insert them inconsistently, so for
classification the stripped form is the canonical one. This matches the behaviour the app
has always had in ``app/preprocessing.py`` (which now imports these functions).
"""

from __future__ import annotations

import re
import unicodedata

ZERO_WIDTH = "\u200b\u200c\u200d\ufeff\u00ad"  # ZWSP, ZWNJ, ZWJ, BOM, soft hyphen
_ZERO_WIDTH_RE = re.compile(f"[{ZERO_WIDTH}]")

_DEV_LETTER = r"[ऀ-ॣॱ-ॿ]"
# Pipe(s) directly after a Devanagari letter (optionally with spaces): "छ |" / "छ||".
_DOUBLE_PIPE_RE = re.compile(rf"(?<={_DEV_LETTER})(\s*)\|\|")
_SINGLE_PIPE_RE = re.compile(rf"(?<={_DEV_LETTER})(\s*)\|(?!\|)")


def normalize_unicode(text: str) -> str:
    """Canonical composition (NFC) so equivalent forms become identical."""
    return unicodedata.normalize("NFC", text)


def remove_zero_width(text: str) -> str:
    """Strip zero-width joiners/spaces that keyboards insert inconsistently."""
    return _ZERO_WIDTH_RE.sub("", text)


def fix_danda_lookalikes(text: str) -> str:
    """'|' / '||' typed after Devanagari -> danda '।' / double danda '॥'."""
    text = _DOUBLE_PIPE_RE.sub(r"\1॥", text)
    return _SINGLE_PIPE_RE.sub(r"\1।", text)


_VOWEL_SEQUENCES = {"ाे": "ो", "ाै": "ौ"}  # ा+े -> ो, ा+ै -> ौ
_VOWEL_SEQ_RE = re.compile("|".join(_VOWEL_SEQUENCES))


def fix_vowel_sign_sequences(text: str) -> str:
    """ा+े / ा+ै (visually identical to ो / ौ) -> the canonical single vowel sign."""
    return _VOWEL_SEQ_RE.sub(lambda m: _VOWEL_SEQUENCES[m.group()], text)


def unicode_normalize(text: str) -> tuple[str, dict]:
    """Apply all Unicode-level fixes; return (text, details) for the pipeline trace."""
    nfc = normalize_unicode(text)
    zw = len(_ZERO_WIDTH_RE.findall(nfc))
    no_zw = remove_zero_width(nfc)
    doubles, n_double = _DOUBLE_PIPE_RE.subn(r"\1॥", no_zw)
    no_pipes, n_single = _SINGLE_PIPE_RE.subn(r"\1।", doubles)
    out, n_vowel = _VOWEL_SEQ_RE.subn(lambda m: _VOWEL_SEQUENCES[m.group()], no_pipes)
    return out, {
        "nfc_changed": nfc != text,
        "zero_width_removed": zw,
        "danda_fixed": n_double + n_single,
        "vowel_sequences_fixed": n_vowel,
    }


__all__ = [
    "ZERO_WIDTH",
    "normalize_unicode",
    "remove_zero_width",
    "fix_danda_lookalikes",
    "fix_vowel_sign_sequences",
    "unicode_normalize",
]

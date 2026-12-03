"""Tests for nepnorm.romanize (Devanagari -> Latin). Pure-Python, no ML deps.

Run:  pytest tests/test_nepnorm_romanize.py   or   python tests/test_nepnorm_romanize.py
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.transliterate import transliterate  # noqa: E402
from nepnorm.romanize import romanize  # noqa: E402


def test_chat_scheme_common_spellings():
    assert romanize("तिम्रो नाम के हो") == "timro nam ke ho"
    assert romanize("राम्रो") == "ramro"
    assert romanize("खाना") == "khana"
    assert romanize("धन्यवाद") == "dhanyawad"


def test_schwa_rules():
    assert romanize("नेपाल") == "nepal"      # final schwa dropped in multi-akshara word
    assert romanize("छ") == "chha"           # single akshara keeps it
    assert romanize("गर्छ") == "garchha"     # final consonant of a conjunct keeps it
    assert romanize("सन्") == "san"          # explicit halant: no vowel


def test_marks_conjuncts_digits_punct():
    assert romanize("संसद") == "sansad"
    assert romanize("गाउँ") == "gaun"
    assert romanize("ज्ञान") == "gyan"
    assert romanize("क्षेत्र") == "chhetra"
    assert romanize("सन् २०२४ मा।") == "san 2024 ma."


def test_zero_width_inside_word_ignored():
    assert romanize("गर्\u200dयो") == "garyo"


def test_non_devanagari_passthrough():
    assert romanize("hello, 123!") == "hello, 123!"
    assert romanize("मलाई phone चाहियो") == "malai phone chahiyo"


def test_strict_round_trips_through_transliterator():
    for w in ["राम्रो", "नेपाल", "छ", "गर्छ", "तिम्रो नाम के हो", "खाना", "मलाई", "भयो"]:
        assert transliterate(romanize(w, "strict")) == w, w


def test_variants_are_seeded_and_plausible():
    s = "छ भयो विद्यार्थी"
    assert romanize(s, rng=random.Random(7)) == romanize(s, rng=random.Random(7))
    seen = {romanize("छ", rng=random.Random(s)) for s in range(50)}
    assert seen <= {"chha", "cha", "xa"} and len(seen) > 1


def test_unknown_scheme_rejected():
    try:
        romanize("क", scheme="itrans")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def _run_all():
    fns = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"\nAll {len(fns)} nepnorm.romanize tests passed.")


if __name__ == "__main__":
    _run_all()

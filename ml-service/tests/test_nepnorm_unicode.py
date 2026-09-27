"""Tests for nepnorm.unicode. Pure-Python, no ML deps.

Run:  pytest tests/test_nepnorm_unicode.py   or   python tests/test_nepnorm_unicode.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import preprocessing  # noqa: E402
from nepnorm import unicode as nu  # noqa: E402


def test_nfc_makes_equivalent_forms_identical():
    # ऩ (U+0929) and न + nukta (U+0928 U+093C) are canonically equivalent.
    composed, decomposed = "ऩ", "ऩ"
    assert composed != decomposed
    assert nu.normalize_unicode(composed) == nu.normalize_unicode(decomposed)
    assert nu.normalize_unicode(nu.normalize_unicode(decomposed)) == nu.normalize_unicode(decomposed)


def test_zero_width_removed_and_counted():
    dirty = "नम\u200dस्ते\u200b"
    out, details = nu.unicode_normalize(dirty)
    assert out == "नमस्ते"
    assert details["zero_width_removed"] == 2


def test_pipe_after_devanagari_becomes_danda():
    assert nu.fix_danda_lookalikes("म घर जान्छु|") == "म घर जान्छु।"
    assert nu.fix_danda_lookalikes("राम्रो छ ||") == "राम्रो छ ॥"
    out, details = nu.unicode_normalize("म ठिक छु | तिमी? धन्यवाद||")
    assert out == "म ठिक छु । तिमी? धन्यवाद॥"
    assert details["danda_fixed"] == 2


def test_pipe_not_after_devanagari_untouched():
    for s in ["a | b", "x||y", "| शुरु", "123|456"]:
        assert nu.fix_danda_lookalikes(s) == s


def test_clean_text_unchanged():
    s = "नेपाल सुन्दर देश हो।"
    out, details = nu.unicode_normalize(s)
    assert out == s
    assert details == {"nfc_changed": False, "zero_width_removed": 0, "danda_fixed": 0,
                       "vowel_sequences_fixed": 0}


def test_split_vowel_signs_become_one():
    # ा + े renders exactly like ो but is a different code-point sequence.
    out, details = nu.unicode_normalize("गर्नुभयाे")
    assert out == "गर्नुभयो" and details["vowel_sequences_fixed"] == 1
    assert nu.fix_vowel_sign_sequences("काै") == "कौ"


def test_app_preprocessing_reuses_nepnorm():
    # Single source of truth: the app's helpers ARE the nepnorm functions.
    assert preprocessing.normalize_unicode is nu.normalize_unicode
    assert preprocessing.remove_zero_width is nu.remove_zero_width


def _run_all():
    fns = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"\nAll {len(fns)} nepnorm.unicode tests passed.")


if __name__ == "__main__":
    _run_all()

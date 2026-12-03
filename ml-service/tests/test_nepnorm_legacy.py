"""Tests for nepnorm.legacy (Preeti -> Unicode) and nepnorm.metrics. Pure-Python.

IMPORTANT: the expected outputs below were worked out by hand from the Preeti keyboard
layout by the same author as the key map, so they check that the conversion RULES behave
as intended — they are not independent evidence that the key map matches the real font.
Independent verification: scripts/preeti_font_check.py (font) and
data/nepnorm_gold/preeti_gold.csv (human-typed samples) — TODO(human).

Run:  pytest tests/test_nepnorm_legacy.py   or   python tests/test_nepnorm_legacy.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nepnorm import Script, normalize  # noqa: E402
from nepnorm.legacy import convert_legacy, preeti_to_unicode, score_line  # noqa: E402
from nepnorm.metrics import cer, edit_distance, exact_match, word_accuracy  # noqa: E402


def test_direct_key_mapping():
    assert preeti_to_unicode("g]kfn") == "नेपाल"
    assert preeti_to_unicode("d 3/ hfG5'") == "म घर जान्छु"
    assert preeti_to_unicode("gd:sf/") == "नमस्कार"


def test_i_matra_moves_after_its_cluster():
    assert preeti_to_unicode("ljBfno") == "विद्यालय"   # ि before व
    assert preeti_to_unicode("lj1fg") == "विज्ञान"


def test_reph_moves_before_its_syllable():
    assert preeti_to_unicode("sd{") == "कर्म"
    assert preeti_to_unicode(';"o{') == "सूर्य"
    assert preeti_to_unicode("sLlt{") == "कीर्ति"     # both rules in one word


def test_half_form_plus_aa_stroke_is_full_consonant():
    assert preeti_to_unicode("cf}ifwL") == "औषधी"     # ष् + ा -> ष


def test_vowel_compositions_and_special_sequences():
    assert preeti_to_unicode("d]/f]") == "मेरो"       # ा + े -> ो
    assert preeti_to_unicode("cfdf") == "आमा"
    assert preeti_to_unicode("O{Zj/") == "ईश्वर"
    assert preeti_to_unicode("km'n") == "फुल"
    assert preeti_to_unicode("em/gf") == "झरना"
    assert preeti_to_unicode("k|b]z") == "प्रदेश"


def test_digits_and_danda():
    assert preeti_to_unicode("@)*@ ;fn .") == "२०८२ साल ।"


def test_detects_preeti_lines():
    for s in ["d]/f] b]z g]kfn xf] .", "g]kfn ;'Gb/ b]z xf] ."]:
        assert score_line(s).is_legacy, s


def test_does_not_flag_english_romanized_or_unicode():
    for s in ["I love this movie", "timro naam k ho", "don't worry, it's fine",
              "yo movie ekdam ramro cha", "नेपाल सुन्दर छ", "ok", "lol haha",
              "C:\\Users\\test path/to/file", "Call me at 9841-000000 [urgent]", ""]:
        assert not score_line(s).is_legacy, s


def test_convert_legacy_is_line_by_line():
    text = "g]kfn ;'Gb/ b]z xf] .\nI love Nepal"
    out, details = convert_legacy(text)
    assert out == "नेपाल सुन्दर देश हो ।\nI love Nepal"
    assert details["lines_converted"] == [0]


def test_pipeline_converts_then_detects_devanagari():
    r = normalize("d]/f] b]z g]kfn xf] .")
    assert r.text == "मेरो देश नेपाल हो ।"
    assert r.detection.dominant is Script.DEVANAGARI
    assert next(s for s in r.steps if s.name == "legacy").changed


def test_pipeline_legacy_can_be_disabled():
    r = normalize("d]/f] b]z g]kfn xf] .", disable=["legacy"])
    assert r.text == "d]/f] b]z g]kfn xf] ."


def test_encoder_round_trips_every_wordlist_word():
    # Internal consistency of encoder <-> decoder (NOT agreement with the real font).
    from nepnorm._data import nepali_wordfreq
    from nepnorm.legacy import unicode_to_preeti
    bad = [w for w in nepali_wordfreq() if preeti_to_unicode(unicode_to_preeti(w)) != w]
    assert bad == []
    # ...and the encoding must contain no Devanagari left over (a pass-through would still
    # "round-trip" while producing text no Preeti detector would accept — a real bug we had)
    leftover = {c for w in nepali_wordfreq() for c in unicode_to_preeti(w) if "ऀ" <= c <= "ॿ"}
    assert leftover <= {"ॉ"}, leftover   # ॉ (English loans) has no Preeti key we know of
    assert unicode_to_preeti("प्रदेश") == "k|b]z"          # typist style: letter + ्र key
    assert unicode_to_preeti("कीर्ति") == "sLlt{"          # ि first, reph after syllable


def test_metrics():
    assert edit_distance("नेपाल", "नेपाल") == 0
    assert edit_distance("kitten", "sitting") == 3
    assert cer(["abc"], ["abd"]) == 1 / 3
    assert exact_match(["a", "b"], ["a", "c"]) == 0.5
    assert word_accuracy(["म घर जान्छु"], ["म घर जान्छौ"]) == 2 / 3


def _run_all():
    fns = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"\nAll {len(fns)} nepnorm.legacy tests passed.")


if __name__ == "__main__":
    _run_all()

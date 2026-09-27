"""Tests for nepnorm.detect (token-level script detection). Pure-Python, no ML deps.

These are behavioural specs on clear-cut cases, NOT an accuracy measurement — accuracy
needs a human-labelled token gold set (TODO(human), Step 9).

Run:  pytest tests/test_nepnorm_detect.py   or   python tests/test_nepnorm_detect.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nepnorm import Script, default_detector, detect_scripts  # noqa: E402
from nepnorm import lm_build  # noqa: E402

DEV, ROM, ENG = Script.DEVANAGARI, Script.ROMAN_NEPALI, Script.ENGLISH


def tags(text: str) -> list[tuple[str, Script]]:
    return [(t.text, t.script) for t in detect_scripts(text).words]


def test_tokens_tile_the_input_exactly():
    s = "मलाई yo phone  मन पर्\u200dयो!! 😀 2024, k xa?"
    det = detect_scripts(s)
    assert det.text() == s
    assert all(s[t.start : t.end] == t.text for t in det.tokens)


def test_pure_devanagari():
    det = detect_scripts("नेपाल सुन्दर छ।")
    assert [sc for _, sc in tags("नेपाल सुन्दर छ।")] == [DEV, DEV, DEV]
    assert det.dominant is DEV and not det.is_code_mixed


def test_pure_romanized_nepali():
    assert all(sc is ROM for _, sc in tags("timro naam k ho"))
    assert all(sc is ROM for _, sc in tags("kasto chha hajur"))


def test_pure_english():
    det = detect_scripts("I love this movie")
    assert all(t.script is ENG for t in det.words)
    assert det.dominant is ENG and not det.is_code_mixed


def test_code_mixed_romanized():
    det = detect_scripts("yo movie ekdam ramro cha")
    assert dict(tags("yo movie ekdam ramro cha")) == {
        "yo": ROM, "movie": ENG, "ekdam": ROM, "ramro": ROM, "cha": ROM}
    assert det.is_code_mixed and det.dominant is ROM


def test_code_mixed_devanagari_with_english_loanword():
    det = detect_scripts("मलाई यो phone मन पर्यो")
    assert dict(tags("मलाई यो phone मन पर्यो"))["phone"] is ENG
    assert det.is_code_mixed and det.dominant is DEV


def test_char_model_generalizes_beyond_lexicons():
    d = default_detector()
    for w in ["bhannubhayo", "samasyaharu", "jhyal", "khelaadi", "bidyalaya"]:
        assert w not in d.ne_lex and w not in d.en_lex
        assert d.score_latin(w)[0] > 0, w
    for w in ["installation", "keyboard", "wonderful", "disappointed", "weather"]:
        assert w not in d.ne_lex and w not in d.en_lex
        assert d.score_latin(w)[0] < 0, w


def test_acronyms_are_english():
    assert dict(tags("USA ma basne"))["USA"] is ENG


def test_non_words_are_other():
    det = detect_scripts("2024 !! 😀 ।")
    assert det.words == []
    assert {t.script for t in det.tokens} == {Script.OTHER}
    assert det.dominant is None and not det.is_code_mixed


def test_confidence_in_range():
    for t in detect_scripts("service ekdam dhilo thiyo bro").words:
        assert 0.5 <= t.confidence <= 1.0


def test_bundled_lm_matches_its_sources():
    # Reproducibility guard: rebuild with `python -m nepnorm.lm_build` after editing a
    # lexicon or the wordlist.
    meta = json.loads((lm_build.DEFAULT_OUT).read_text(encoding="utf-8"))["meta"]
    current = {
        "nepali_words.txt": lm_build.sha256(lm_build.DEFAULT_WORDLIST),
        "roman_nepali.txt": lm_build.sha256(lm_build.PKG_DATA / "roman_nepali.txt"),
        "english_common.txt": lm_build.sha256(lm_build.PKG_DATA / "english_common.txt"),
    }
    assert meta["sources"] == current, "detector_lm.json is stale — run python -m nepnorm.lm_build"


def _run_all():
    fns = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"\nAll {len(fns)} nepnorm.detect tests passed.")


if __name__ == "__main__":
    _run_all()

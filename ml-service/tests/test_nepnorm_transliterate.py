"""Tests for nepnorm.transliterate (dictionary-guided, code-mix aware). Pure-Python.

Behavioural specs, NOT an accuracy measurement: several expected words below were also
used while developing the search. Accuracy comes only from the human gold set
(data/nepnorm_gold/translit_gold.csv, TODO(human)) via scripts/eval_transliteration.py.

Run:  pytest tests/test_nepnorm_transliterate.py   or   python tests/test_nepnorm_transliterate.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nepnorm import Pipeline, SmartTransliterator, normalize  # noqa: E402
from nepnorm import translit_rules  # noqa: E402
from nepnorm._data import nepali_wordfreq  # noqa: E402
from nepnorm.pipeline import DetectStep, TransliterateStep  # noqa: E402
from nepnorm.romanize import romanize  # noqa: E402
from nepnorm.transliterate import (  # noqa: E402
    SUFFIXES, _expand, _State, _units, load_lexicon, transliterate)

FULL = SmartTransliterator()


def test_default_path_reproduces_rule_engine():
    # The beam's all-defaults path must equal the original rule engine on real inputs.
    words = list(nepali_wordfreq())[:2000]
    samples = [romanize(w, s) for w in words for s in ("chat", "strict")]
    for s in samples + ["Timro", "x-ray", "2024saal"]:
        st = _State("", False, 0)
        for kind, key in _units(s):
            st = _expand(st, kind, key)[0]
        assert st.out == translit_rules.transliterate(s), s


def test_lexicon_values_are_pure_devanagari():
    for roman, dev in {**load_lexicon(), **SUFFIXES}.items():
        assert re.fullmatch(r"[a-z]+", roman), roman
        assert re.fullmatch(r"[ऀ-ॿ]+", dev), (roman, dev)


def test_lexicon_shorthand():
    assert FULL.explain("k") == ("के", "lexicon")
    assert FULL.transliterate_word("xa") == "छ"
    assert FULL.transliterate_word("Khana") == "खाना"   # case-insensitive


def test_dictionary_resolves_ambiguous_vowels_and_consonants():
    for roman, dev in {"samasya": "समस्या", "bajar": "बजार", "khelaadi": "खेलाडी",
                       "sadak": "सडक", "sansad": "संसद", "hawa": "हावा"}.items():
        assert roman not in load_lexicon()
        assert FULL.explain(roman) == (dev, "dictionary"), roman


def test_omitted_inherent_vowel():
    assert translit_rules.transliterate("sarkarle") == "सर्कर्ले"   # the naive reading
    assert FULL.transliterate_word("sarkarle") == "सरकारले"


def test_suffix_splitting():
    assert FULL.explain("gaunma") == ("गाउँमा", "suffix")      # ma = मा here, not म
    assert FULL.transliterate_word("nepalko") == "नेपालको"


def test_unknown_word_falls_back_to_rules():
    word = "qqzx"
    assert FULL.explain(word) == (translit_rules.transliterate(word), "rule")


def test_ablation_switches():
    assert SmartTransliterator(use_lexicon=False, use_dictionary=False).name == "rule"
    no_dict = SmartTransliterator(use_dictionary=False)
    assert no_dict.name == "rule+lexicon"
    assert no_dict.transliterate_word("samasya") == translit_rules.transliterate("samasya")


def test_step_keeps_english_in_code_mixed_text():
    r = normalize("yo movie ekdam ramro cha")
    assert r.text == "यो movie एकदम राम्रो छ"
    tr = next(s for s in r.steps if s.name == "transliterate")
    assert tr.details["mode"] == "script-aware"
    assert tr.details["kept_english"] == 1
    assert {c["from"] for c in tr.details["changes"]} == {"yo", "ekdam", "ramro", "cha"}


def test_without_detection_everything_latin_is_converted():
    # The "no script awareness" ablation: English words get mangled.
    r = normalize("yo movie ekdam ramro cha", disable=["detect"])
    assert next(s for s in r.steps if s.name == "transliterate").details["mode"] == "all-latin"
    assert "movie" not in r.text


def test_devanagari_and_english_only_text_unchanged():
    assert normalize("नेपाल सुन्दर छ।").text == "नेपाल सुन्दर छ।"
    assert normalize("I love this movie").text == "I love this movie"


def test_preeti_then_transliterate_do_not_interfere():
    assert normalize("d]/f] b]z g]kfn xf] .").text == "मेरो देश नेपाल हो ।"


def test_custom_transliterator_plugs_in():
    class Upper:
        name = "upper"

        def transliterate_word(self, word):
            return word.upper()

    p = Pipeline([DetectStep(), TransliterateStep(Upper())])
    r = p.run("timro movie")
    assert r.text == "TIMRO movie"
    assert r.steps[-1].details["changes"] == [{"from": "timro", "to": "TIMRO", "source": "upper"}]


def test_context_rule_for_ma():
    # After a noun "ma" is the postposition मा; sentence-initially or after "ra" it is म ("I").
    assert normalize("sansad ma pesh garyo").text.startswith("संसद मा")
    assert normalize("ma ghar janchu, ra ma khusi chu").text == "म घर जान्छु, र म खुसी छु"
    tr = next(s for s in normalize("ghar ma").steps if s.name == "transliterate")
    assert {"from": "ma", "to": "मा", "source": "context"} in tr.details["changes"]


def test_plain_text_helper():
    assert transliterate("timro naam k ho?") == "तिम्रो नाम के हो?"


def _run_all():
    fns = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"\nAll {len(fns)} nepnorm.transliterate tests passed.")


if __name__ == "__main__":
    _run_all()

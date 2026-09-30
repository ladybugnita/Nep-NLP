"""Tests for nepnorm.akshara and nepnorm.spell. Pure-Python.

Behavioural specs on clear-cut misspellings, NOT an accuracy measurement (several were used
while tuning the costs). Accuracy needs real misspellings: data/nepnorm_gold/spell_gold.csv
(TODO(human)) via scripts/eval_spell.py.

Run:  pytest tests/test_nepnorm_spell.py   or   python tests/test_nepnorm_spell.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nepnorm import SpellCorrector, SpellPolicy, normalize  # noqa: E402
from nepnorm._data import nepali_wordfreq  # noqa: E402
from nepnorm.akshara import join, segment  # noqa: E402
from nepnorm.pipeline import Pipeline, SpellStep  # noqa: E402
from nepnorm.spell import check_words, default_corrector, load_confusions  # noqa: E402

SC = default_corrector()


def top(word: str) -> str | None:
    s = SC.suggest(word)
    return s[0].text if s else None


def test_akshara_segmentation():
    assert [a.text for a in segment("विद्यालय")] == ["वि", "द्या", "ल", "य"]
    assert [a.text for a in segment("गर्छन्")] == ["ग", "र्छ", "न्"]
    assert [a.text for a in segment("उहाँ")] == ["उ", "हाँ"]
    assert [a.text for a in segment("दुःख")] == ["दुः", "ख"]


def test_segmentation_round_trips_on_the_wordlist():
    for w in list(nepali_wordfreq())[:5000]:
        assert join(segment(w)) == w, w


def test_confusion_file_is_symmetric_and_loaded():
    conf = load_confusions()
    assert conf[("स", "श")][0] == conf[("श", "स")][0] == 0.4
    assert ("ि", "ी") in conf and ("ं", "ँ") in conf


def test_confusion_corrections():
    assert top("देस") == "देश"               # स -> श
    assert top("सिक्षा") == "शिक्षा"
    assert top("सँसद") == "संसद"             # ँ -> ं
    assert top("बिद्यार्थी") == "विद्यार्थी"   # ब -> व
    assert top("खुसि") == "खुसी"             # ि -> ी
    assert top("किताव") == "किताब"


def test_akshara_operations():
    assert top("उँहा") == "उहाँ"              # nasal typed on the wrong akshara
    assert top("सरकर") == "सरकार"            # dropped vowel sign
    assert top("मान्छ") == "मान्छे"
    assert top("राम्रौ") == "राम्रो"          # ौ -> ो


def test_suffix_aware():
    assert top("देसको") == "देशको"
    assert SC.is_known("देशमा") and SC.is_known("आउनुभयो")   # stem + postposition / auxiliary
    assert SC.suggest("देशको") == []


def test_explanations_name_the_edit():
    s = SC.suggest("देस")[0]
    assert s.cost == 0.4 and any("स→श" in op for op in s.ops)


def test_custom_confusion_model():
    # Without the sibilant group देस -> देश is no longer a cheap fix.
    conf = {k: v for k, v in load_confusions().items() if "sibilant" not in v[1]}
    s = SpellCorrector(confusions=conf).suggest("देस")
    assert not s or s[0].cost > 0.4


def test_check_words_auto_fixes_only_confident_cases():
    out, d = check_words("मेरो देस सुन्दर छ")
    assert out == "मेरो देश सुन्दर छ" and d["corrected"] == 1
    # An unknown word with no cheap, clear fix is flagged, not changed.
    out, d = check_words("मेरो नेपालल")
    assert out == "मेरो नेपालल"
    assert d["flagged"][0]["word"] == "नेपालल" and not d["flagged"][0]["corrected"]


def test_policy_can_disable_auto_fix():
    out, d = check_words("मेरो देस सुन्दर छ", policy=SpellPolicy(auto_max_cost=0.0))
    assert out == "मेरो देस सुन्दर छ" and d["flagged"][0]["suggestions"][0]["text"] == "देश"


def test_known_text_and_non_devanagari_untouched():
    for s in ["नेपाल सुन्दर देश हो।", "I love this movie", "2024 😀", ""]:
        assert check_words(s)[0] == s


def test_zero_width_joiner_does_not_split_words():
    s = "पर्\u200dयो"
    assert check_words(s)[0] == s


def test_pipeline_spell_step_and_ablation():
    r = normalize("मेरो देस सुन्दर छ")
    sp = next(s for s in r.steps if s.name == "spell")
    assert sp.changed and r.text == "मेरो देश सुन्दर छ"
    assert normalize("मेरो देस सुन्दर छ", disable=["spell"]).text == "मेरो देस सुन्दर छ"
    assert Pipeline([SpellStep()]).run("सिक्षा").text == "शिक्षा"


def test_bounded_search_equals_full_search_up_to_the_bound():
    # Property: everything the bounded search returns, the full search returns with the
    # same cost, and nothing cheaper than the bound is missed.
    import random
    from nepnorm.spell import SpellCorrector, load_confusions
    sc = SpellCorrector()
    pairs = list(load_confusions())
    rng = random.Random(0)
    words = [w for w in list(nepali_wordfreq())[:3000] if len(w) > 3]
    checked = 0
    for w in rng.sample(words, 300):
        opts = [(a, b, w.find(a)) for a, b in pairs if a in w]
        if not opts:
            continue
        a, b, i = rng.choice(opts)
        bad = w[:i] + b + w[i + len(a):]
        if sc.is_known(bad):
            continue
        bound = 0.65
        full = [(s.text, round(s.cost, 6)) for s in SpellCorrector().suggest(bad, k=10) if s.cost <= bound]
        fast = [(s.text, round(s.cost, 6)) for s in SpellCorrector().suggest(bad, k=10, max_cost=bound)]
        assert fast == full[: len(fast)] and len(fast) >= min(len(full), 10), bad
        checked += 1
    assert checked > 100


def test_final_halant_variants_are_not_auto_fixed():
    out, d = check_words("संसद्")
    assert out == "संसद्" or d["unknown"] == 0      # flagged at most, never changed


def test_romanized_input_end_to_end():
    # transliterate -> spell: the full normalizer on chat input.
    assert normalize("mero desh ramro cha").text == "मेरो देश राम्रो छ"


def _run_all():
    fns = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"\nAll {len(fns)} nepnorm.spell tests passed.")


if __name__ == "__main__":
    _run_all()

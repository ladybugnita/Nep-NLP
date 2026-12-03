"""Tests for the evaluation harness (metrics, perturbations, runner). No network.

Run:  pytest tests/test_eval.py
"""

from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from eval import metrics as M  # noqa: E402
from eval.models import PromptedLLM  # noqa: E402
from eval.perturb import PERTURBATIONS  # noqa: E402
from eval.run_all import evaluate  # noqa: E402
from nepnorm import normalize  # noqa: E402
from nepnorm.legacy import preeti_to_unicode  # noqa: E402

SENT = "सरकारले नयाँ बजेट संसदमा प्रस्तुत गर्यो। नेपाली टोलीले खेल जित्यो।"


# ----------------------------------------------------------------------- metrics
def test_metrics_match_sklearn():
    from sklearn.metrics import accuracy_score, f1_score
    rng = random.Random(3)
    labels = ["a", "b", "c"]
    for _ in range(10):
        y = [rng.choice(labels) for _ in range(50)]
        p = [x if rng.random() < 0.6 else rng.choice(labels) for x in y]
        assert abs(M.accuracy(y, p) - accuracy_score(y, p)) < 1e-12
        assert abs(M.macro_f1(y, p, labels) - f1_score(y, p, labels=labels, average="macro", zero_division=0)) < 1e-12


def test_ece():
    y = ["a", "a", "b", "b"]
    perfect = [{"a": 1.0, "b": 0.0}, {"a": 1.0, "b": 0.0}, {"a": 0.0, "b": 1.0}, {"a": 0.0, "b": 1.0}]
    assert M.ece(y, perfect) == 0.0
    overconfident = [{"a": 0.9, "b": 0.1}] * 4                 # 90 % confident, 50 % right
    assert abs(M.ece(y, overconfident) - 0.4) < 1e-9


def test_mcnemar_and_holm():
    a = [True] * 10 + [False] * 2 + [True] * 5
    b = [False] * 10 + [True] * 2 + [True] * 5                  # b=10, c=2 discordant
    r = M.mcnemar_exact(a, b)
    assert (r["b"], r["c"]) == (10, 2)
    assert abs(r["p"] - 2 * (1 + 12 + 66) / 4096) < 1e-12
    assert M.mcnemar_exact([True, False], [True, False])["p"] == 1.0
    assert M.holm([0.01, 0.04, 0.03]) == [0.03, 0.06, 0.06]


def test_bootstrap_ci_contains_point_estimate():
    y = ["a", "b"] * 30
    p = ["a", "a"] * 30
    lo, hi = M.bootstrap_ci(M.accuracy, y, p, n_boot=300)
    assert lo <= M.accuracy(y, p) <= hi


# ------------------------------------------------------------------ perturbations
def test_perturbations_are_deterministic():
    for name, fn in PERTURBATIONS.items():
        a = fn(SENT, random.Random("s"))
        b = fn(SENT, random.Random("s"))
        assert a == b, name


def test_unicode_noise_is_invisible_and_fully_undone_by_nepnorm():
    noisy, meta = PERTURBATIONS["unicode_noise"](SENT, random.Random(1), rate=1.0)
    assert noisy != SENT and meta["words_changed"] > 0
    r = normalize(noisy, disable=["legacy", "detect", "transliterate", "spell"])
    assert r.text == SENT


def test_preeti_perturbation_round_trips():
    enc, _ = PERTURBATIONS["preeti"](SENT, random.Random(1))
    assert all(ord(c) < 0x0900 for c in enc)            # no Devanagari left
    assert preeti_to_unicode(enc) == SENT


def test_spelling_changes_about_the_requested_share():
    text = " ".join(["सरकारले", "नयाँ", "बजेट", "संसदमा", "प्रस्तुत", "विद्यार्थी", "शिक्षा"] * 20)
    out, meta = PERTURBATIONS["spelling"](text, random.Random(2), rate=0.25)
    assert out != text and 0.1 < meta["achieved_rate"] < 0.35


def test_code_mix_rate_and_output_is_latin():
    out, meta = PERTURBATIONS["code_mix"](SENT, random.Random(5), rate=0.25)
    assert all(ord(c) < 0x0900 for c in out)
    assert "government le" in out or "team le" in out or meta["english_words"] >= 1
    assert meta["achieved_rate"] <= 0.25 + 1e-9


def test_romanize_perturbation_is_latin():
    out, _ = PERTURBATIONS["romanize"](SENT, random.Random(1))
    assert out and all(ord(c) < 0x0900 for c in out)


# ------------------------------------------------------------------------- models
def test_prompted_llm_parses_labels_and_counts_failures():
    answers = iter(["खेलकुद", "I think it is राजनीति.", "no idea"])
    m = PromptedLLM(lambda prompt: next(answers), ["राजनीति", "खेलकुद"])
    probs = m.predict_proba(["a", "b", "c"])
    assert probs[0] == {"राजनीति": 0.0, "खेलकुद": 1.0}
    assert probs[1]["राजनीति"] == 1.0
    assert probs[2] == {"राजनीति": 0.5, "खेलकुद": 0.5} and m.unparsed == 1


# ------------------------------------------------------------------------ runner
def test_runner_end_to_end_on_the_bundled_sample(tmp_path):
    cfg = {
        "name": "unit", "dataset": {"path": "data/samples/news_sample.csv", "label_quality": "sample"},
        "split": {"ratios": [0.7, 0.0, 0.3], "seed": 1},
        "models": [{"type": "tfidf_baseline"}],
        "conditions": [{"name": "clean"}, {"name": "preeti", "perturbation": "preeti"},
                       {"name": "romanized", "perturbation": "romanize"}],
        "normalization_variants": ["none", "full", "ablate:legacy"],
        "perturbation_seeds": [1, 2], "bootstrap": 50,
    }
    res, errors = evaluate(cfg, log=lambda *a: None)
    r = res["results"]["tfidf-lr"]
    assert set(r) == {"clean", "preeti", "romanized"}
    assert r["preeti"]["variants"]["none"]["n_seeds"] == 2 and r["preeti"]["variants"]["ablate:legacy"]["n_seeds"] == 1
    # Preeti is recovered by the legacy step; without it the text stays gibberish
    assert r["preeti"]["variants"]["full"]["macro_f1"] >= r["preeti"]["variants"]["ablate:legacy"]["macro_f1"]
    assert r["preeti"]["circular"] is True and r["clean"]["circular"] is False
    assert {t["comparison"] for t in res["tests"]} == {"perturbed: nepnorm vs none", "no nepnorm: clean vs perturbed"}
    assert all("p_holm" in t for t in res["tests"])
    assert res["provenance"]["dataset"]["sha256"] and any("small test set" in w for w in res["warnings"])
    assert all(e["error_category"] == "" for e in errors)

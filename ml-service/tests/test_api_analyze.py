"""API tests for the 0.2 endpoints: /normalize, /analyze, and the upgraded /spellcheck and
/transliterate. Uses the real baselines through FastAPI's TestClient.

These check the CONTRACT (shapes, states, error handling), not model quality: the bundled
sentiment baseline is trained on 252 template-generated sentences (see
research/lab_notebook.md), so specific labels are deliberately not asserted.

Run:  pytest tests/test_api_analyze.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from app import analysis, config  # noqa: E402
from app.main import app  # noqa: E402
from app.schemas import ClassificationResponse, LabelScore  # noqa: E402

client = TestClient(app)
SENT_LABELS = {"सकारात्मक", "नकारात्मक", "तटस्थ"}


def test_normalize_returns_full_trace():
    r = client.post("/normalize", json={"text": "yo movie ekdam ramro cha"})
    assert r.status_code == 200
    body = r.json()
    assert [s["name"] for s in body["steps"]] == ["unicode", "legacy", "detect", "transliterate", "spell"]
    assert body["normalized"] == "यो movie एकदम राम्रो छ"
    assert body["detection"]["is_code_mixed"] is True
    assert body["total_ms"] >= 0


def test_normalize_disable_and_unknown_step():
    r = client.post("/normalize", json={"text": "yo movie", "disable": ["detect"]})
    assert r.status_code == 200 and r.json()["detection"] is None
    assert client.post("/normalize", json={"text": "x", "disable": ["nope"]}).status_code == 422


def test_analyze_contract():
    r = client.post("/analyze", json={"text": "service ekdam dhilo thiyo", "task": "sentiment"})
    assert r.status_code == 200
    b = r.json()
    assert b["model_input"] == b["normalization"]["normalized"]
    p = b["prediction"]
    assert p["label"] in SENT_LABELS and 0 <= p["confidence"] <= 1
    assert p["calibrated"] is False and isinstance(p["uncertain"], bool)
    assert b["without_normalization"]["label"] in SENT_LABELS
    assert isinstance(b["changed_by_normalization"], bool)
    assert b["explanation_method"] == "occlusion"
    for e in b["explanation"]:
        assert b["model_input"][e["start"]:e["end"]] == e["word"]
        assert e["direction"] in {"supports", "against"}
    assert {"normalize", "predict", "total"} <= b["timing_ms"].keys()


def test_analyze_news_and_without_normalization():
    r = client.post("/analyze", json={"text": "नेपाली टोलीले खेल जित्यो।", "task": "news",
                                      "normalize": False, "explain": False})
    b = r.json()
    assert r.status_code == 200 and b["normalization"] is None
    assert b["model_input"] == "नेपाली टोलीले खेल जित्यो।"
    assert b["without_normalization"] is None and b["explanation_method"] == "disabled"
    assert b["prediction"]["label"] in {"राजनीति", "खेलकुद", "प्रविधि", "अर्थतन्त्र", "मनोरञ्जन"}


def test_analyze_rejects_unknown_task_and_empty_text():
    assert client.post("/analyze", json={"text": "x", "task": "weather"}).status_code == 422
    assert client.post("/analyze", json={"text": ""}).status_code == 422


def test_uncertain_state_rules():
    def pred(scores):
        s = [LabelScore(label=l, score=v) for l, v in scores]
        return analysis.to_prediction(ClassificationResponse(
            label=s[0].label, confidence=s[0].score, scores=s, model="baseline"))

    low = pred([("a", config.UNCERTAIN_THRESHOLD - 0.01), ("b", 0.3), ("c", 0.2)])
    assert low.uncertain and "confidence" in low.uncertain_reason
    close = pred([("a", 0.52), ("b", 0.47), ("c", 0.01)])
    assert close.uncertain and "margin" in close.uncertain_reason
    sure = pred([("a", 0.9), ("b", 0.05), ("c", 0.05)])
    assert not sure.uncertain and sure.uncertain_reason is None


def test_spellcheck_keeps_old_shape_and_adds_details():
    b = client.post("/spellcheck", json={"text": "यो मेरो देस हो"}).json()
    assert b["engine"] == "nepnorm" and b["num_errors"] >= 1
    des = next(t for t in b["tokens"] if t["token"] == "देस")
    assert des["is_correct"] is False and des["suggestions"][0] == "देश"
    assert des["details"][0]["ops"] and des["details"][0]["cost"] == 0.4


def test_transliterate_is_code_mix_aware():
    b = client.post("/transliterate", json={"text": "yo movie ekdam ramro cha"}).json()
    assert b["output"] == "यो movie एकदम राम्रो छ" and b["kept_english"] == 1
    assert {c["from"] for c in b["changes"]} == {"yo", "ekdam", "ramro", "cha"}


def test_info_reports_pipeline_and_thresholds():
    b = client.get("/info").json()
    assert b["pipeline"][-1] == "spell" and b["nepnorm_version"]
    assert b["uncertain_threshold"] == config.UNCERTAIN_THRESHOLD

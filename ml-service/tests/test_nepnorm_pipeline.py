"""Tests for the nepnorm pipeline and CLI. Pure-Python, no ML deps.

Run:  pytest tests/test_nepnorm_pipeline.py   or   python tests/test_nepnorm_pipeline.py
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nepnorm import Pipeline, Script, normalize  # noqa: E402
from nepnorm.__main__ import main as cli_main  # noqa: E402


class Upper:
    name = "upper"

    def apply(self, text, ctx):
        ctx["seen"] = True
        return text.upper(), {"n": len(text)}


def test_default_steps_and_trace():
    r = normalize("मलाई yo phone मन पर्\u200dयो|")
    assert [s.name for s in r.steps] == ["unicode", "legacy", "detect", "transliterate", "spell"]
    uni, leg, det, tr, sp = r.steps
    assert not sp.changed
    assert not leg.changed and leg.details["lines_converted"] == []
    assert uni.enabled and uni.changed
    assert uni.details["zero_width_removed"] == 1 and uni.details["danda_fixed"] == 1
    assert not det.changed and det.details["is_code_mixed"] is True
    # 'yo' is Romanized Nepali -> यो; 'phone' is English -> kept
    assert tr.details["mode"] == "script-aware" and tr.details["kept_english"] == 1
    assert r.text == "मलाई यो phone मन पर्यो।"
    assert r.detection is not None and r.detection.text() == det.output


def test_disable_step_is_recorded_and_skipped():
    r = normalize("पर्\u200dयो", disable=["unicode"])
    assert r.steps[0].enabled is False and r.steps[0].output == r.steps[0].input
    assert r.text == "पर्\u200dयो"


def test_disable_detect_gives_no_detection():
    assert normalize("timro naam", disable=["detect"]).detection is None


def test_unknown_step_rejected():
    try:
        normalize("x", disable=["nope"])
    except ValueError as exc:
        assert "nope" in str(exc)
        return
    raise AssertionError("expected ValueError")


def test_custom_steps_share_context_in_order():
    p = Pipeline([Upper()])
    r = p.run("abc")
    assert r.text == "ABC" and r.steps[0].details == {"n": 3}
    assert r.steps[0].elapsed_ms >= 0


def test_duplicate_step_names_rejected():
    try:
        Pipeline([Upper(), Upper()])
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_result_serializes_to_json():
    d = normalize("yo movie ekdam ramro cha").to_dict()
    json.dumps(d, ensure_ascii=False)
    assert d["detection"]["dominant"] == Script.ROMAN_NEPALI.value
    assert d["detection"]["is_code_mixed"] is True
    assert {"original", "normalized", "steps", "detection"} <= d.keys()


def test_cli_json_output():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert cli_main(["--json", "kasto chha"]) == 0
    out = json.loads(buf.getvalue())
    assert out["normalized"] == "कस्तो छ"
    assert out["detection"]["counts"]["roman_nepali"] == 2


def test_cli_text_output():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cli_main(["yo movie ramro cha"])
    text = buf.getvalue()
    assert "movie/ENG" in text and "ramro/ROM" in text and "code-mixed: True" in text


def _run_all():
    fns = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"\nAll {len(fns)} nepnorm.pipeline tests passed.")


if __name__ == "__main__":
    _run_all()

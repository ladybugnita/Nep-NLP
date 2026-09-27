"""Normalize → predict → explain: the logic behind /normalize and /analyze.

Kept separate from the FastAPI layer so it is unit-testable and reusable by the eval
harness.
"""

from __future__ import annotations

import re
import time

from nepnorm import Pipeline, default_pipeline
from nepnorm.pipeline import DetectStep, LegacyStep, TransliterateStep, UnicodeStep

from . import config, registry
from .models.sentiment import highlight_polarity_words
from .schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    ClassificationResponse,
    ExplanationWord,
    NormalizeResponse,
    Prediction,
)

_WORD_RE = re.compile(r"[ऀ-ॣॱ-ॿ]+|[A-Za-z]+(?:'[A-Za-z]+)?")

# Transliteration only (no spell step): what /transliterate returns.
_TRANSLIT_PIPELINE = Pipeline([UnicodeStep(), LegacyStep(), DetectStep(), TransliterateStep()])


def normalize(text: str, disable: list[str] | tuple = ()) -> NormalizeResponse:
    t0 = time.perf_counter()
    result = default_pipeline().run(text, disable=disable)
    ms = (time.perf_counter() - t0) * 1000
    return NormalizeResponse(**result.to_dict(), total_ms=round(ms, 3))


def transliterate(text: str) -> dict:
    result = _TRANSLIT_PIPELINE.run(text)
    tr = next(s for s in result.steps if s.name == "transliterate")
    return {
        "input": text,
        "output": result.text,
        "engine": "nepnorm",
        "changes": tr.details.get("changes", []),
        "kept_english": tr.details.get("kept_english", 0),
    }


def _model(task: str):
    return registry.get_sentiment() if task == "sentiment" else registry.get_news()


def to_prediction(res: ClassificationResponse) -> Prediction:
    """Attach the 'uncertain' state (a-priori thresholds; scores are not calibrated)."""
    top = res.scores[0].score if res.scores else res.confidence
    second = res.scores[1].score if len(res.scores) > 1 else 0.0
    reason = None
    if top < config.UNCERTAIN_THRESHOLD:
        reason = f"confidence {top:.2f} < {config.UNCERTAIN_THRESHOLD:.2f}"
    elif top - second < config.UNCERTAIN_MARGIN:
        reason = f"top-2 margin {top - second:.2f} < {config.UNCERTAIN_MARGIN:.2f}"
    return Prediction(label=res.label, confidence=res.confidence, scores=res.scores,
                      model=res.model, uncertain=reason is not None, uncertain_reason=reason)


def occlusion(model, text: str, label: str, max_words: int) -> tuple[list[ExplanationWord], str]:
    """Importance of each word = drop in P(label) when that word is removed.

    Model-agnostic (works for the TF-IDF baseline and the transformer) and honest about
    what it measures: sensitivity of *this* model to *this* word, not linguistic truth.
    """
    spans = [(m.start(), m.end(), m.group()) for m in _WORD_RE.finditer(text)]
    if not spans:
        return [], "occlusion"
    if len(spans) > max_words:
        return [], f"skipped (more than {max_words} words)"
    variants = [text] + [(text[:s] + text[e:]).strip() or "." for s, e, _ in spans]
    probs = model.predict_proba_batch(variants)
    base = probs[0].get(label, 0.0)
    words = []
    for (s, e, w), p in zip(spans, probs[1:]):
        weight = base - p.get(label, 0.0)
        if abs(weight) >= 0.005:
            words.append(ExplanationWord(word=w, start=s, end=e, weight=round(weight, 4),
                                         direction="supports" if weight > 0 else "against"))
    words.sort(key=lambda x: -abs(x.weight))
    return words[:8], "occlusion"


def analyze(req: AnalyzeRequest) -> AnalyzeResponse:
    timing: dict[str, float] = {}
    t0 = time.perf_counter()
    norm = normalize(req.text, req.disable) if req.normalize else None
    timing["normalize"] = round((time.perf_counter() - t0) * 1000, 3)
    model_input = norm.normalized if norm else req.text

    model = _model(req.task)
    t1 = time.perf_counter()
    prediction = to_prediction(model.predict(model_input))
    timing["predict"] = round((time.perf_counter() - t1) * 1000, 3)

    raw = None
    if norm is not None:
        raw = to_prediction(model.predict(req.text)) if model_input != req.text else prediction

    explanation, method = [], "disabled"
    if req.explain:
        t2 = time.perf_counter()
        explanation, method = occlusion(model, model_input, prediction.label,
                                        config.EXPLAIN_MAX_WORDS)
        timing["explain"] = round((time.perf_counter() - t2) * 1000, 3)

    highlights = []
    if req.task == "sentiment":
        highlights = highlight_polarity_words(model_input, registry.get_lexicon())
    timing["total"] = round((time.perf_counter() - t0) * 1000, 3)

    return AnalyzeResponse(
        task=req.task,
        original=req.text,
        model_input=model_input,
        normalization=norm,
        prediction=prediction,
        without_normalization=raw,
        changed_by_normalization=(raw.label != prediction.label) if raw else None,
        explanation=explanation,
        explanation_method=method,
        highlights=highlights,
        timing_ms=timing,
    )

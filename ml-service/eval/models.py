"""Pluggable models for the harness: ``fit(texts, labels)`` + ``predict_proba(texts)``.

* ``tfidf_baseline``  — the app's own TF-IDF + LogReg pipeline, trained here on the train split
* ``hf_transformer``  — a fine-tuned Hugging Face checkpoint from disk (train it on Colab on
                        the SAME train split; see training/). Needs requirements-ml.txt.
* ``prompted_llm``    — zero-shot LLM via an injected ``complete(prompt) -> str`` function.
                        No provider is wired in (needs your API key): TODO(human). Its output
                        is a single label, so its "probabilities" are one-hot and its ECE is
                        not meaningful — flagged in the results.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Protocol


class Model(Protocol):
    name: str
    labels: list[str]

    def fit(self, texts: list[str], labels: list[str]) -> "Model": ...

    def predict_proba(self, texts: list[str]) -> list[dict[str, float]]: ...


class TfidfBaseline:
    def __init__(self, name: str = "tfidf-lr") -> None:
        self.name = name
        self.labels: list[str] = []
        self._clf = None

    def fit(self, texts, labels):
        from app.models.base import BaselineTextClassifier

        self._clf = BaselineTextClassifier().fit(list(texts), list(labels))
        self.labels = self._clf.labels
        return self

    def predict_proba(self, texts):
        return self._clf.predict_proba_batch(list(texts))


class HFTransformer:
    """Pre-trained checkpoint; ``fit`` is a no-op (fine-tuning happens on Colab)."""

    def __init__(self, model_dir: str, name: str | None = None) -> None:
        self.model_dir = Path(model_dir)
        self.name = name or self.model_dir.name
        self.labels: list[str] = []
        self._clf = None

    def fit(self, texts, labels):
        from app.models.base import TransformerTextClassifier

        self._clf = TransformerTextClassifier(self.model_dir).load()
        self.labels = self._clf.labels
        return self

    def predict_proba(self, texts):
        return self._clf.predict_proba_batch(list(texts))


PROMPT = ("Classify the Nepali text into exactly one of these labels: {labels}.\n"
          "Answer with the label only.\n\nText: {text}\nLabel:")


class PromptedLLM:
    def __init__(self, complete: Callable[[str], str], labels: list[str], name: str = "zero-shot-llm",
                 prompt: str = PROMPT) -> None:
        self.complete = complete
        self.labels = list(labels)
        self.name = name
        self.prompt = prompt
        self.unparsed = 0

    def fit(self, texts, labels):
        return self  # zero-shot

    def _parse(self, answer: str) -> str | None:
        hits = [(answer.find(l), l) for l in self.labels if l in answer]
        return min(hits)[1] if hits else None

    def predict_proba(self, texts):
        out = []
        for t in texts:
            label = self._parse(self.complete(self.prompt.format(labels=", ".join(self.labels), text=t)))
            if label is None:
                self.unparsed += 1
                out.append({l: 1 / len(self.labels) for l in self.labels})
            else:
                out.append({l: float(l == label) for l in self.labels})
        return out


def build(spec: dict) -> Model:
    kind = spec["type"]
    if kind == "tfidf_baseline":
        return TfidfBaseline(spec.get("name", "tfidf-lr"))
    if kind == "hf_transformer":
        return HFTransformer(spec["model_dir"], spec.get("name"))
    if kind == "prompted_llm":
        raise NotImplementedError(
            "prompted_llm needs a completion function (API client + key): TODO(human). "
            "Construct eval.models.PromptedLLM(complete=..., labels=...) in your own runner.")
    raise ValueError(f"unknown model type {kind!r}")


__all__ = ["Model", "TfidfBaseline", "HFTransformer", "PromptedLLM", "build", "PROMPT"]

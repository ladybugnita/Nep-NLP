"""The normalization pipeline: an ordered list of named, individually toggleable steps.

Every run returns a full trace (input/output/details/latency per step), which serves both
the ablation experiments (disable one step at a time) and the app's live "how it works" view.

Default order: ``unicode`` → ``legacy`` → ``detect`` → ``transliterate`` → ``spell``.
"""

from __future__ import annotations

import time
from functools import lru_cache
from typing import Iterable, Protocol

from .detect import _TOKEN_RE, ScriptDetector, default_detector
from .legacy import convert_legacy
from .spell import SpellCorrector, SpellPolicy, check_words
from .structs import NormalizationResult, Script, StepTrace
from .transliterate import Transliterator, contextual_override, default_transliterator
from .unicode import unicode_normalize


class Step(Protocol):
    name: str

    def apply(self, text: str, ctx: dict) -> tuple[str, dict]:
        """Return (new_text, details). May read/write shared state in ``ctx``."""
        ...


class UnicodeStep:
    name = "unicode"

    def apply(self, text: str, ctx: dict) -> tuple[str, dict]:
        return unicode_normalize(text)


class LegacyStep:
    """Converts lines typed in the legacy Preeti font to Unicode (runs before detection)."""

    name = "legacy"

    def apply(self, text: str, ctx: dict) -> tuple[str, dict]:
        return convert_legacy(text)


class DetectStep:
    """Tags every token with its script; stores the Detection in ``ctx['detection']``."""

    name = "detect"

    def __init__(self, detector: ScriptDetector | None = None) -> None:
        self._detector = detector

    def apply(self, text: str, ctx: dict) -> tuple[str, dict]:
        det = (self._detector or default_detector()).detect(text)
        ctx["detection"] = det
        dom = det.dominant
        return text, {
            "counts": det.counts(),
            "dominant": dom.value if dom else None,
            "is_code_mixed": det.is_code_mixed,
        }


class TransliterateStep:
    """Romanized Nepali -> Devanagari, code-mix aware.

    With a detection in ``ctx`` only tokens tagged Romanized Nepali are converted; English
    words (and Devanagari) are kept as typed. Without one (``detect`` disabled) every Latin
    word is converted — the "no script awareness" ablation.
    """

    name = "transliterate"

    def __init__(self, transliterator: Transliterator | None = None) -> None:
        self._t = transliterator

    def apply(self, text: str, ctx: dict) -> tuple[str, dict]:
        t = self._t or default_transliterator()
        det = ctx.get("detection")
        if det is not None and det.text() == text:
            mode = "script-aware"
            targets = [(tok.text, tok.script is Script.ROMAN_NEPALI) for tok in det.tokens]
        else:
            mode = "all-latin"
            targets = [(m.group(), m.lastgroup == "lat") for m in _TOKEN_RE.finditer(text)]

        explain = getattr(t, "explain", None)
        out, changes = [], []
        prev_word: str | None = None
        for tok, convert in targets:
            is_word = tok[:1].isalpha()
            if convert:
                ctx_dev = contextual_override(prev_word, tok) if explain else None
                if ctx_dev:
                    dev, source = ctx_dev, "context"
                else:
                    dev, source = explain(tok) if explain else (t.transliterate_word(tok), t.name)
                out.append(dev)
                changes.append({"from": tok, "to": dev, "source": source})
            else:
                out.append(tok)
            if is_word:
                prev_word = tok
            elif not tok.isspace():
                prev_word = None      # punctuation breaks the context
        return "".join(out), {
            "mode": mode,
            "transliterator": t.name,
            "converted": len(changes),
            "kept_english": sum(1 for tok in (det.words if mode == "script-aware" else [])
                                if tok.script is Script.ENGLISH),
            "changes": changes,
        }


class SpellStep:
    """Akshara-aware spelling correction of Devanagari words (conservative auto-fix)."""

    name = "spell"

    def __init__(self, corrector: SpellCorrector | None = None,
                 policy: SpellPolicy | None = None) -> None:
        self._corrector = corrector
        self._policy = policy

    def apply(self, text: str, ctx: dict) -> tuple[str, dict]:
        return check_words(text, self._corrector, self._policy)


class Pipeline:
    def __init__(self, steps: Iterable[Step]) -> None:
        self.steps = list(steps)
        names = [s.name for s in self.steps]
        if len(set(names)) != len(names):
            raise ValueError(f"duplicate step names: {names}")

    @classmethod
    def default(cls) -> "Pipeline":
        return cls([UnicodeStep(), LegacyStep(), DetectStep(), TransliterateStep(), SpellStep()])

    @property
    def step_names(self) -> list[str]:
        return [s.name for s in self.steps]

    def run(self, text: str, *, disable: Iterable[str] = ()) -> NormalizationResult:
        disabled = set(disable)
        unknown = disabled - set(self.step_names)
        if unknown:
            raise ValueError(f"unknown step(s) {sorted(unknown)}; available: {self.step_names}")

        ctx: dict = {}
        current = text
        traces: list[StepTrace] = []
        for step in self.steps:
            if step.name in disabled:
                traces.append(StepTrace(step.name, False, current, current))
                continue
            t0 = time.perf_counter()
            out, details = step.apply(current, ctx)
            ms = (time.perf_counter() - t0) * 1000
            traces.append(StepTrace(step.name, True, current, out, details, ms))
            current = out
        return NormalizationResult(text, current, traces, ctx.get("detection"))


@lru_cache(maxsize=1)
def default_pipeline() -> Pipeline:
    return Pipeline.default()


def normalize(text: str, *, disable: Iterable[str] = ()) -> NormalizationResult:
    """Run the default pipeline."""
    return default_pipeline().run(text, disable=disable)


__all__ = ["Step", "UnicodeStep", "LegacyStep", "DetectStep", "TransliterateStep", "SpellStep", "Pipeline", "default_pipeline", "normalize"]

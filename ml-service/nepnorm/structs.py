"""Shared data types for nepnorm: script tags, tokens, detections and pipeline traces."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from enum import Enum


class Script(str, Enum):
    """Token-level script / language tag."""

    DEVANAGARI = "devanagari"      # Nepali in Unicode Devanagari
    ROMAN_NEPALI = "roman_nepali"  # Nepali typed in Latin letters ("timro naam k ho")
    ENGLISH = "english"            # English words (e.g. in code-mixed text)
    OTHER = "other"                # whitespace, digits, punctuation, emoji, …


NEPALI_SCRIPTS = frozenset({Script.DEVANAGARI, Script.ROMAN_NEPALI})


@dataclass
class Token:
    """A span of the input. Tokens tile the text exactly: ''.join(t.text) == text."""

    text: str
    start: int
    end: int
    script: Script
    is_word: bool
    confidence: float = 1.0

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "start": self.start,
            "end": self.end,
            "script": self.script.value,
            "is_word": self.is_word,
            "confidence": round(self.confidence, 4),
        }


@dataclass
class Detection:
    """Result of script detection over a whole text."""

    tokens: list[Token]

    @property
    def words(self) -> list[Token]:
        return [t for t in self.tokens if t.is_word]

    def counts(self) -> dict[str, int]:
        c = Counter(t.script.value for t in self.words)
        return {s.value: c.get(s.value, 0) for s in Script if s is not Script.OTHER}

    @property
    def dominant(self) -> Script | None:
        """Most frequent word script (ties broken by enum order); None if no words."""
        words = self.words
        if not words:
            return None
        c = Counter(t.script for t in words)
        return max(Script, key=lambda s: (c.get(s, 0), -list(Script).index(s)))

    @property
    def is_code_mixed(self) -> bool:
        scripts = {t.script for t in self.words}
        return Script.ENGLISH in scripts and bool(scripts & NEPALI_SCRIPTS)

    def text(self) -> str:
        return "".join(t.text for t in self.tokens)

    def to_dict(self) -> dict:
        dom = self.dominant
        return {
            "tokens": [t.to_dict() for t in self.tokens],
            "counts": self.counts(),
            "dominant": dom.value if dom else None,
            "is_code_mixed": self.is_code_mixed,
        }


@dataclass
class StepTrace:
    """What one pipeline step did — powers the UI's live "how it works" view."""

    name: str
    enabled: bool
    input: str
    output: str
    details: dict = field(default_factory=dict)
    elapsed_ms: float = 0.0

    @property
    def changed(self) -> bool:
        return self.input != self.output

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "enabled": self.enabled,
            "input": self.input,
            "output": self.output,
            "changed": self.changed,
            "details": self.details,
            "elapsed_ms": round(self.elapsed_ms, 3),
        }


@dataclass
class NormalizationResult:
    original: str
    text: str
    steps: list[StepTrace]
    detection: Detection | None = None

    def to_dict(self) -> dict:
        return {
            "original": self.original,
            "normalized": self.text,
            "steps": [s.to_dict() for s in self.steps],
            "detection": self.detection.to_dict() if self.detection else None,
        }

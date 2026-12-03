"""nepnorm — script-aware normalization for real-world Nepali text.

    >>> from nepnorm import normalize
    >>> r = normalize("yo movie ekdam ramro cha")
    >>> r.detection.is_code_mixed
    True

Standalone: depends only on the Python standard library.
"""

from .detect import ScriptDetector, default_detector, detect_scripts
from .legacy import convert_legacy, preeti_to_unicode
from .pipeline import (
    DetectStep,
    LegacyStep,
    Pipeline,
    SpellStep,
    Step,
    TransliterateStep,
    UnicodeStep,
    default_pipeline,
    normalize,
)
from .romanize import romanize
from .transliterate import RuleTransliterator, SmartTransliterator, Transliterator
from .spell import SpellCorrector, SpellPolicy
from .structs import Detection, NormalizationResult, Script, StepTrace, Token
from .unicode import unicode_normalize

__version__ = "0.1.0"

__all__ = [
    "normalize",
    "Pipeline",
    "Step",
    "UnicodeStep",
    "LegacyStep",
    "TransliterateStep",
    "SpellStep",
    "SpellCorrector",
    "SpellPolicy",
    "Transliterator",
    "RuleTransliterator",
    "SmartTransliterator",
    "DetectStep",
    "default_pipeline",
    "ScriptDetector",
    "default_detector",
    "detect_scripts",
    "romanize",
    "preeti_to_unicode",
    "convert_legacy",
    "unicode_normalize",
    "Script",
    "Token",
    "Detection",
    "StepTrace",
    "NormalizationResult",
]

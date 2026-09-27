"""Pydantic request/response models."""

from __future__ import annotations

from pydantic import BaseModel, Field

class TextRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=20000, examples=["नेपालले खेल जित्यो।"])


class LabelScore(BaseModel):
    label: str
    score: float

class ClassificationResponse(BaseModel):
    label: str
    confidence: float
    scores: list[LabelScore]
    model: str  

class SuggestionDetail(BaseModel):
    text: str
    cost: float
    ops: list[str] = []


class TokenCheck(BaseModel):
    token: str
    is_correct: bool
    suggestions: list[str] = []
    # Added in 0.2 (nepnorm engine); older clients can ignore them.
    details: list[SuggestionDetail] = []
    source: str = "nepnorm"   # "nepnorm" | "edit-distance" (fallback) | "not-devanagari"


class SpellCheckResponse(BaseModel):
    tokens: list[TokenCheck]
    num_errors: int
    engine: str = "nepnorm"

class TranslationRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000)
    source: str = Field("ne", description="'ne' (Nepali) or 'en' (English)")
    target: str = Field("en", description="'ne' (Nepali) or 'en' (English)")


class TranslationResponse(BaseModel):
    translation: str
    source: str
    target: str
    model: str
    available: bool = True
    detail: str | None = None


# --- transliteration (Romanized Nepali -> Devanagari) --------------------------------

class TransliterationResponse(BaseModel):
    input: str
    output: str
    # Added in 0.2: code-mix-aware engine; English words are kept as typed.
    engine: str = "nepnorm"
    changes: list[dict] = []
    kept_english: int = 0


# --- nepnorm normalization + analysis (0.2) ------------------------------------------

STEP_NAMES = ("unicode", "legacy", "detect", "transliterate", "spell")


class NormalizeRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=20000,
                      examples=["yo movie ekdam ramro cha"])
    disable: list[str] = Field(default_factory=list,
                               description=f"pipeline steps to skip: {', '.join(STEP_NAMES)}")


class StepTraceModel(BaseModel):
    name: str
    enabled: bool
    input: str
    output: str
    changed: bool
    details: dict = {}
    elapsed_ms: float


class TokenTag(BaseModel):
    text: str
    start: int
    end: int
    script: str
    is_word: bool
    confidence: float


class DetectionModel(BaseModel):
    tokens: list[TokenTag]
    counts: dict[str, int]
    dominant: str | None
    is_code_mixed: bool


class NormalizeResponse(BaseModel):
    original: str
    normalized: str
    steps: list[StepTraceModel]
    detection: DetectionModel | None
    total_ms: float


class AnalyzeRequest(NormalizeRequest):
    task: str = Field("sentiment", pattern="^(sentiment|news)$")
    normalize: bool = Field(True, description="run nepnorm before the model")
    explain: bool = Field(True, description="compute occlusion explanation words")


class Prediction(BaseModel):
    label: str
    confidence: float
    scores: list[LabelScore]
    model: str
    uncertain: bool
    uncertain_reason: str | None = None
    calibrated: bool = False  # confidence is a raw model score until an ECE check


class ExplanationWord(BaseModel):
    word: str
    start: int          # span in the text the model saw (``model_input``)
    end: int
    weight: float       # drop in predicted-class probability when the word is removed
    direction: str      # "supports" | "against"


class AnalyzeResponse(BaseModel):
    task: str
    original: str
    model_input: str                 # text actually fed to the model
    normalization: NormalizeResponse | None
    prediction: Prediction
    without_normalization: Prediction | None  # same model on the raw input, for comparison
    changed_by_normalization: bool | None
    explanation: list[ExplanationWord]
    explanation_method: str
    highlights: list[dict] = []      # sentiment lexicon polarity words (sentiment only)
    timing_ms: dict[str, float]

class ToolStatus(BaseModel):
    name: str
    tier: str          
    ready: bool
    labels: list[str] | None = None


class InfoResponse(BaseModel):
    service: str
    version: str
    tools: list[ToolStatus]
    nepnorm_version: str | None = None
    pipeline: list[str] = []
    uncertain_threshold: float | None = None
    uncertain_margin: float | None = None

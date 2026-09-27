"""FastAPI entrypoint for the NepNLP ML service.

Exposes a small, language-agnostic JSON API consumed by the Java backend (and usable
directly from notebooks / curl). Interactive docs at /docs.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

import nepnorm

from . import analysis, config, registry
from .models.sentiment import highlight_polarity_words
from .models.spellcheck import check_text_nepnorm
from .schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    ClassificationResponse,
    InfoResponse,
    NormalizeRequest,
    NormalizeResponse,
    SpellCheckResponse,
    TextRequest,
    ToolStatus,
    TranslationRequest,
    TranslationResponse,
    TransliterationResponse,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    registry.warmup()
    nepnorm.normalize("warm up nepnorm: yo ramro cha, देस")  # load wordlist/indexes now
    yield


app = FastAPI(title=config.APP_TITLE, version=config.APP_VERSION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/info", response_model=InfoResponse)
def info() -> InfoResponse:
    news = registry.get_news()
    sent = registry.get_sentiment()
    spell = registry.get_spellchecker()
    trans = registry.get_translation()
    return InfoResponse(
        service=config.APP_TITLE,
        version=config.APP_VERSION,
        nepnorm_version=nepnorm.__version__,
        pipeline=nepnorm.default_pipeline().step_names,
        uncertain_threshold=config.UNCERTAIN_THRESHOLD,
        uncertain_margin=config.UNCERTAIN_MARGIN,
        tools=[
            ToolStatus(name="news", tier=news.tier, ready=news.ready, labels=news.labels),
            ToolStatus(name="sentiment", tier=sent.tier, ready=sent.ready, labels=sent.labels),
            ToolStatus(name="spellcheck",
                       tier="baseline" if spell.ready else "unavailable",
                       ready=spell.ready),
            ToolStatus(name="translation", tier=trans.tier, ready=trans.ready,
                       labels=["ne", "en"]),
        ],
    )


@app.post("/news/classify", response_model=ClassificationResponse)
def classify_news(req: TextRequest) -> ClassificationResponse:
    return registry.get_news().predict(req.text)


@app.post("/sentiment", response_model=ClassificationResponse)
def analyze_sentiment(req: TextRequest) -> ClassificationResponse:
    result = registry.get_sentiment().predict(req.text)
    return result


@app.post("/sentiment/explain")
def analyze_sentiment_explain(req: TextRequest) -> dict:
    """Sentiment + the polarity words that drove it (for the UI's 'why?' view)."""
    result = registry.get_sentiment().predict(req.text)
    highlights = highlight_polarity_words(req.text, registry.get_lexicon())
    return {**result.model_dump(), "highlights": highlights}


@app.post("/spellcheck", response_model=SpellCheckResponse)
def spellcheck(req: TextRequest) -> SpellCheckResponse:
    """Akshara-aware spell-check (nepnorm), edit-distance checker as fallback."""
    return check_text_nepnorm(req.text, fallback=registry.get_spellchecker())


@app.post("/translate", response_model=TranslationResponse)
def translate(req: TranslationRequest) -> TranslationResponse:
    return registry.get_translation().translate(req.text, req.source, req.target)


@app.post("/transliterate", response_model=TransliterationResponse)
def transliterate_ep(req: TextRequest) -> TransliterationResponse:
    """Romanized Nepali -> Devanagari, code-mix aware ('yo movie ramro cha' -> 'यो movie राम्रो छ')."""
    return TransliterationResponse(**analysis.transliterate(req.text))


@app.post("/normalize", response_model=NormalizeResponse)
def normalize_ep(req: NormalizeRequest) -> NormalizeResponse:
    """Run the nepnorm pipeline and return every step (for the 'how it works' view)."""
    _check_steps(req.disable)
    return analysis.normalize(req.text, req.disable)


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze_ep(req: AnalyzeRequest) -> AnalyzeResponse:
    """Normalize -> classify -> explain, plus the same model on the raw input for comparison."""
    _check_steps(req.disable)
    return analysis.analyze(req)


def _check_steps(disable: list[str]) -> None:
    unknown = set(disable) - set(nepnorm.default_pipeline().step_names)
    if unknown:
        raise HTTPException(status_code=422, detail=f"unknown pipeline step(s): {sorted(unknown)}")

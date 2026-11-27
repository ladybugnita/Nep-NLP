# NepNLP : a Nepali (नेपाली) Natural-Language Toolkit

> An open toolkit that brings four everyday NLP tools to Nepali, an under-served language:
> **news classification · sentiment analysis · spell-checking · machine translation**.
>
> Built as a full-stack system: **React** frontend, **Java / Spring Boot** API,
> **MongoDB** storage, and a **Python / Hugging Face** ML service.

<p align="center">
  <em>भाषा सबैका लागि : language technology for everyone.</em>
</p>

---

## Why this project

Most NLP tooling assumes English (or a handful of high-resource languages). Nepali, spoken
by ~33 million people, has very few ready-to-use, open tools. NepNLP is a small step toward
closing that gap.

## The four tools

| Tool | What it does | Input → Output |
|------|--------------|----------------|
| **News classifier** | Tags a Nepali article by topic | text → `राजनीति / खेलकुद / प्रविधि / …` |
| **Sentiment analyzer** | Detects opinion polarity | text → `सकारात्मक / नकारात्मक / तटस्थ` |
| **Spell-checker** | Flags & fixes misspellings | text → per-word suggestions |
| **Translator** | Nepali ↔ English | text → translated text |

Each tool ships with a **fast baseline** (works immediately, no GPU) and a path to a
**fine-tuned transformer** (trained on Colab) for higher accuracy.

## Architecture (at a glance)

```
  ┌───────────┐      ┌────────────────────┐      ┌──────────────┐
  │  React    │ ───► │  Java / Spring Boot│ ───► │   MongoDB    │
  │ (frontend)│ ◄─── │   (API + logic)    │ ◄─── │  (storage)   │
  └───────────┘      └─────────┬──────────┘      └──────────────┘
                               │ REST
                               ▼
                     ┌────────────────────┐
                     │  Python / FastAPI  │  ◄── Hugging Face models
                     │    (ML service)    │      
                     └────────────────────┘
```

## Quick start (one command)

Requires **Docker Desktop** only.

```bash
docker compose up --build
```

Then open:

- Frontend: <http://localhost:5173>
- Java API docs (Swagger): <http://localhost:8080/swagger-ui.html>
- ML service docs: <http://localhost:8000/docs>

> The ML service starts with lightweight **baselines** so everything works out of the box.
> Drop fine-tuned models into `ml-service/models_store/` to upgrade accuracy.

## Repository layout

```
.
├── ml-service/      Python + FastAPI + Hugging Face  (the NLP substance)
├── backend/         Java + Spring Boot  (REST API, auth, MongoDB orchestration)
├── frontend/        React + Vite  (UI)
├── docker-compose.yml
└── README.md
```

## Data & models

- Curated **sample data** lives in `ml-service/data/samples/` so the pipeline runs offline.
- The training and sample sentences (`ml-service/data/*.csv`, `ml-service/data/samples/`),
  the sentiment lexicon, the sample word list, the stopword list and the UI examples were
  **created and labelled for this project** (short example sentences, expanded with simple
  template variations). They are not copied from news sites or other external sources.

## Acknowledgements & Credits

### Models
- **Translation:** [NLLB-200 (distilled, 600M)](https://huggingface.co/facebook/nllb-200-distilled-600M)
  by Meta AI, licensed **CC-BY-NC 4.0** (non-commercial use only). NLLB Team et al.,
  *No Language Left Behind: Scaling Human-Centered Machine Translation*, arXiv, 2022.
  The model is downloaded at runtime and is not redistributed in this repository.
- **News classification (transformer):** fine-tuned from
  [Sakonii/distilbert-base-nepali](https://huggingface.co/Sakonii/distilbert-base-nepali),
  licensed **Apache-2.0**, which builds on DistilBERT (Sanh et al., 2019) and XLM-RoBERTa
  (Conneau et al., 2019). Fine-tuned weights are not included in this repository.

### Data
- **Spell-checker dictionary:** `ml-service/data/dictionaries/nepali_words.txt` is derived
  from the [Tesseract OCR `langdata`](https://github.com/tesseract-ocr/langdata) Nepali word
  list, licensed **Apache-2.0**. See
  [`NOTICE.md`](ml-service/data/dictionaries/NOTICE.md) for the changes made.
- **News evaluation data:** headlines and short summaries from the public RSS feeds of
  [Onlinekhabar](https://www.onlinekhabar.com) and [Ratopati](https://www.ratopati.com),
  collected with `ml-service/scripts/scrape_news.py` (which respects `robots.txt`) and used
  only for non-commercial research evaluation. All rights in that text remain with the
  publishers.

All third-party models and data remain under their original licenses. If you own any content
referenced here and would like it credited differently or removed, please open an issue.

### Built with
React, Vite, Spring Boot, MongoDB, FastAPI, Hugging Face Transformers, PyTorch and
scikit-learn. Thank you to their open-source communities.

## License

- **Code:** MIT (see `LICENSE`).
- **Project-created data:** the sentences and lexicons described above are released under the
  same MIT license as the code.
- **Third-party models and data:** these keep their own licenses (see *Acknowledgments &
  Credits*). In particular, the NLLB-200 translation model is **non-commercial only**, so
  running the translator commercially is not permitted, even though this code is MIT.

## Author

**Nita Dangol**

[GitHub](https://github.com/ladybugnita) · [LinkedIn](https://linkedin.com/in/nitadangol) · [Portfolio](https://nitadangol.com.np)


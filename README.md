# NepNLP : a Nepali (नेपाली) Natural-Language Toolkit

> I built NepNLP to bring four everyday NLP tools to Nepali, my language and an under-served one:
> **news classification · sentiment analysis · spell-checking · machine translation**.
>
> It's a full-stack system: a **React** frontend, a **Java / Spring Boot** API,
> **MongoDB** storage, and a **Python / Hugging Face** ML service.

<p align="center">
  <em>भाषा सबैका लागि : language technology for everyone.</em>
</p>

---

## Why this project

About 33 million people speak Nepali, my language. Yet when I started exploring NLP, I noticed
how little open data and tooling existed for it. Most NLP tools assume English or a handful of
other high-resource languages, so I decided to build something myself.

Honestly, the hardest part wasn't the code. It was finding enough labelled Nepali text to train
and test on, because most of what exists is scattered, small, or not openly available. NepNLP is
my small step toward closing that gap. भाषा सबैका लागि. Language technology for everyone. 

## The four tools

| Tool | What it does | Input → Output |
|------|--------------|----------------|
| **News classifier** | Tags a Nepali article by topic | text → `राजनीति / खेलकुद / प्रविधि / …` |
| **Sentiment analyzer** | Detects opinion polarity | text → `सकारात्मक / नकारात्मक / तटस्थ` |
| **Spell-checker** | Flags & fixes misspellings | text → per-word suggestions |
| **Translator** | Nepali ↔ English | text → translated text |

I gave every tool a **fast baseline** that works immediately on any laptop (no GPU needed),
plus a path to a **fine-tuned Hugging Face transformer** for higher accuracy. You can train one
yourself with the included Colab notebook.

## How well does it work?

I wanted an honest number, so I hand-labelled 100 real Nepali news articles twice, 12 days
apart (my agreement with myself: Cohen's κ = 0.62). On the 74 articles that belong to one of the
five topics:

| Model | Accuracy | Macro-F1 |
|-------|----------|----------|
| Baseline (TF-IDF + character n-grams) | 73.0% | 0.683 |
| Fine-tuned transformer (distilbert-base-nepali) | 74.3% | 0.718 |

That's much lower than the 96.3% the transformer scores on automatically labelled held-out data,
and I think the hand-labelled number is the one to trust. The biggest weakness is economy and
technology news being mistaken for politics. The full story, including my labelling rules and the
limitations, is in my [technical report](report/nepnlp_report.md) ([PDF download](report/nepnlp_report.pdf?raw=true)).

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

> The ML service starts with lightweight **baselines**, so everything works out of the box and
> offline with sample data. Drop fine-tuned models into `ml-service/models_store/` to upgrade accuracy.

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
  **created and labelled by me for this project** (short example sentences, expanded with simple
  template variations). They are not copied from news sites or other external sources.

## Acknowledgements & Credits

Because Nepali has so little open data, I relied on the generosity of many people and projects.
Thank you to all of them.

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
- **News training and evaluation data:** headlines and short summaries from the public RSS feeds of
  [Onlinekhabar](https://www.onlinekhabar.com) and [Ratopati](https://www.ratopati.com),
  collected with `ml-service/scripts/scrape_news.py` (which respects `robots.txt`) and used
  only for non-commercial research (training the transformer and evaluating both models). This
  text is not included in this repository. All rights in it remain with the publishers.

All third-party models and data remain under their original licenses. If you own any content
referenced here and would like it credited differently or removed, please open an issue.

### Built with
React, Vite, Spring Boot, MongoDB, FastAPI, Hugging Face Transformers, PyTorch and
scikit-learn. Thank you to their open-source communities.

### How I built it
The idea for NepNLP, the labelling rules and every hand-labelled gold-set label are my own. An AI
assistant (Claude, by Anthropic) helped me with parts of the code.

## Get involved
This is just the beginning, and I'd love to grow NepNLP with others who care about Nepali
language tech, especially around datasets and model evaluation. If you're a researcher,
developer, or organization working in this space, I'd be really happy to connect. Your honest
feedback, suggestions and critiques would mean a lot to me. 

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


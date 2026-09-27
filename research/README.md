# NepNLP — research track

> Status: **skeleton**. The showcase app is being built first (see the build plan in
> `lab_notebook.md`, 2026-09-27). This folder keeps the project paper-ready.

## Research question
How robust are Nepali text classification models to real-world textual variation —
Romanized Nepali, Nepali–English code-mixing, orthographic (spelling) errors, and
legacy-font (Preeti) encoding — and can a script-aware normalization pipeline recover the
lost performance?

## Hypotheses (fixed before any experiment; do not edit after seeing results)
- **H1.** Models trained on clean Devanagari text lose substantial macro-F1 on Romanized and
  code-mixed input, and pretrained multilingual transformers are not immune to this.
- **H2.** The drop differs by variation type (predicted: Romanized > code-mixed >
  orthographic errors) and by model family (TF-IDF vs MuRIL vs XLM-R vs a Nepali-specific
  model vs a zero-shot LLM).
- **H3.** A normalization pipeline (script detection → transliteration → orthographic
  correction → Unicode normalization) recovers a statistically significant share of the
  lost performance, at low latency cost.

Contradicting results are reported honestly.

## Planned contributions
- **C1 Dataset** — labelled Nepali sentiment data incl. *naturally occurring* Romanized /
  code-mixed examples, with datasheet and inter-annotator agreement.
- **C2 Benchmark** — "NepEval-Robust": controlled perturbations + a natural subset, with a
  runnable harness (`ml-service/eval/`).
- **C3 Method** — the script-aware normalization pipeline (`ml-service/nepnorm/`).
- **C4 Analysis** — which models break, where, and why (error taxonomy).

## Ground rules
No fabricated data, labels, metrics or citations. Human-only work is marked `TODO(human)`.
Every result logs dataset hash, model checkpoint, config and git commit.

## Files
| File | Status |
|------|--------|
| `related_work_queries.md` | skeleton — Step 10 |
| `experiment_plan.md` | skeleton — Step 10 |
| `lab_notebook.md` | in use |
| `self_review.md` | skeleton — Step 10 |

# Lab notebook

Dated, append-only entries. Record what was run, on what data (hash), with which commit,
and what was observed. Never edit past entries — add a correction entry instead.

Template:
```
## YYYY-MM-DD — <title>
- Commit:
- Data (path + sha256):
- Command:
- Observed:
- Decisions / next:
```

---

## 2026-09-27 — Baseline before showcase build (Step 0)
- Commit: `e9b9b44` (branch `main`)
- Test baseline (must keep passing):
  - ml-service: `pytest` → 19 passed (local venv, Python 3.14, latest sklearn/fastapi;
    Docker image uses Python 3.11 pins — to be verified in CI, Step 7)
  - backend: `mvn test` (JDK 17) → 3 tests, 0 failures (embedded Mongo)
  - frontend: `npm run build` → OK
- Data observations (important for honesty on the Evaluation page):
  - `ml-service/data/sentiment_train.csv`: 252 rows, 84 per class, **template-generated**
    (~42 base sentences × prefixes आज/हिजो/यहाँ/यस पटक/समग्रमा). Any random split leaks
    near-duplicates → metrics on it are not meaningful. Not to be reported.
  - `ml-service/data/news_train.csv`: keyword-rule (distant) labels, estimated ~85–90%
    precise per `scripts/make_gold_sample.py`. Usable only as **silver** labels.
  - `ml-service/data/gold/pool.csv`: 1,122 unlabelled items; no `gold.csv` yet.
  - `ml-service/models_store/` (incl. 256 MB news transformer) is git-ignored → deployment
    must fetch it from the HF Hub (Step 7).
- Decisions: build order per plan (nepnorm → app/deploy → annotation → eval → research
  skeleton → portfolio).

## 2026-09-27 — Step 1: nepnorm core (unicode + script detection)
- Commit: uncommitted on top of `e9b9b44`
- Built `ml-service/nepnorm/`: toggleable `Pipeline` with per-step trace; `unicode` step
  (NFC, zero-width removal, `|`→`।`); token-level script `detect` step; `romanize`
  (Devanagari→Latin, chat/strict schemes, seeded variants); CLI `python -m nepnorm`.
  `app/preprocessing.py` now imports its Unicode helpers from nepnorm (single source).
- Detector: lexicons (hand-curated v0) + char-trigram LLR (Nepali side trained on the
  wordlist romanized synthetically) + suffix cues + context. Weights hand-set, NOT fitted.
- Tests: `pytest` → 53 passed (19 pre-existing + 34 new).
- Observed: behavioural probes pass (OOV Nepali like "bhannubhayo" → Nepali; OOV English
  like "installation" → English). Weak margin on "pahad" (+0.24). No accuracy claimed.
- Latency (local, Py 3.14): import+first call ~120 ms; per call p50 0.22 ms / p95 0.23 ms.
- Next: TODO(human) token-level gold set for the detector (evaluated in Step 9).

## 2026-09-27 — Step 2: Preeti legacy-font detection + conversion
- Commit: uncommitted on top of `e9b9b44`
- Built `nepnorm/legacy.py` (key map + reordering rules: ि, reph, half+ा, vowel
  compositions; per-line detection by dictionary hit-rate / Latin-lexicon rate / signature
  chars), `LegacyStep` (pipeline order: unicode → legacy → detect), `nepnorm/metrics.py`.
- Moved `data/dictionaries/nepali_words.txt` (+ NOTICE) into `nepnorm/data/` (git mv;
  content hash unchanged); `app/config.py` points there.
- Verification status: key map written from knowledge of the Preeti layout; 22 hand-worked
  words convert as expected, but these are NOT independent evidence. No Preeti font on
  this machine, no human-typed samples yet → no accuracy claimed.
- Human data plan: `data/nepnorm_gold/preeti_prompts.txt` (30 self-written sentences, one
  per conversion rule) for Preeti typists; results into `preeti_gold.csv`;
  `python scripts/eval_preeti.py`. Font check: `scripts/preeti_font_check.py --font …`.
- Tests: `pytest` → 65 passed. Latency: see nepnorm/README.md.

## 2026-09-27 — Step 3: Romanized → Devanagari transliteration, code-mix aware
- Commit: uncommitted on top of `e9b9b44`
- Moved rule engine `app/transliterate.py` → `nepnorm/translit_rules.py` (git mv; app
  re-exports it, behaviour unchanged). New `nepnorm/transliterate.py`:
  `SmartTransliterator` = lexicon (`data/roman_to_dev.tsv`, 219 hand-curated entries, every
  value checked to be pure Devanagari — caught one typo) → prefix-pruned beam search over
  ambiguous readings (a/ा, i/ी, u/ू, t/ट, d/ड, n/ण/ं/ँ, s/श/ष, b/व, ch/छ, x/छ, omitted
  inherent vowel, final halant) against the 15k wordlist → suffix splitting
  (nepal+ko, gaun+ma) → rules. `TransliterateStep`: script-aware (only Romanized-Nepali
  tokens) or all-latin when `detect` is disabled (ablation).
- Property test: beam's default path == original rule engine on 4,000 romanized words.
- Dev probe (35 words I chose, also used while developing → biased, NOT a result):
  29/35 matched my expected spelling. Failures: pani (ambiguous), bidyalaya/dudh
  (non-standard spelling in wordlist wins), garchhan (halant), aausadhi (diphthong parse),
  hospital (English — pipeline keeps it anyway).
- Human data plan: `data/nepnorm_gold/translit_prompts.txt` (40 self-written casual
  sentences) → volunteers type them as on their phones → `translit_gold.csv` →
  `python scripts/eval_transliteration.py` (5-system ablation).
- Tests: `pytest` → 79 passed. Latency: see nepnorm/README.md.

## 2026-09-27 — Step 4: akshara-aware spelling correction + packaging
- Commit: see git log (branch `feature/nepnorm`)
- Built `nepnorm/akshara.py` (segmentation; round-trips on 5,000 wordlist words) and
  `nepnorm/spell.py`: weighted edits ≤ 2 — confusions from `data/confusions.tsv`
  (hand-set costs: इ/ई, उ/ऊ, श/ष/स, ब/व, ँ/ं, ण/न, ृ/्रि, …) + akshara ops (vowel sign,
  nasal add/remove/move, halant join/split, final halant, delete, swap, consonant sub);
  known = wordlist or stem + postposition/auxiliary. `SpellStep` auto-fixes only when
  best cost ≤ 0.45 and margin ≥ 0.2; else flags with suggestions.
- Unicode step now also folds ा+े → ो, ा+ै → ौ (visually identical sequences).
- Finding: the wordlist contains non-standard spellings (पुर्व, दुध, हरु) → accepted
  as known; not flagged. Documented, not "fixed" by guessing.
- Tuning probe (18 errors I chose — biased): 16/18 top-1 after tuning.
- Measured on self-written correct prompt text: 8.0 % of 312 words flagged unknown;
  0/70 sentences changed by auto-fix (indicative only — author-written text).
- Bug found + fixed: ZWJ split words so a fragment got "corrected"; spell now keeps
  ZWJ/ZWNJ inside words. Added a source-hygiene test: no literal invisible chars in code.
- Packaging: `ml-service/pyproject.toml` (nepnorm only); wheel built and installed into a
  clean venv; `nepnorm` CLI and bundled data work.
- Human data plan: dictation method → `data/nepnorm_gold/spell_gold.csv` →
  `python scripts/eval_spell.py`.
- Tests: `pytest` → 95 passed.

## 2026-09-27 — Step 5: API integration (ML service + Spring Boot)
- ML service 0.2.0: `/normalize`, `/analyze` (trace + prediction with `uncertain` state
  [a-priori threshold 0.5 / margin 0.1, `calibrated: false`] + raw-input prediction +
  occlusion explanation + timings); `/spellcheck` → nepnorm engine (old response fields
  kept, `details`/`source`/`engine` added; edit-distance checker as fallback);
  `/transliterate` → code-mix aware. Backend: `/api/normalize`, `/api/analyze` (persisted
  as tool `analyze:<task>`), DTOs snake_case, request validation.
- **Finding (data, not code):** "yo movie ekdam ramro cha" (positive) → नकारात्मक 0.63.
  Occlusion: एकदम alone pushes +0.54 toward negative. In `sentiment_train.csv` एकदम occurs
  only in 6 negative rows (template copies). Spurious correlation from template data.
  NOT patched (no data edits, no model tuning to hide it) — needs the real dataset.
- Normalization visibly changes predictions on Romanized/Preeti input (raw input →
  तटस्थ ~0.37 "uncertain"; normalized → confident label). Illustrative only; no metric.
- Fixes from the probe: "ma" after a noun → मा (context rule); news loanwords added to
  English lexicon (budget, parliament, …; LM rebuilt); first-person verb forms in lexicon.
- Pre-existing issue found: backend fails to START without MongoDB
  (`auto-index-creation: true`). Relevant for free-tier deploy → Step 7.
- Tests: ML 105 passed; backend 11 passed (3 pre-existing + 8 new, incl. contract tests
  against captured real ML responses). End-to-end Java → Python verified locally.
- Perf: docs/PERFORMANCE.md (cold start 5.5 s; /analyze p50 21 ms / p95 40 ms, local).

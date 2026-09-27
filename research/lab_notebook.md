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

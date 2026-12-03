# nepnorm — script-aware normalization for real-world Nepali text

Nepali online is written in Devanagari, in Latin letters ("timro naam k ho"), mixed with
English ("yo movie ekdam ramro cha"), with inconsistent spelling, and sometimes in legacy
fonts (Preeti). `nepnorm` turns that into clean text a model can use, and **explains every
step it took**.

Standalone: standard library only. Lives in `ml-service/` alongside the app, which imports it.

```bash
pip install ./ml-service        # installs the nepnorm package + `nepnorm` CLI (not the app)
```

## Status

Pipeline order: `unicode` → `legacy` → `detect` → `transliterate` → `spell`.

| Step | Module | Status |
|------|--------|--------|
| `unicode` — NFC, zero-width removal, `\|` → `।`, ा+े → ो | `unicode.py` | ✅ |
| `detect` — token script: Devanagari / Romanized Nepali / English / other | `detect.py` | ✅ (not yet evaluated on gold data) |
| `legacy` — Preeti detection + conversion → Unicode | `legacy.py` | ✅ key map **not yet verified** against the font or human-typed text |
| `transliterate` — Romanized → Devanagari, code-mix aware (lexicon → dictionary search → suffix split → rules) | `transliterate.py`, `translit_rules.py` | ✅ (not yet evaluated on gold data) |
| `spell` — akshara-aware correction, configurable confusion model (`data/confusions.tsv`); auto-fixes only a single cheap, unambiguous confusion, otherwise flags with suggestions | `spell.py`, `akshara.py` | ✅ (not yet evaluated on real misspellings) |

Also: `metrics.py` (CER, exact match, word accuracy for gold sets); `romanize.py` (Devanagari → chat-style Latin, with seeded spelling variants), used to
train the detector and, later, to generate Romanization perturbations.

## Use

```python
from nepnorm import normalize

r = normalize("मलाई yo phone मन पर्‍यो|")
normalize("d]/f] b]z g]kfn xf] .").text   # Preeti -> 'मेरो देश नेपाल हो ।'
r.text                          # 'मलाई यो phone मन पर्यो।'
normalize("yo movie ekdam ramro cha").text  # 'यो movie एकदम राम्रो छ' (English kept)
r.detection.is_code_mixed       # True
[(t.text, t.script.value) for t in r.detection.words]
r.to_dict()                     # full per-step trace (JSON-serializable)

normalize("…", disable=["unicode"])   # ablation: skip a step
normalize("…", disable=["detect"])    # ablation: transliterate every Latin word
normalize("मेरो देस सुन्दर छ").text        # 'मेरो देश सुन्दर छ' (स→श, cost 0.4)

from nepnorm import SpellCorrector
SpellCorrector().suggest("सिक्षा")[0]   # Suggestion(text='शिक्षा', cost=0.4, ops=('स→श (sibilants)',))
```

```bash
# from ml-service/
python -m nepnorm "yo movie ekdam ramro cha"
python -m nepnorm --json "kasto chha hajur"
python -m nepnorm --disable unicode "timro naam k ho"
```

## How script detection works

Latin words get a log-odds score (Nepali > 0 > English) combining: hand-curated lexicons
(`data/roman_nepali.txt`, `data/english_common.txt`), a character-trigram likelihood ratio,
morphology cues (-chha/-eko/-haru vs -tion/-ing/-ness, acronyms) and sentence context. See
the docstring of `detect.py`.

The Romanized-Nepali character model is trained on the project's Devanagari wordlist
romanized by `romanize.py` — i.e. **synthetic** romanization. Weights are hand-set, not
fitted. **No accuracy figure is claimed** until it is measured on a human-labelled token
gold set.

Rebuild the character model after editing a lexicon or the wordlist (a test enforces this):

```bash
python -m nepnorm.lm_build
```

## Measured (2026-09-27, local Windows laptop, Python 3.14, full default pipeline)

- import + first call: ~160–280 ms (wordlist, detector model, dictionary prefix index)
- memory for wordlist + prefix index: ~5.5 MB
- `normalize()` per short sentence (n = 500 each, per-word caches warm): code-mixed
  Romanized p50 0.40 / p95 0.69 ms; Devanagari with typos p50 0.13 / p95 0.20 ms;
  clean Devanagari p50 0.08 / p95 0.13 ms; Preeti p50 0.13 / p95 0.20 ms
- uncached spelling suggestion for one unknown word: 0.4–3 ms when a cheap fix exists,
  up to ~31 ms when the two-edit search runs
- spell false alarms on correct text: 8.0 % of 312 words in the self-written prompt
  sentences are *flagged* as unknown (mostly verb inflections); **0 of 70 sentences were
  changed** by auto-fix. Author-written text, so indicative only.

## Known limitations

- Hand-set detector weights; lexicons are v0 and need native-speaker review.
- Words spelled identically in both languages (`man`, `u`) are decided by context only.
- Preeti key map written from knowledge of the layout; verify with
  `scripts/preeti_font_check.py` (real font) and `data/nepnorm_gold/` (human-typed text).
  Alt-code (`EXTENDED`) keys are lower-confidence. Other legacy fonts (Kantipur,
  Sagarmatha) are not supported.
- Legacy detection is per line; a single short Preeti word on its own line may be missed.
- Spelling: the wordlist (web corpus) contains non-standard spellings (पुर्व, दुध, हरु),
  which are accepted as known. Verb inflections missing from the list get flagged (not
  changed). Confusion costs are hand-set.
- Transliteration: genuinely ambiguous words (`pani` = पनि "also" / पानी "water") get
  the more common reading — no sentence context yet. The dictionary contains some
  non-standard spellings (बिद्यालय, दुध), which can win over the standard form.
  Vowel sequences the rule engine parses as diphthongs (`aausadhi`) can fail. Lexicon v0
  needs review. Evaluate with `scripts/eval_transliteration.py` on human-typed data.

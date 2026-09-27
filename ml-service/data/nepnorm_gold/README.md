# nepnorm gold sets (human-made — never generated)

Sections: Preeti (below), Transliteration (further down).

| File | What | Status |
|------|------|--------|
| `preeti_prompts.txt` | 30 Devanagari sentences to be typed in Preeti, each exercising a conversion rule | ready |
| `preeti_gold.csv` | human-typed Preeti ↔ correct Unicode pairs | **TODO(human)** — empty |

## How to collect Preeti samples (no copying from websites)

1. Find 1–3 people who type in Preeti (office staff, teachers, older relatives) — or type
   them yourself with the Preeti font installed.
2. Give them `preeti_prompts.txt`. They type each sentence in Word/LibreOffice with the
   **Preeti** font and check it looks identical to the prompt.
3. Save as `.txt` (or copy the text out of the .docx) — the saved characters are the Preeti
   encoding, e.g. नेपाल is stored as `g]kfn`.
4. Add one row per sentence to `preeti_gold.csv`:
   - `id` — running number; `prompt_id` — P01…P30
   - `preeti` — exactly what they typed (keep it verbatim, even typos)
   - `unicode` — the prompt sentence (fix it if they deliberately typed something else)
   - `typed_by` — an anonymous ID (T1, T2…), never a name; `source` — `typed-for-nepnlp`
5. Only with their consent: tell them it becomes part of an openly published test set.

Then run (from `ml-service/`):

```bash
python scripts/eval_preeti.py
```

## Transliteration gold set (Romanized → Devanagari)

| File | What | Status |
|------|------|--------|
| `translit_prompts.txt` | 40 casual sentences (some code-mixed) | ready |
| `translit_gold.csv` | how real people type them in Latin letters ↔ Devanagari | **TODO(human)** — empty |

1. Ask 3–5 volunteers (friends, classmates — ideally different ages/regions) to type each
   prompt **the way they would on their phone**. Don't correct them: `k xa`, `kasto chha`,
   `kasto cha` are all valid data. Different typists → different spellings → a fair test.
2. One row per typed sentence in `translit_gold.csv`:
   - `roman` — exactly what they typed
   - `devanagari` — the prompt; keep English words in Latin letters *as the typist wrote
     them* (if they typed `fon`, decide whether that is English "phone" and note it)
   - `typed_by` — anonymous ID (V1, V2…); `source` — `typed-for-nepnlp`
3. Target: ≥ 200 rows (40 prompts × 5 typists). Get consent for open publication.

```bash
python scripts/eval_transliteration.py     # compares rule / +lexicon / +dictionary / full / pipeline
```

## Spelling gold set (real misspellings)

| File | What | Status |
|------|------|--------|
| `spell_gold.csv` | naturally occurring misspelled word ↔ correct word (+ sentence) | **TODO(human)** — empty |

Why real errors: the corrector's confusion model (`nepnorm/data/confusions.tsv`) was written
by hand, so testing it on errors *generated from that same model* would be circular.

**Dictation method (no copying):**
1. One person reads the Devanagari prompts in `translit_prompts.txt` / `preeti_prompts.txt`
   aloud; 3–5 volunteers type them **in Devanagari** (phone or computer keyboard), at
   normal speed, without checking.
2. Compare each typed sentence with the prompt. For every word that differs, add a row:
   `misspelled` = what they typed, `correct` = the prompt word, `sentence` = their typed
   sentence, `typed_by` = V1…, `source` = `dictation-for-nepnlp`.
3. Also note correctly typed words: the script measures false alarms on the prompts too.

```bash
python scripts/eval_spell.py
```

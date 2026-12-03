"""Evaluate Romanized -> Devanagari on the HUMAN-typed gold set, with an ablation.

Systems compared (same gold rows, same metrics):

    rule                     original rule engine, every Latin word
    rule+lexicon             + shorthand/common-word lexicon
    rule+dictionary          + dictionary-guided search (no lexicon)
    rule+lexicon+dictionary  full transliterator, every Latin word (no script detection)
    pipeline                 full nepnorm pipeline: detection keeps English words as typed

References keep English words in Latin letters, so "pipeline" vs
"rule+lexicon+dictionary" measures what script detection adds on code-mixed text.

    python scripts/eval_transliteration.py
    python scripts/eval_transliteration.py --out results/transliteration.json
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from nepnorm import Pipeline, RuleTransliterator, SmartTransliterator  # noqa: E402
from nepnorm.metrics import cer, exact_match, word_accuracy  # noqa: E402
from nepnorm.pipeline import TransliterateStep, UnicodeStep, default_pipeline  # noqa: E402
from scripts._provenance import provenance  # noqa: E402

DEFAULT_GOLD = ROOT / "data" / "nepnorm_gold" / "translit_gold.csv"


def systems() -> dict:
    def all_latin(t):
        p = Pipeline([UnicodeStep(), TransliterateStep(t)])  # no detection step
        return lambda s: p.run(s).text

    return {
        "rule": all_latin(RuleTransliterator()),
        "rule+lexicon": all_latin(SmartTransliterator(use_dictionary=False)),
        "rule+dictionary": all_latin(SmartTransliterator(use_lexicon=False)),
        "rule+lexicon+dictionary": all_latin(SmartTransliterator()),
        "pipeline": lambda s: default_pipeline().run(s).text,
    }


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--gold", type=Path, default=DEFAULT_GOLD)
    ap.add_argument("--out", type=Path, default=None, help="write JSON result here")
    ap.add_argument("--show-failures", type=int, default=10, help="per system")
    args = ap.parse_args()

    with open(args.gold, encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("roman") or "").strip()]
    if not rows:
        print(f"No gold rows in {args.gold} yet — see data/nepnorm_gold/README.md (TODO(human)).")
        return 1

    refs = [r["devanagari"] for r in rows]
    result = {
        "task": "roman_to_devanagari",
        "n": len(rows),
        "typists": len({r.get("typed_by", "") for r in rows}),
        "prompts": len({r.get("prompt_id", "") for r in rows}),
        "systems": {},
        "provenance": provenance(args.gold),
    }
    print(f"n={result['n']}  typists={result['typists']}  prompts={result['prompts']}\n")
    print(f"{'system':<25} {'CER':>7} {'word_acc':>9} {'exact':>7}")
    for name, fn in systems().items():
        preds = [fn(r["roman"]) for r in rows]
        res = {
            "cer": cer(preds, refs),
            "word_accuracy": word_accuracy(preds, refs),
            "exact_match": exact_match(preds, refs),
            "failures": [{"id": r["id"], "roman": r["roman"], "expected": ref, "got": p}
                         for r, p, ref in zip(rows, preds, refs) if p.strip() != ref.strip()],
        }
        result["systems"][name] = res
        print(f"{name:<25} {res['cer']:>7.4f} {res['word_accuracy']:>9.3f} {res['exact_match']:>7.3f}")

    for name, res in result["systems"].items():
        if res["failures"] and args.show_failures:
            print(f"\n--- {name}: first {args.show_failures} failures")
            for fl in res["failures"][: args.show_failures]:
                print(f"  {fl['id']}: {fl['roman']}\n     expected {fl['expected']}\n     got      {fl['got']}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

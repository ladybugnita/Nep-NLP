"""Evaluate the spelling corrector on HUMAN misspellings (not generated ones).

Reports, over rows of data/nepnorm_gold/spell_gold.csv:
  detection   share of misspellings flagged as unknown
  top1/top5   correct word ranked first / in the first five suggestions
  auto_fix    share auto-corrected by the pipeline policy, and its precision
and, over every word of the prompt sentences (assumed correct), the false-alarm rate.

    python scripts/eval_spell.py [--out results/spell.json]
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from nepnorm.spell import SpellPolicy, check_words, default_corrector  # noqa: E402
from scripts._provenance import provenance  # noqa: E402

GOLD_DIR = ROOT / "data" / "nepnorm_gold"
DEFAULT_GOLD = GOLD_DIR / "spell_gold.csv"
PROMPTS = [GOLD_DIR / "translit_prompts.txt", GOLD_DIR / "preeti_prompts.txt"]
_DEV_WORD = re.compile(r"[ऀ-ॣॱ-ॿ]+")


def prompt_words() -> list[str]:
    words = []
    for p in PROMPTS:
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                sentence = re.sub(r"\[[^\]]*\]", "", line.split("\t", 1)[-1])  # drop [rule notes]
                words += _DEV_WORD.findall(sentence)
    return words


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--gold", type=Path, default=DEFAULT_GOLD)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    with open(args.gold, encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("misspelled") or "").strip()]
    sc, pol = default_corrector(), SpellPolicy()

    words = prompt_words()
    false_alarms = [w for w in words if len(w) > 1 and not sc.is_known(w)]
    result = {"task": "spelling_correction", "n": len(rows),
              "prompt_words": len(words),
              "false_alarm_rate": len(false_alarms) / len(words) if words else 0.0,
              "false_alarm_examples": sorted(set(false_alarms))[:30]}
    print(f"false alarms on {len(words)} prompt words: {result['false_alarm_rate']:.3f}")

    if not rows:
        print(f"No misspelling rows in {args.gold} yet — see data/nepnorm_gold/README.md (TODO(human)).")
        return 1

    flagged = top1 = top5 = auto = auto_ok = 0
    failures = []
    for r in rows:
        wrong, right = r["misspelled"].strip(), r["correct"].strip()
        sugg = [s.text for s in sc.suggest(wrong, k=5)]
        flagged += not sc.is_known(wrong)
        top1 += bool(sugg) and sugg[0] == right
        top5 += right in sugg
        out, d = check_words(wrong, sc, pol)
        if d["corrected"]:
            auto += 1
            auto_ok += out == right
        if not sugg or sugg[0] != right:
            failures.append({"id": r.get("id"), "misspelled": wrong, "correct": right, "suggestions": sugg})
    n = len(rows)
    result.update({"detection": flagged / n, "top1": top1 / n, "top5": top5 / n,
                   "auto_fix_rate": auto / n, "auto_fix_precision": auto_ok / auto if auto else None,
                   "provenance": provenance(args.gold), "failures": failures})
    print(f"n={n}  detection={result['detection']:.3f}  top1={result['top1']:.3f}  "
          f"top5={result['top5']:.3f}  auto_fix={result['auto_fix_rate']:.3f}  "
          f"precision={result['auto_fix_precision'] if auto else 'n/a'}")
    for fl in failures[:15]:
        print(f"  {fl['misspelled']} -> expected {fl['correct']}, got {fl['suggestions'][:3]}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

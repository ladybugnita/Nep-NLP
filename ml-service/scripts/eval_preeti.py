"""Evaluate Preeti -> Unicode conversion on the HUMAN-typed gold set.

Reports exact-match rate, character error rate (CER) and word accuracy, lists every
failure, and writes a JSON result with provenance (git commit, gold-file hash).

    python scripts/eval_preeti.py
    python scripts/eval_preeti.py --gold data/nepnorm_gold/preeti_gold.csv --out results/preeti.json
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from nepnorm.legacy import preeti_to_unicode, score_line  # noqa: E402
from nepnorm.metrics import cer, exact_match, word_accuracy  # noqa: E402
from scripts._provenance import provenance  # noqa: E402

DEFAULT_GOLD = ROOT / "data" / "nepnorm_gold" / "preeti_gold.csv"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--gold", type=Path, default=DEFAULT_GOLD)
    ap.add_argument("--out", type=Path, default=None, help="write JSON result here")
    args = ap.parse_args()

    with open(args.gold, encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("preeti") or "").strip()]
    if not rows:
        print(f"No gold rows in {args.gold} yet — see data/nepnorm_gold/README.md (TODO(human)).")
        return 1

    refs = [r["unicode"] for r in rows]
    preds = [preeti_to_unicode(r["preeti"]) for r in rows]
    detected = [score_line(r["preeti"]).is_legacy for r in rows]
    result = {
        "task": "preeti_to_unicode",
        "n": len(rows),
        "typists": len({r.get("typed_by", "") for r in rows}),
        "exact_match": exact_match(preds, refs),
        "cer": cer(preds, refs),
        "word_accuracy": word_accuracy(preds, refs),
        "detection_recall": sum(detected) / len(detected),
        "provenance": provenance(args.gold),
        "failures": [
            {"id": r["id"], "preeti": r["preeti"], "expected": ref, "got": p}
            for r, p, ref in zip(rows, preds, refs) if p.strip() != ref.strip()
        ],
    }

    print(f"n={result['n']} (typists={result['typists']})  exact={result['exact_match']:.3f}  "
          f"CER={result['cer']:.4f}  word_acc={result['word_accuracy']:.3f}  "
          f"detected_as_legacy={result['detection_recall']:.3f}")
    for fl in result["failures"]:
        print(f"  ✗ {fl['id']}: {fl['preeti']!r}\n      expected {fl['expected']}\n      got      {fl['got']}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

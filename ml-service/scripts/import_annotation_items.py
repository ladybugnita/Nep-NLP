"""Prepare collected texts for annotation and import them into /api/annotation.

Pipeline: anonymize → drop exact/near duplicates (keep the first of each cluster) → tag
the script with nepnorm (dominant script + code-mixed flag) → POST in chunks.

Input: CSV with a ``text`` column (optional ``source``, ``url``) or JSONL from
``datatools.collect``.

    python scripts/import_annotation_items.py --input data/raw/collected.jsonl --batch b1
    python scripts/import_annotation_items.py --input my.csv --dry-run --out prepared.json
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from datatools.anonymize import anonymize  # noqa: E402
from datatools.dedup import find_duplicates  # noqa: E402
from nepnorm import detect_scripts, unicode_normalize  # noqa: E402
from scripts._annotation_io import DEFAULT_API, api_post  # noqa: E402


def read_rows(path: Path) -> list[dict]:
    if path.suffix == ".jsonl":
        return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def prepare(rows: list[dict], batch: str | None = None, dedup_threshold: float = 0.8) -> tuple[list[dict], dict]:
    cleaned, removed = [], {}
    for r in rows:
        text = (r.get("text") or "").strip()
        if not text:
            continue
        text, counts = anonymize(unicode_normalize(text)[0])
        for k, v in counts.items():
            removed[k] = removed.get(k, 0) + v
        cleaned.append({**r, "text": text})
    ids = find_duplicates([r["text"] for r in cleaned], threshold=dedup_threshold)
    seen, items = set(), []
    for r, cid in zip(cleaned, ids):
        if cid in seen:
            continue
        seen.add(cid)
        det = detect_scripts(r["text"])
        dom = det.dominant
        items.append({"text": r["text"], "source": r.get("source"), "url": r.get("url"),
                      "script": dom.value if dom else "other", "code_mixed": det.is_code_mixed,
                      "batch": batch})
    stats = {"input_rows": len(rows), "non_empty": len(cleaned), "after_dedup": len(items),
             "near_or_exact_duplicates_dropped": len(cleaned) - len(items), "anonymized": removed}
    return items, stats


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--batch", default=None)
    ap.add_argument("--api", default=DEFAULT_API)
    ap.add_argument("--seed", type=int, default=42, help="shuffle seed for annotation order")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--out", type=Path, default=None, help="with --dry-run: write prepared items here")
    args = ap.parse_args()

    items, stats = prepare(read_rows(args.input), args.batch)
    print(json.dumps(stats, ensure_ascii=False))
    if args.dry_run:
        if args.out:
            args.out.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"wrote {len(items)} prepared item(s) to {args.out}")
        return 0
    imported = dup = 0
    for i in range(0, len(items), 500):
        r = api_post("/api/annotation/items", {"items": items[i:i + 500], "seed": args.seed + i}, args.api)
        imported += r["imported"]
        dup += r["duplicates_skipped"]
    print(f"imported {imported}, already present {dup}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

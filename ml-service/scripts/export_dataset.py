"""Build the labelled dataset from the annotation export: final labels → leakage-safe splits.

Final label per item:
  1. the adjudicated label, if any; else
  2. the label all (≥ ``--min-annotators``) non-skip annotators agree on; else excluded
     (unresolved disagreements are never guessed).

Then near-duplicate clusters (``datatools.dedup``) are kept inside one split, and splits
are stratified by label + script (``datatools.splits``). Writes
``<out>/<name>_{train,dev,test}.csv`` (text,label,script,source) and ``manifest.json`` with
counts and sha256 per file.

    python scripts/export_dataset.py --out data/annotated --name sentiment
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from datatools.dedup import find_duplicates  # noqa: E402
from datatools.splits import SPLITS, group_split  # noqa: E402
from scripts._annotation_io import DEFAULT_API, load_export  # noqa: E402
from scripts._provenance import file_sha256, git_commit  # noqa: E402

SKIP = "skip"
MIN_EVAL_N = 100  # below this a split is flagged as too small to report on


def final_label(item: dict, min_annotators: int = 2) -> tuple[str | None, str]:
    if item.get("adjudicated_label"):
        return item["adjudicated_label"], "adjudicated"
    labels = [a["label"] for a in item.get("annotations", []) if a["label"] != SKIP]
    if len(labels) >= min_annotators and len(set(labels)) == 1:
        return labels[0], "agreed"
    if not labels:
        return None, "unlabelled_or_skipped"
    return None, "unresolved" if len(set(labels)) > 1 else "too_few_annotators"


def build(export: list[dict], min_annotators: int = 2, seed: int = 42,
          ratios=(0.8, 0.1, 0.1)) -> tuple[list[dict], dict]:
    rows, why = [], Counter()
    for it in export:
        label, reason = final_label(it, min_annotators)
        why[reason] += 1
        if label:
            rows.append({"text": it["text"], "label": label, "script": it.get("script") or "other",
                         "source": it.get("source") or ""})
    groups = find_duplicates([r["text"] for r in rows])
    splits = group_split(list(range(len(rows))), group=lambda i: groups[i],
                         stratum=lambda i: (rows[i]["label"], rows[i]["script"]), ratios=ratios, seed=seed)
    for r, s in zip(rows, splits):
        r["split"] = s
    return rows, dict(why)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--file", type=Path, default=None, help="saved /api/annotation/export JSON")
    ap.add_argument("--api", default=DEFAULT_API)
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "annotated")
    ap.add_argument("--name", default="sentiment")
    ap.add_argument("--min-annotators", type=int, default=2)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    rows, why = build(load_export(args.file, args.api), args.min_annotators, args.seed)
    if not rows:
        print(f"No items with a final label yet ({why}). TODO(human): annotate + adjudicate.")
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    manifest = {"name": args.name, "seed": args.seed, "min_annotators": args.min_annotators,
                "label_resolution": why, "git_commit": git_commit(),
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "splits": {}}
    for split in SPLITS:
        part = [r for r in rows if r["split"] == split]
        path = args.out / f"{args.name}_{split}.csv"
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["text", "label", "script", "source"])
            w.writeheader()
            w.writerows({k: r[k] for k in ("text", "label", "script", "source")} for r in part)
        manifest["splits"][split] = {"file": path.name, "n": len(part), "sha256": file_sha256(path),
                                     "labels": dict(Counter(r["label"] for r in part)),
                                     "scripts": dict(Counter(r["script"] for r in part))}
        print(f"{split:<5} n={len(part):<5} labels={manifest['splits'][split]['labels']}")
    small = {s: v["n"] for s, v in manifest["splits"].items() if s != "dev" and v["n"] < MIN_EVAL_N}
    if small:
        manifest["warnings"] = [f"{s} split has only {n} items (< {MIN_EVAL_N}): too small for reportable results"
                                for s, n in small.items()]
    (args.out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"label resolution: {why}\nwrote {args.out / 'manifest.json'}")
    for w in manifest.get("warnings", []):
        print("WARNING:", w)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

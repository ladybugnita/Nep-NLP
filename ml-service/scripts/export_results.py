"""Publish evaluation result JSONs to the frontend's Evaluation page.

Copies every ``ml-service/results/*.json`` produced by the eval / perf scripts into
``frontend/public/results/`` and writes ``index.json``. The Evaluation page renders only
these files — no numbers are typed into the UI by hand.

    python scripts/export_results.py            # after running eval_*.py / measure_perf.py
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SRC = ROOT / "results"
DEFAULT_DEST = ROOT.parent / "frontend" / "public" / "results"


def kind_of(data: dict) -> str:
    if "task" in data:
        return data["task"]
    if "endpoints" in data and "cold_start_ms" in data:
        return "perf"
    return "unknown"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src", type=Path, default=DEFAULT_SRC)
    ap.add_argument("--dest", type=Path, default=DEFAULT_DEST)
    args = ap.parse_args()

    args.dest.mkdir(parents=True, exist_ok=True)
    for old in args.dest.glob("*.json"):
        old.unlink()
    entries = []
    for f in sorted(args.src.glob("*.json")) if args.src.exists() else []:
        data = json.loads(f.read_text(encoding="utf-8"))
        shutil.copyfile(f, args.dest / f.name)
        run_at = data.get("run_at") or (data.get("provenance") or {}).get("run_at")
        entries.append({"file": f.name, "kind": kind_of(data), "n": data.get("n"), "run_at": run_at})
        print(f"published {f.name} ({entries[-1]['kind']})")
    (args.dest / "index.json").write_text(json.dumps({"files": entries}, indent=2), encoding="utf-8")
    print(f"{len(entries)} result file(s) -> {args.dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

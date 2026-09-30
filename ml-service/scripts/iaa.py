"""Inter-annotator agreement (Cohen's kappa) from the annotation export.

For every pair of annotators: kappa + 95 % bootstrap CI over the items both labelled
(``skip`` excluded), overall and sliced by script type and by code-mixed vs not — lower
agreement on Romanized / code-mixed text would itself be a finding. Kappa is withheld for
slices with fewer than ``--min-n`` shared items.

    python scripts/iaa.py                                   # live from the API
    python scripts/iaa.py --file export.json --out results/iaa.json
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from datatools.kappa import agreement, confusion  # noqa: E402
from scripts._annotation_io import DEFAULT_API, load_export  # noqa: E402
from scripts._provenance import git_commit  # noqa: E402

SKIP = "skip"


def pairwise(export: list[dict], min_n: int = 10, n_boot: int = 2000) -> dict:
    annotators = sorted({a["annotator_id"] for it in export for a in it.get("annotations", [])})
    out = {}
    for x, y in itertools.combinations(annotators, 2):
        rows = []
        for it in export:
            by = {a["annotator_id"]: a["label"] for a in it.get("annotations", [])}
            if x in by and y in by and SKIP not in (by[x], by[y]):
                rows.append((by[x], by[y], it.get("script") or "unknown", bool(it.get("code_mixed"))))
        if not rows:
            continue
        a, b = [r[0] for r in rows], [r[1] for r in rows]
        res = {"overall": agreement(a, b, min_n, n_boot).to_dict(), "confusion": confusion(a, b)}
        for key, idx in (("by_script", 2), ("by_code_mixed", 3)):
            slices = {}
            for v in sorted({r[idx] for r in rows}, key=str):
                sub = [r for r in rows if r[idx] == v]
                slices[str(v).lower()] = agreement([r[0] for r in sub], [r[1] for r in sub], min_n, n_boot).to_dict()
            res[key] = slices
        out[f"{x}~{y}"] = res
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--file", type=Path, default=None, help="saved /api/annotation/export JSON")
    ap.add_argument("--api", default=DEFAULT_API)
    ap.add_argument("--min-n", type=int, default=10)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    export = load_export(args.file, args.api)
    pairs = pairwise(export, args.min_n)
    if not pairs:
        print("No items labelled by two annotators yet (TODO(human): annotate).")
        return 1
    blob = json.dumps(export, ensure_ascii=False, sort_keys=True).encode("utf-8")
    flags = Counter(f for it in export for a in it.get("annotations", []) for f in (a.get("flags") or []))
    result = {
        "task": "inter_annotator_agreement",
        "n": max(p["overall"]["n"] for p in pairs.values()),
        "items_total": len(export),
        "pairs": pairs,
        "flags": dict(flags),
        "provenance": {"git_commit": git_commit(), "data_file": str(args.file or "api:/api/annotation/export"),
                       "data_sha256": hashlib.sha256(blob).hexdigest(),
                       "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
    }
    for name, p in pairs.items():
        o = p["overall"]
        k = "n/a (too few)" if o["kappa"] is None else f"{o['kappa']:.3f} [{o['kappa_ci95'][0]:.3f}, {o['kappa_ci95'][1]:.3f}]"
        print(f"{name}: n={o['n']}  agreement={o['observed_agreement']:.3f}  kappa={k}")
        for s, v in p["by_script"].items():
            kk = "n/a" if v["kappa"] is None else f"{v['kappa']:.3f}"
            print(f"    script={s:<13} n={v['n']:<4} kappa={kk}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

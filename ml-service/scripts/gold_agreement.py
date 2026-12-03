"""Inter-annotator agreement for the news gold set (two people, two gold.csv files).

Workflow: two Nepali speakers label the SAME generated tool (tools/label_news.html), each in
their own browser profile (labels are kept in that browser's localStorage), and each
downloads their own gold.csv. Save them as e.g. data/gold/gold_a.csv and data/gold/gold_b.csv.

    python scripts/gold_agreement.py --a data/gold/gold_a.csv --b data/gold/gold_b.csv

Prints Cohen's kappa (+ 95 % bootstrap CI) over the items BOTH people labelled, and a label
confusion table. Only counts and labels are printed, never article text. It also writes, into
data/gold/ (git-ignored, because the rows contain third-party news text):

* gold_agreed.csv         items where both agree -> evaluate with
                          ``python scripts/eval_gold.py --gold data/gold/gold_agreed.csv``
* gold_disagreements.csv  items to adjudicate: fill in ``final_label``, then add them to the
                          agreed file if you want the full adjudicated set.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from datatools.kappa import agreement, confusion  # noqa: E402


def load_labels(path: Path) -> dict[str, tuple[str, str]]:
    """id -> (text, label) from a gold.csv written by the labelling tool (id,text,label)."""
    out: dict[str, tuple[str, str]] = {}
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rid = (r.get("id") or "").strip()
            lab = (r.get("label") or "").strip()
            if rid and lab:
                out[rid] = (r.get("text") or "", lab)
    return out


def compare(a: dict[str, tuple[str, str]], b: dict[str, tuple[str, str]],
            min_n: int = 10, n_boot: int = 2000) -> dict:
    shared = sorted(set(a) & set(b))
    la = [a[i][1] for i in shared]
    lb = [b[i][1] for i in shared]
    return {
        "labelled_by_a": len(a),
        "labelled_by_b": len(b),
        "labelled_by_both": len(shared),
        "agreement": agreement(la, lb, min_n=min_n, n_boot=n_boot).to_dict(),
        "confusion_a_rows_b_cols": confusion(la, lb),
        "agreed_ids": [i for i in shared if a[i][1] == b[i][1]],
        "disagreed_ids": [i for i in shared if a[i][1] != b[i][1]],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--a", type=Path, required=True, help="annotator A's gold.csv")
    ap.add_argument("--b", type=Path, required=True, help="annotator B's gold.csv")
    ap.add_argument("--out-dir", type=Path, default=Path("data/gold"))
    ap.add_argument("--min-n", type=int, default=10,
                    help="withhold kappa below this many shared items")
    ap.add_argument("--json", type=Path, default=None,
                    help="optional: also save the numbers (no text) as JSON")
    args = ap.parse_args()

    a, b = load_labels(args.a), load_labels(args.b)
    res = compare(a, b, min_n=args.min_n)
    ag = res["agreement"]

    print(f"labelled by A: {res['labelled_by_a']}   by B: {res['labelled_by_b']}   "
          f"by both: {res['labelled_by_both']}")
    print(f"observed agreement: {ag['observed_agreement']}")
    if ag["kappa"] is None:
        print(f"Cohen's kappa: withheld (fewer than {args.min_n} shared items)")
    else:
        print(f"Cohen's kappa: {ag['kappa']}  95% CI {ag['kappa_ci95']}  ({ag['interpretation']})")
    print("confusion (rows = A, cols = B):")
    for row, cols in sorted(res["confusion_a_rows_b_cols"].items()):
        print(f"  {row}: {dict(sorted(cols.items()))}")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    agreed_path = args.out_dir / "gold_agreed.csv"
    with open(agreed_path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "text", "label"])
        for i in res["agreed_ids"]:
            w.writerow([i, a[i][0], a[i][1]])
    dis_path = args.out_dir / "gold_disagreements.csv"
    with open(dis_path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "text", "label_a", "label_b", "final_label"])
        for i in res["disagreed_ids"]:
            w.writerow([i, a[i][0], a[i][1], b[i][1], ""])
    print(f"wrote {len(res['agreed_ids'])} agreed -> {agreed_path}")
    print(f"wrote {len(res['disagreed_ids'])} to adjudicate -> {dis_path}")

    if args.json:
        summary = {k: v for k, v in res.items() if k not in ("agreed_ids", "disagreed_ids")}
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"numbers saved -> {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Tests for the annotation scripts (import prep, IAA, dataset export).

The exports below are tiny hand-built TEST INPUTS with obvious placeholder texts — they
check the logic and are never written to the data folder.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.export_dataset import build, final_label  # noqa: E402
from scripts.iaa import pairwise  # noqa: E402
from scripts.import_annotation_items import prepare  # noqa: E402

P, N, U = "सकारात्मक", "नकारात्मक", "तटस्थ"


def item(i, a1, a2, script="devanagari", mixed=False, adj=None, text=None):
    anns = [{"annotator_id": k, "label": v, "flags": []} for k, v in (("A1", a1), ("A2", a2)) if v]
    return {"id": f"i{i}", "text": text or f"placeholder text number {i} " + "x" * i,
            "script": script, "code_mixed": mixed, "annotations": anns, "adjudicated_label": adj}


def test_prepare_anonymizes_dedups_and_tags_scripts():
    rows = [{"text": "मेरो नम्बर 9841234567 हो", "source": "t"},
            {"text": "मेरो नम्बर 9841234567 हो।", "source": "t"},       # near-dup
            {"text": "yo movie ekdam ramro cha", "source": "t"},
            {"text": "   ", "source": "t"}]
    items, stats = prepare(rows, batch="b1")
    assert stats["after_dedup"] == 2 and stats["near_or_exact_duplicates_dropped"] == 1
    assert "9841234567" not in items[0]["text"] and stats["anonymized"] == {"phone": 2}
    assert items[0]["script"] == "devanagari"
    assert items[1]["script"] == "roman_nepali" and items[1]["code_mixed"] is True
    assert all(i["batch"] == "b1" for i in items)


def test_pairwise_kappa_matches_sklearn_and_slices_by_script():
    from sklearn.metrics import cohen_kappa_score
    pattern = [(P, P), (N, N), (U, U), (P, N), (N, N), (U, P), (P, P), (N, U), (U, U), (P, P)] * 3
    export = [item(i, a, b, script="roman_nepali" if i % 3 == 0 else "devanagari")
              for i, (a, b) in enumerate(pattern)]
    export.append(item(99, "skip", P))                     # skip excluded
    res = pairwise(export, min_n=5, n_boot=200)["A1~A2"]
    a = [x for x, _ in pattern]
    b = [y for _, y in pattern]
    assert res["overall"]["n"] == len(pattern)
    assert abs(res["overall"]["kappa"] - cohen_kappa_score(a, b)) < 1e-4
    assert set(res["by_script"]) == {"devanagari", "roman_nepali"}
    assert sum(v["n"] for v in res["by_script"].values()) == len(pattern)


def test_final_label_never_guesses_disagreements():
    assert final_label(item(1, P, P)) == (P, "agreed")
    assert final_label(item(2, P, N)) == (None, "unresolved")
    assert final_label(item(3, P, N, adj=N)) == (N, "adjudicated")
    assert final_label(item(4, P, None)) == (None, "too_few_annotators")
    assert final_label(item(5, "skip", "skip")) == (None, "unlabelled_or_skipped")


def test_build_keeps_duplicates_in_one_split():
    base = "यो एउटा लामो परीक्षण वाक्य हो जसलाई धेरै पटक दोहोर्याइएको छ"
    export = [item(i, P, P, text=f"{base} {i % 2}") for i in range(10)]   # 2 near-dup clusters
    export += [item(100 + i, N, N) for i in range(30)]
    rows, why = build(export)
    assert why == {"agreed": 40}
    for variant in ("0", "1"):
        splits = {r["split"] for r in rows if r["text"].endswith(variant) and r["text"].startswith(base)}
        assert len(splits) == 1

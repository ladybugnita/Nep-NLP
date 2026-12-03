import csv

from scripts.gold_agreement import compare, load_labels


def _write(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "text", "label"])
        w.writerows(rows)


def test_compare_aligns_by_id_and_splits_agreed(tmp_path):
    a = tmp_path / "a.csv"
    b = tmp_path / "b.csv"
    _write(a, [["1", "t1", "राजनीति"], ["2", "t2", "खेलकुद"], ["3", "t3", "other"],
               ["4", "t4", "प्रविधि"]])
    _write(b, [["2", "t2", "खेलकुद"], ["1", "t1", "अर्थतन्त्र"], ["3", "t3", "other"]])

    res = compare(load_labels(a), load_labels(b), min_n=1, n_boot=50)

    assert res["labelled_by_both"] == 3
    assert res["agreed_ids"] == ["2", "3"]
    assert res["disagreed_ids"] == ["1"]
    assert res["agreement"]["observed_agreement"] == round(2 / 3, 4)
    assert res["agreement"]["kappa"] is not None


def test_kappa_withheld_below_min_n(tmp_path):
    a = tmp_path / "a.csv"
    b = tmp_path / "b.csv"
    _write(a, [["1", "t1", "राजनीति"]])
    _write(b, [["1", "t1", "राजनीति"]])

    res = compare(load_labels(a), load_labels(b), min_n=10, n_boot=50)

    assert res["agreement"]["kappa"] is None

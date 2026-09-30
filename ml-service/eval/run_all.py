"""Run the full robustness evaluation from one config (JSON).

    python -m eval.run_all --config configs/demo.json

For every model × condition (perturbation) × normalization variant it reports accuracy,
macro-F1 (mean ± std over perturbation seeds, 95 % bootstrap CI), per-class F1 and ECE,
plus paired McNemar tests (Holm-corrected) and the pipeline's latency. Misclassified test
items are exported with an empty ``error_category`` column for manual error analysis.

Leakage control: the train/test split is group-aware — exact/near-duplicate clusters never
straddle the split — and models are trained on clean train text only.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import random
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from datatools.dedup import find_duplicates  # noqa: E402
from datatools.splits import group_split  # noqa: E402
from eval import metrics as M  # noqa: E402
from eval.models import build  # noqa: E402
from eval.perturb import CIRCULAR, PERTURBATIONS  # noqa: E402
from nepnorm import Pipeline, __version__ as NEPNORM_VERSION  # noqa: E402
from nepnorm.pipeline import default_pipeline  # noqa: E402
from scripts._provenance import file_sha256, git_commit  # noqa: E402

STEPS = ["unicode", "legacy", "detect", "transliterate", "spell"]


# ------------------------------------------------------------------------- data
def load_dataset(cfg: dict) -> tuple[list[dict], dict]:
    ds = cfg["dataset"]
    path = ROOT / ds["path"]
    with open(path, encoding="utf-8", newline="") as f:
        rows = [{"text": r[ds.get("text_col", "text")], "label": r[ds.get("label_col", "label")],
                 "split": r.get("split")} for r in csv.DictReader(f) if r.get(ds.get("text_col", "text"))]
    excluded = 0
    for ex in ds.get("exclude_texts_from", []):
        with open(ROOT / ex, encoding="utf-8", newline="") as f:
            drop = {r["text"] for r in csv.DictReader(f)}
        before = len(rows)
        rows = [r for r in rows if r["text"] not in drop]
        excluded += before - len(rows)
    info = {"path": ds["path"], "sha256": file_sha256(path), "rows_used": len(rows),
            "rows_excluded": excluded, "label_quality": ds.get("label_quality", "unspecified")}
    return rows, info


def split(rows: list[dict], cfg: dict) -> tuple[list[dict], list[dict], dict]:
    if all(r.get("split") for r in rows):
        train = [r for r in rows if r["split"] == "train"]
        test = [r for r in rows if r["split"] == cfg["split"].get("test_split", "test")]
        return train, test, {"method": "predefined"}
    sp = cfg["split"]
    groups = find_duplicates([r["text"] for r in rows], threshold=sp.get("dedup_threshold", 0.8))
    names = group_split(list(range(len(rows))), group=lambda i: groups[i], stratum=lambda i: rows[i]["label"],
                        ratios=tuple(sp.get("ratios", [0.8, 0.0, 0.2])), seed=sp.get("seed", 42))
    train = [r for r, s in zip(rows, names) if s == "train"]
    test = [r for r, s in zip(rows, names) if s == "test"]
    return train, test, {"method": "group-aware stratified (near-duplicate clusters kept together)",
                         "seed": sp.get("seed", 42), "duplicate_groups": len(set(groups))}


# ------------------------------------------------------------------- normalization
class Normalizer:
    """Cached normalization per (variant, text); records per-text latency of 'full'."""

    def __init__(self) -> None:
        self.cache: dict[tuple[str, str], str] = {}
        self.latency_ms: dict[str, list[float]] = {}
        self.pipelines = {"full": default_pipeline()}

    def __call__(self, variant: str, text: str, condition: str) -> str:
        if variant == "none":
            return text
        if variant == "full" and condition not in self.latency_ms:
            # time each condition with a cold per-word spell cache (otherwise the first
            # condition pays for every lookup and later ones look unrealistically fast)
            from nepnorm.spell import default_corrector
            default_corrector()._cache.clear()
            self.latency_ms[condition] = []
        key = (variant, text)
        if key not in self.cache:
            disable = [variant.split(":", 1)[1]] if variant.startswith("ablate:") else []
            t0 = time.perf_counter()
            self.cache[key] = self.pipelines["full"].run(text, disable=disable).text
            if variant == "full":
                self.latency_ms[condition].append((time.perf_counter() - t0) * 1000)
        return self.cache[key]


def perturb_all(texts: list[str], cond: dict, seed: int) -> tuple[list[str], list[dict]]:
    fn = PERTURBATIONS[cond.get("perturbation", "clean")]
    params = cond.get("params", {})
    out, metas = [], []
    for i, t in enumerate(texts):
        rng = random.Random(f"{seed}:{cond['name']}:{i}")  # str seeds are hash-seed independent
        p, meta = fn(t, rng, **params)
        out.append(p)
        metas.append(meta)
    return out, metas


def summarize_meta(metas: list[dict]) -> dict:
    keys = {k for m in metas for k, v in m.items() if isinstance(v, (int, float))}
    return {k: round(statistics.mean(m.get(k, 0) for m in metas), 4) for k in sorted(keys)}


# --------------------------------------------------------------------------- run
def evaluate(cfg: dict, log=print) -> tuple[dict, list[dict]]:
    rows, data_info = load_dataset(cfg)
    train, test, split_info = split(rows, cfg)
    max_test = cfg.get("max_test")
    if max_test and len(test) > max_test:
        test = random.Random(cfg["split"].get("seed", 42)).sample(test, max_test)
    y = [r["label"] for r in test]
    labels = sorted(set(r["label"] for r in train) | set(y))
    seeds = cfg.get("perturbation_seeds", [13])
    variants = cfg.get("normalization_variants", ["none", "full"] + [f"ablate:{s}" for s in STEPS])
    n_boot = cfg.get("bootstrap", 1000)
    log(f"train={len(train)} test={len(test)} labels={labels} seeds={seeds}")

    norm = Normalizer()
    results, errors, seed0_preds = {}, [], {}
    for spec in cfg["models"]:
        model = build(spec).fit([r["text"] for r in train], [r["label"] for r in train])
        mres = results.setdefault(model.name, {})
        for cond in cfg["conditions"]:
            cres = mres.setdefault(cond["name"], {"variants": {}, "perturbation_meta": None})
            for vi, variant in enumerate(variants):
                use_seeds = seeds if variant in ("none", "full") else seeds[: cfg.get("ablation_seeds", 1)]
                per_seed = []
                for si, seed in enumerate(use_seeds):
                    perturbed, metas = perturb_all([r["text"] for r in test], cond, seed)
                    if si == 0 and vi == 0:
                        cres["perturbation_meta"] = summarize_meta(metas)
                    inputs = [norm(variant, t, cond["name"]) for t in perturbed]
                    probs = model.predict_proba(inputs)
                    pred = [max(p, key=p.get) for p in probs]
                    per_seed.append({"acc": M.accuracy(y, pred), "f1": M.macro_f1(y, pred, labels),
                                     "ece": M.ece(y, probs), "pred": pred, "probs": probs,
                                     "inputs": inputs, "perturbed": perturbed})
                s0 = per_seed[0]
                seed0_preds[(model.name, cond["name"], variant)] = s0["pred"]
                f1s = [s["f1"] for s in per_seed]
                cres["variants"][variant] = {
                    "macro_f1": round(statistics.mean(f1s), 4),
                    "macro_f1_std": round(statistics.pstdev(f1s), 4) if len(f1s) > 1 else 0.0,
                    "macro_f1_seed0": round(f1s[0], 4),   # same-seed comparison for ablations
                    "macro_f1_ci95": [round(x, 4) for x in M.bootstrap_ci(
                        lambda a, b: M.macro_f1(a, b, labels), y, s0["pred"], n_boot)],
                    "accuracy": round(statistics.mean(s["acc"] for s in per_seed), 4),
                    "ece": round(statistics.mean(s["ece"] for s in per_seed), 4),
                    "per_class_f1": {c: round(v["f1"], 4) for c, v in M.per_class(y, s0["pred"], labels).items()},
                    "n_seeds": len(per_seed),
                }
                if variant in ("none", "full"):
                    for r, pt, inp, pr, pb in zip(test, s0["perturbed"], s0["inputs"], s0["pred"], s0["probs"]):
                        if pr != r["label"]:
                            errors.append({"model": model.name, "condition": cond["name"], "variant": variant,
                                           "gold": r["label"], "pred": pr, "confidence": round(pb[pr], 4),
                                           "text_original": r["text"], "text_perturbed": pt,
                                           "text_model_input": inp, "error_category": ""})
            v = cres["variants"]
            log(f"  {model.name:<10} {cond['name']:<14} none={v['none']['macro_f1']:.3f} "
                f"full={v['full']['macro_f1']:.3f}")

    # ---- paired tests, Holm-corrected across the whole run
    tests = []
    correct = lambda key: [a == b for a, b in zip(seed0_preds[key], y)]  # noqa: E731
    for mname, conds in results.items():
        for cname in conds:
            if cname == "clean":
                continue
            tests.append({"model": mname, "condition": cname, "comparison": "perturbed: nepnorm vs none",
                          **M.mcnemar_exact(correct((mname, cname, "full")), correct((mname, cname, "none")))})
            if "clean" in conds:
                tests.append({"model": mname, "condition": cname, "comparison": "no nepnorm: clean vs perturbed",
                              **M.mcnemar_exact(correct((mname, "clean", "none")), correct((mname, cname, "none")))})
    for t, adj in zip(tests, M.holm([t["p"] for t in tests])):
        t["p_holm"] = adj
        t["significant_0.05"] = adj < 0.05

    # ---- recovery = share of the drop that nepnorm wins back (only where there is a drop)
    for mname, conds in results.items():
        clean_f1 = conds.get("clean", {}).get("variants", {}).get("none", {}).get("macro_f1")
        for cname, c in conds.items():
            none_f1, full_f1 = c["variants"]["none"]["macro_f1"], c["variants"]["full"]["macro_f1"]
            drop = (clean_f1 - none_f1) if clean_f1 is not None else None
            c["drop_without_nepnorm"] = None if drop is None else round(drop, 4)
            c["recovery"] = round((full_f1 - none_f1) / drop, 4) if drop and drop > 0.01 else None
            c["circular"] = next((x["perturbation"] for x in cfg["conditions"]
                                  if x["name"] == cname and x.get("perturbation") in CIRCULAR), None) is not None

    latency = {c: {"n": len(v), "p50_ms": round(statistics.median(v), 3),
                   "p95_ms": round(sorted(v)[int(0.95 * (len(v) - 1))], 3)} for c, v in norm.latency_ms.items() if v}

    warnings = list(cfg.get("warnings", []))
    if len(test) < 500:
        warnings.append(f"preliminary — small test set (n = {len(test)})")
    if any(c.get("perturbation") in CIRCULAR for c in cfg["conditions"]):
        warnings.append("spelling / preeti / romanize / code_mix perturbations are generated from resources "
                        "nepnorm also uses — recovery on them is an optimistic upper bound; natural test data is the real test")
    result = {
        "task": "robustness",
        "name": cfg["name"],
        "n": len(test),
        "n_train": len(train),
        "labels": labels,
        "warnings": warnings,
        "results": results,
        "tests": tests,
        "latency_full_pipeline_ms": latency,
        "provenance": {
            "git_commit": git_commit(), "dataset": data_info, "split": split_info,
            "config_sha256": hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest(),
            "nepnorm_version": NEPNORM_VERSION, "python": platform.python_version(),
            "machine": platform.platform(), "perturbation_seeds": seeds,
            "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "data_file": data_info["path"], "data_sha256": data_info["sha256"],
        },
        "config": cfg,
    }
    return result, errors


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, default=ROOT / "results")
    args = ap.parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    t0 = time.perf_counter()
    result, errors = evaluate(cfg)
    result["runtime_s"] = round(time.perf_counter() - t0, 1)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out = args.out_dir / f"robustness_{cfg['name']}.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    err = args.out_dir / f"errors_{cfg['name']}.csv"
    with open(err, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["model", "condition", "variant", "gold", "pred", "confidence",
                                          "text_original", "text_perturbed", "text_model_input", "error_category"])
        w.writeheader()
        w.writerows(errors)
    print(f"wrote {out} and {err} ({len(errors)} errors) in {result['runtime_s']} s")
    for wmsg in result["warnings"]:
        print("WARNING:", wmsg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

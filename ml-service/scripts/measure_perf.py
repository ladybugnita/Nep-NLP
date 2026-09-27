"""Measure ML-service cold start and per-endpoint latency against a REAL server process.

Starts ``uvicorn app.main:app`` as a subprocess, then records:
  * cold start      — process launch until /health answers (includes model warm-up)
  * first request   — the first /analyze call after startup
  * warm latency    — p50 / p95 / max over N requests per endpoint (sequential, 1 client)
  * RSS memory      — if psutil is installed (optional)

Results go to stdout and, with --out, a JSON file (with git commit + machine info) that the
docs and the Evaluation page can cite. Numbers are machine-specific: always report where
they were measured.

    python scripts/measure_perf.py --n 200 --out results/perf_local.json
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts._provenance import git_commit  # noqa: E402

REQUESTS = {
    "/health": None,
    "/normalize": {"text": "yo movie ekdam ramro cha bro, service chai dhilo thiyo"},
    "/transliterate": {"text": "timro naam k ho, kasto chha?"},
    "/spellcheck": {"text": "मेरो देस सुन्दर छ र सिक्षा राम्रो छ"},
    "/sentiment": {"text": "यो चलचित्र साह्रै राम्रो र मनोरञ्जक लाग्यो।"},
    "/analyze": {"text": "service ekdam dhilo ra naramro thiyo", "task": "sentiment"},
    "/analyze (preeti)": {"text": "d]/f] ;]jf g/fd|f] lyof] .", "task": "sentiment"},
}


def call(base: str, path: str, body: dict | None, timeout: float = 30) -> float:
    url = base + path.split(" ")[0]
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if body is not None else "GET",
                                 headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        r.read()
        if r.status != 200:
            raise RuntimeError(f"{path} -> HTTP {r.status}")
    return (time.perf_counter() - t0) * 1000


def pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--n", type=int, default=100, help="warm requests per endpoint")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    base = f"http://127.0.0.1:{args.port}"

    t_launch = time.perf_counter()
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(args.port),
                             "--log-level", "warning"], cwd=ROOT,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        cold = None
        while time.perf_counter() - t_launch < 120:
            if proc.poll() is not None:
                print(proc.stderr.read().decode(errors="replace"))
                raise RuntimeError("server exited during startup")
            try:
                call(base, "/health", None, timeout=1)
                cold = (time.perf_counter() - t_launch) * 1000
                break
            except OSError:
                time.sleep(0.05)
        if cold is None:
            raise RuntimeError("server did not become healthy within 120 s")
        first = call(base, "/analyze", REQUESTS["/analyze"])

        results = {}
        for path, body in REQUESTS.items():
            xs = [call(base, path, body) for _ in range(args.n)]
            results[path] = {"n": args.n, "p50_ms": round(statistics.median(xs), 2),
                             "p95_ms": round(pct(xs, 0.95), 2), "max_ms": round(max(xs), 2)}

        rss_mb = None
        try:
            import psutil  # optional
            rss_mb = round(psutil.Process(proc.pid).memory_info().rss / 1e6, 1)
        except ImportError:
            pass
    finally:
        proc.terminate()
        proc.wait(timeout=10)

    out = {
        "cold_start_ms": round(cold, 1),
        "first_analyze_ms": round(first, 2),
        "endpoints": results,
        "rss_mb": rss_mb,
        "machine": {"platform": platform.platform(), "python": platform.python_version(),
                    "cpu_count": os.cpu_count(), "processor": platform.processor()},
        "note": "sequential single-client requests over localhost; TF-IDF baseline tier",
        "git_commit": git_commit(),
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    print(f"cold start (launch -> /health OK): {out['cold_start_ms']:.0f} ms")
    print(f"first /analyze after start:        {out['first_analyze_ms']:.1f} ms")
    print(f"{'endpoint':<20} {'p50 ms':>8} {'p95 ms':>8} {'max ms':>8}   (n={args.n})")
    for path, r in results.items():
        print(f"{path:<20} {r['p50_ms']:>8.2f} {r['p95_ms']:>8.2f} {r['max_ms']:>8.2f}")
    if rss_mb:
        print(f"RSS: {rss_mb} MB")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=2), encoding="utf-8")
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

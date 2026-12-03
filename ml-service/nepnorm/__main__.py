"""Command-line interface.

    python -m nepnorm "yo movie ekdam ramro cha"
    python -m nepnorm --json "मलाई यो phone मन पर्\u200dयो"
    echo "timro naam k ho" | python -m nepnorm --disable unicode
"""

from __future__ import annotations

import argparse
import json
import sys

from .pipeline import default_pipeline

_SHORT = {"devanagari": "DEV", "roman_nepali": "ROM", "english": "ENG", "other": "OTH"}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")  # Devanagari on Windows consoles

    pipe = default_pipeline()
    ap = argparse.ArgumentParser(prog="nepnorm", description="Normalize real-world Nepali text.")
    ap.add_argument("text", nargs="?", help="input text (default: read stdin)")
    ap.add_argument("--json", action="store_true", help="print the full trace as JSON")
    ap.add_argument("--disable", default="",
                    help=f"comma-separated steps to skip; available: {','.join(pipe.step_names)}")
    args = ap.parse_args(argv)

    text = args.text if args.text is not None else sys.stdin.read().rstrip("\n")
    disable = [s for s in args.disable.split(",") if s]
    try:
        result = pipe.run(text, disable=disable)
    except ValueError as exc:
        ap.error(str(exc))

    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        return 0

    print(f"original        : {result.original}")
    for s in result.steps:
        state = "off" if not s.enabled else ("changed" if s.changed else "no change")
        print(f"[{s.name:<13}] {state:<9} {s.output}")
    if result.detection:
        tags = " ".join(f"{t.text}/{_SHORT[t.script.value]}" for t in result.detection.words)
        dom = result.detection.dominant
        print(f"scripts         : {tags}")
        print(f"dominant        : {dom.value if dom else '-'}   code-mixed: {result.detection.is_code_mixed}")
    print(f"normalized      : {result.text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

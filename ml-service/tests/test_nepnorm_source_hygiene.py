"""Source hygiene: no literal invisible characters in nepnorm code or tests.

Zero-width joiners, BOMs and soft hyphens are exactly what nepnorm normalizes away; a
literal one in source is invisible in editors and can be silently stripped by tooling,
changing behaviour. Write them as escapes (``"\\u200d"``) instead.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INVISIBLE = {0x200B, 0x200C, 0x200D, 0xFEFF, 0x00AD}


def test_no_literal_invisible_characters():
    files = [*ROOT.glob("nepnorm/*.py"), *ROOT.glob("tests/test_nepnorm_*.py"),
             *ROOT.glob("tests/test_datatools*.py"), *ROOT.glob("datatools/*.py"),
             *ROOT.glob("eval/*.py"), *ROOT.glob("tests/test_eval*.py"),
             *ROOT.glob("scripts/*.py"), Path(__file__)]
    offenders = []
    for p in files:
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if any(ord(c) in INVISIBLE for c in line):
                offenders.append(f"{p.relative_to(ROOT)}:{n}")
    assert not offenders, "literal invisible characters (use \\u escapes): " + ", ".join(offenders)


if __name__ == "__main__":
    test_no_literal_invisible_characters()
    print("ok")

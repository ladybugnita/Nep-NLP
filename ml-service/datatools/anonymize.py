"""Remove personal data from collected text before it is stored or annotated.

Replaces e-mail addresses, URLs, @handles and phone numbers (Nepali mobile/landline
formats, ASCII or Devanagari digits) with placeholders, and reports what was removed.
Names are NOT detected automatically — annotators are asked to flag them (guidelines).
"""

from __future__ import annotations

import re

_D = "[0-9०-९]"  # ASCII or Devanagari digit
PATTERNS: list[tuple[str, re.Pattern]] = [
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    ("url", re.compile(r"https?://\S+|www\.\S+")),
    ("handle", re.compile(r"(?<![\w@])@[A-Za-z0-9_.]{2,30}")),
    # +977 / 977 prefix, 98x/97x mobiles (10 digits), 0xx landlines; spaces/dashes allowed
    ("phone", re.compile(
        rf"(?<!{_D})(?:(?:\+|00)?(?:977|९७७)[\s-]?)?(?:9[678७८९६]{_D}(?:[\s-]?{_D}){{7}}"
        rf"|(?:0|०){_D}{{1,2}}[\s-]?{_D}{{6,7}})(?!{_D})")),
]
PLACEHOLDER = {"email": "<email>", "url": "<url>", "handle": "@user", "phone": "<phone>"}


def anonymize(text: str) -> tuple[str, dict[str, int]]:
    counts = {}
    for kind, pat in PATTERNS:
        text, n = pat.subn(PLACEHOLDER[kind], text)
        if n:
            counts[kind] = n
    return text, counts


__all__ = ["anonymize", "PATTERNS", "PLACEHOLDER"]

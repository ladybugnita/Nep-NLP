"""Build the script detector's character-trigram counts (``data/detector_lm.json``).

Deterministic and reproducible: the output records the sha256 of every source file, and
``tests/test_nepnorm_detect.py`` fails if a source changes without a rebuild.

Training text:
* Romanized Nepali = the Devanagari wordlist (``data/nepali_words.txt``,
  Apache-2.0, see ``data/NOTICE_wordlist.md``) romanized with ``nepnorm.romanize`` — canonical chat spelling,
  strict spelling, and 2 seeded random variants per word — plus ``roman_nepali.txt``.
* English = ``english_common.txt``.

This is synthetic romanization, not real user text: good for character statistics, and the
detector must still be evaluated on a human-labelled gold set (TODO(human), Step 9).

    python -m nepnorm.lm_build            # from ml-service/
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from ._data import PKG_DATA, read_lexicon, trigrams
from .romanize import romanize

DEFAULT_WORDLIST = PKG_DATA / "nepali_words.txt"
DEFAULT_OUT = PKG_DATA / "detector_lm.json"
SEED = 13
VARIANTS_PER_WORD = 2
LEXICON_WEIGHT = 3


def sha256(path: Path) -> str:
    """Hash of the text with normalized line endings (stable across git autocrlf)."""
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def read_wordlist(path: Path) -> list[str]:
    words = []
    for line in path.read_text(encoding="utf-8").splitlines():
        w = line.split("\t", 1)[0].strip()
        if w:
            words.append(w)
    return words


def _add(counter: Counter, word: str, weight: int = 1) -> None:
    word = "".join(c for c in word.lower() if "a" <= c <= "z")
    if word:
        for t in trigrams(word):
            counter[t] += weight


def build(wordlist: Path = DEFAULT_WORDLIST, data_dir: Path = PKG_DATA) -> dict:
    ne_lex_path = data_dir / "roman_nepali.txt"
    en_lex_path = data_dir / "english_common.txt"
    rng = random.Random(SEED)

    ne: Counter = Counter()
    for w in read_wordlist(wordlist):
        _add(ne, romanize(w, "chat"))
        _add(ne, romanize(w, "strict"))
        for _ in range(VARIANTS_PER_WORD):
            _add(ne, romanize(w, "chat", rng=rng))
    for w in read_lexicon(ne_lex_path):
        _add(ne, w, LEXICON_WEIGHT)

    en: Counter = Counter()
    for w in read_lexicon(en_lex_path):
        _add(en, w, LEXICON_WEIGHT)

    return {
        "meta": {
            "format": "char-trigram counts, words padded as ^^word$",
            "seed": SEED,
            "variants_per_word": VARIANTS_PER_WORD,
            "sources": {
                "nepali_words.txt": sha256(wordlist),
                "roman_nepali.txt": sha256(ne_lex_path),
                "english_common.txt": sha256(en_lex_path),
            },
        },
        "roman_nepali": dict(sorted(ne.items())),
        "english": dict(sorted(en.items())),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--wordlist", type=Path, default=DEFAULT_WORDLIST)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    lm = build(args.wordlist)
    args.out.write_text(json.dumps(lm, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {args.out} ({len(lm['roman_nepali'])} ne / {len(lm['english'])} en trigram types)")


if __name__ == "__main__":
    main()

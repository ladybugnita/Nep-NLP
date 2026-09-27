"""Romanized Nepali -> Devanagari (rule-based engine).

The engine now lives in the standalone ``nepnorm`` package (``nepnorm/translit_rules.py``);
this module re-exports it so existing imports keep working. For the smarter,
dictionary-guided and code-mix-aware version use ``nepnorm.transliterate``.
"""

from nepnorm.translit_rules import transliterate  # noqa: F401

__all__ = ["transliterate"]

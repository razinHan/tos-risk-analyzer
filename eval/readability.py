"""Readability of the plain-English explanations, compared with the clauses they explain.

Two standard formulas, written out here so the numbers can be checked by hand and do not
depend on a library version:

  Flesch Reading Ease (Flesch, 1948)
      206.835 - 1.015 * (words / sentences) - 84.6 * (syllables / words)
      higher = easier; 60-70 is plain English, below 30 is very difficult (legal text)
  Flesch-Kincaid Grade Level (Kincaid et al., 1975)
      0.39 * (words / sentences) + 11.8 * (syllables / words) - 15.59
      the school grade (years of schooling) needed to understand the text

Syllables are counted with the usual vowel-group rule (silent final "e" removed), so the
values are close to, but not always identical with, other tools such as textstat.
"""
from __future__ import annotations

import re

_WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
_SENTENCE_END = re.compile(r"[.!?;:]+(?=\s|$)")


def syllables(word: str) -> int:
    w = word.lower().replace("'", "")
    count = len(re.findall(r"[aeiouy]+", w))
    count += len(re.findall(r"[^cts]ia", w))  # "li-a-bil-i-ty", "ma-te-ri-al" (but "so-cial", "par-tial")
    if count > 1 and w.endswith("e") and not w.endswith(("le", "ee", "ye")):
        count -= 1  # silent final e: "make", "use"
    return max(1, count)


def counts(text: str) -> tuple[int, int, int]:
    """(words, sentences, syllables). A list of clauses joined by ';' counts as several sentences,
    as it is read that way."""
    words = _WORD.findall(text)
    stripped = text.strip()
    sentences = len(_SENTENCE_END.findall(stripped))
    if stripped and not re.search(r"[.!?;:]$", stripped):
        sentences += 1
    return len(words), max(1, sentences), sum(syllables(w) for w in words)


def reading_ease(text: str) -> float | None:
    words, sentences, syl = counts(text)
    if not words:
        return None
    return 206.835 - 1.015 * (words / sentences) - 84.6 * (syl / words)


def grade_level(text: str) -> float | None:
    words, sentences, syl = counts(text)
    if not words:
        return None
    return 0.39 * (words / sentences) + 11.8 * (syl / words) - 15.59

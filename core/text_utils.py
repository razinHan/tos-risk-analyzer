"""Small text helpers shared by cleaning and chunking."""
from __future__ import annotations

import re

_WORD = re.compile(r"\S+")

BULLET = re.compile(
    r"^\s*(?:[•·▪◦–—*-]|\(?(?:[a-z]|[ivx]{1,4}|\d{1,3})[.)])\s+",
    re.IGNORECASE,
)
_NUMBERED_HEADING = re.compile(r"^(?:\d+(?:\.\d+)*|[IVX]{1,5}|[A-Z])[.)]?\s+[A-Z(]")
_SECTION_WORD = re.compile(r"^(?:section|article|part|chapter|clause)\s+[\dIVX]+", re.IGNORECASE)
_SMALL_WORDS = {"a", "an", "and", "as", "at", "by", "for", "in", "of", "on", "or", "the", "to", "with", "your", "our", "we", "you"}


def estimate_tokens(text: str) -> int:
    """Rough LLM token count: about 1.3 tokens per English word. Good enough for sizing chunks."""
    return int(len(_WORD.findall(text)) * 1.3) + 1


def is_bullet(line: str) -> bool:
    return bool(BULLET.match(line))


def is_heading(line: str) -> bool:
    """Guess whether a line is a section heading.

    Deliberately conservative: a missed heading only makes a chunk slightly less tidy,
    while a sentence wrongly taken as a heading would split a clause in two.
    """
    s = line.strip()
    if not s or len(s) > 100:
        return False
    words = s.split()
    if len(words) > 12 or s[-1] in ".;,":
        return False
    if _SECTION_WORD.match(s):
        return True
    if _NUMBERED_HEADING.match(s) and len(words) <= 10:
        return True
    letters = [c for c in s if c.isalpha()]
    if len(letters) >= 3 and sum(c.isupper() for c in letters) / len(letters) > 0.7:
        return True  # ALL CAPS heading
    if s.endswith(":") and len(words) <= 8:
        return True  # lead-in such as "Information we collect:"
    significant = [w for w in words if w.lower().strip("()&,") not in _SMALL_WORDS and w[0].isalpha()]
    if significant and len(words) <= 8:
        capitalised = sum(w[0].isupper() for w in significant)
        if capitalised / len(significant) >= 0.75:
            return True  # Title Case Heading
    return False


def normalise_for_match(text: str) -> str:
    """Lower-case, unify quotes and dashes, collapse spaces. Used to compare quotes with source text."""
    text = text.lower()
    text = text.translate(str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-"}))
    return re.sub(r"\s+", " ", text).strip()

"""Quote verifier: plain code, no AI, between the Scanner and the Auditor.

Every Scanner finding must point at real text. A quote is accepted when:
  exact  it appears in the document (ignoring case, spacing and curly vs straight quotes), or
  fuzzy  it is at least 90% similar to 1-3 consecutive sentences of its passage
         (the model fixed a typo or dropped a word); the document's real wording replaces it.
Anything else is rejected and never reaches the user. The verification rate is an XAI metric.

Accepted spans are widened to whole sentences, so the highlight and the evaluation always
cover complete sentences, and the quote shown is always the document's own text.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from .chunking import split_sentences
from .models import Chunk, Document

_CHAR_MAP = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", " ": " "})
FUZZY_THRESHOLD = 0.9


@dataclass
class Verified:
    start: int
    end: int
    method: str  # "exact" or "fuzzy"
    similarity: float = 1.0


def _normalise_with_map(text: str) -> tuple[str, list[int]]:
    """Lower-case, unify quotes/dashes, collapse whitespace; remember each character's original position."""
    chars, positions, previous_space = [], [], True
    for i, ch in enumerate(text.translate(_CHAR_MAP).lower()):
        if ch.isspace():
            if previous_space:
                continue
            ch, previous_space = " ", True
        else:
            previous_space = False
        chars.append(ch)
        positions.append(i)
    while chars and chars[-1] == " ":
        chars.pop()
        positions.pop()
    return "".join(chars), positions


def _normalise(text: str) -> str:
    return _normalise_with_map(text)[0]


def _clean_quote(quote: str) -> str:
    quote = quote.strip().strip('"“”\'').strip()
    return re.sub(r"\s*(\.\.\.|…)\s*$", "", quote)  # a trailing "..." is not part of the text


def sentence_spans(doc: Document, chunk: Chunk) -> list[tuple[int, int]]:
    spans = []
    for line in re.finditer(r"[^\n]+", doc.text[chunk.start : chunk.end]):
        spans += split_sentences(line.group(0), offset=chunk.start + line.start())
    return spans


def _snap(doc: Document, start: int, end: int) -> tuple[int, int]:
    """Widen a span to the whole sentences it touches (sentences of the lines it sits on)."""
    line_start = doc.text.rfind("\n", 0, start) + 1
    line_end = doc.text.find("\n", end)
    line_end = len(doc.text) if line_end == -1 else line_end
    sentences = []
    for line in re.finditer(r"[^\n]+", doc.text[line_start:line_end]):
        sentences += split_sentences(line.group(0), offset=line_start + line.start())
    touched = [(s, e) for s, e in sentences if s < end and e > start]
    return (min(start, touched[0][0]), max(end, touched[-1][1])) if touched else (start, end)


def verify_quote(doc: Document, chunk: Chunk | None, quote: str) -> Verified | None:
    quote = _clean_quote(quote)
    if len(quote) < 15:
        return None
    norm_doc, positions = _normalise_with_map(doc.text)
    norm_quote = _normalise(quote)
    sentences = sentence_spans(doc, chunk) if chunk else []

    # exact: prefer an occurrence inside the passage the Scanner named
    hits = [m.start() for m in re.finditer(re.escape(norm_quote), norm_doc)]
    if hits:
        inside = [h for h in hits if chunk and chunk.start <= positions[h] < chunk.end]
        h = (inside or hits)[0]
        start, end = _snap(doc, positions[h], positions[h + len(norm_quote) - 1] + 1)
        return Verified(start, end, "exact")

    # fuzzy: best window of 1-3 consecutive sentences in the passage
    best: Verified | None = None
    for i in range(len(sentences)):
        for width in (1, 2, 3):
            if i + width > len(sentences):
                break
            s, e = sentences[i][0], sentences[i + width - 1][1]
            matcher = SequenceMatcher(None, norm_quote, _normalise(doc.text[s:e]), autojunk=False)
            if matcher.real_quick_ratio() < FUZZY_THRESHOLD or matcher.quick_ratio() < FUZZY_THRESHOLD:
                continue  # cheap upper bounds rule most windows out before the full comparison
            ratio = matcher.ratio()
            if ratio >= FUZZY_THRESHOLD and (best is None or ratio > best.similarity):
                best = Verified(s, e, "fuzzy", round(ratio, 3))
    return best

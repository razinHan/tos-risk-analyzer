"""Clause-aware chunking (fixes clauses being split across chunks).

Rules, in order:
  1. Never cut inside a sentence: chunks are built from whole sentences.
  2. Start a new chunk at every heading, so one chunk rarely mixes two topics.
     The heading is stored as the chunk's `section` and prepended when embedding.
  3. Close a chunk once it would pass `max_tokens`.
  4. Repeat the last sentences of the previous chunk (up to `overlap_ratio` of the size)
     at the start of the next one, so a rule and its exception stay together.
  5. A tiny section (under `min_tokens`) is merged into the next one instead of standing alone.
     Numbered sub-headings carry their lettered parent ("M. Termination > 3. GitHub May Terminate"),
     because many ToS restart numbering in every lettered section.
  6. A single sentence longer than `max_tokens` (legal run-ons happen) is split by words.

Every chunk keeps its exact character range in Document.text, which is what lets the
quote verifier and the UI highlight point back at the original wording.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .models import Chunk, Document
from .text_utils import estimate_tokens, is_heading

_ABBREVIATIONS = {
    "e.g", "i.e", "etc", "inc", "ltd", "co", "corp", "llc", "plc", "u.s", "u.k", "e.u", "no", "nos",
    "sec", "secs", "art", "para", "vs", "v", "mr", "mrs", "ms", "dr", "st", "approx", "a.m", "p.m", "fig", "pp",
}
_NUMBERED_SUB = re.compile(r"^\d+(?:\.\d+)*[.)]?\s+\S")  # "3. Access", "2.1 Fees"
_BOUNDARY = re.compile(r"[.!?][\"')\]”’]*\s+(?=[\"'(\[“‘]?[A-Z0-9•])")


@dataclass
class _Unit:
    kind: str  # "heading" or "sentence"
    start: int
    end: int
    tokens: int


def split_sentences(text: str, offset: int = 0) -> list[tuple[int, int]]:
    """Sentence spans (start, end) inside one paragraph, shifted by `offset`."""
    spans, start = [], 0
    for match in _BOUNDARY.finditer(text):
        before = text[start : match.start() + 1]
        last_word = before.split()[-1].strip("([\"'“.!?").lower() if before.split() else ""
        if last_word in _ABBREVIATIONS or (len(last_word) == 1 and last_word.isalpha()):
            continue  # "e.g. Google" or an initial like "J. Smith" is not a sentence end
        end = match.start() + len(match.group(0).rstrip())
        if text[start:end].strip():
            spans.append((offset + start, offset + end))
        start = match.end()
    if text[start:].strip():
        spans.append((offset + start, offset + len(text.rstrip())))
    return spans


def _split_long(start: int, end: int, text: str, max_tokens: int) -> list[_Unit]:
    words = [(m.start() + start, m.end() + start) for m in re.finditer(r"\S+", text[start:end])]
    size = max(20, int(max_tokens / 1.3))
    units = []
    for i in range(0, len(words), size):
        piece = words[i : i + size]
        units.append(_Unit("sentence", piece[0][0], piece[-1][1], int(len(piece) * 1.3) + 1))
    return units


def _units(text: str, max_tokens: int) -> list[_Unit]:
    units: list[_Unit] = []
    for line in re.finditer(r"[^\n]+", text):
        line_text = line.group(0)
        if not line_text.strip():
            continue
        if is_heading(line_text):
            units.append(_Unit("heading", line.start(), line.end(), estimate_tokens(line_text)))
            continue
        for s, e in split_sentences(line_text, offset=line.start()):
            tokens = estimate_tokens(text[s:e])
            if tokens > max_tokens:
                units.extend(_split_long(s, e, text, max_tokens))
            else:
                units.append(_Unit("sentence", s, e, tokens))
    return units


def chunk_document(
    doc: Document,
    max_tokens: int = 300,
    overlap_ratio: float = 0.15,
    min_tokens: int = 40,
) -> list[Chunk]:
    text = doc.text
    overlap_budget = int(max_tokens * overlap_ratio)
    chunks: list[Chunk] = []
    current: list[_Unit] = []
    current_tokens = 0
    section = ""
    current_section = ""

    def emit() -> None:
        start, end = current[0].start, current[-1].end
        chunks.append(
            Chunk(
                chunk_id=f"{doc.doc_id}::c{len(chunks):04d}",
                doc_id=doc.doc_id,
                index=len(chunks),
                text=text[start:end],
                start=start,
                end=end,
                page_start=doc.page_at(start),
                page_end=doc.page_at(end - 1),
                section=current_section,
            )
        )

    parent = ""  # last non-numbered heading, e.g. "M. Cancellation and Termination"
    for unit in _units(text, max_tokens):
        if unit.kind == "heading":
            heading = text[unit.start : unit.end].strip()
            if _NUMBERED_SUB.match(heading):
                heading = f"{parent} > {heading}" if parent else heading  # "M. ... > 3. GitHub May Terminate"
            else:
                parent = heading
            if current and current_tokens >= min_tokens:
                emit()
                current, current_tokens = [], 0
                section = current_section = heading
            elif current:  # tiny section: keep it and carry on into the next one
                section = heading
                current_section = f"{current_section} / {heading}" if current_section else heading
            else:
                section = current_section = heading
            continue

        if current and current_tokens + unit.tokens > max_tokens:
            emit()
            tail: list[_Unit] = []
            tail_tokens = 0
            for previous in reversed(current[1:]):  # never repeat the whole previous chunk
                if tail_tokens + previous.tokens > overlap_budget:
                    break
                tail.insert(0, previous)
                tail_tokens += previous.tokens
            current, current_tokens = tail, tail_tokens
            current_section = section
        if not current:
            current_section = section
        current.append(unit)
        current_tokens += unit.tokens

    if current:
        emit()
    return chunks


def section_index(doc: Document) -> list[tuple[int, str]]:
    """(offset, label) for every heading, with numbered sub-headings carrying their lettered parent."""
    index, parent = [], ""
    for line in re.finditer(r"[^\n]+", doc.text):
        if not is_heading(line.group(0)):
            continue
        heading = line.group(0).strip()
        if _NUMBERED_SUB.match(heading):
            label = f"{parent} > {heading}" if parent else heading
        else:
            parent = label = heading
        index.append((line.start(), label))
    return index


def section_at(index: list[tuple[int, str]], offset: int) -> str:
    """The heading directly above a position: what a finding cites as its section."""
    from bisect import bisect_right

    i = bisect_right([start for start, _ in index], offset) - 1
    return index[i][1] if i >= 0 else ""

"""Automatic cleaning of extracted ToS text.

Why this is code and not a manual step: real users upload raw PDFs and links, so the
system has to clean whatever it receives. Your 24 collected documents go through the
same function, which keeps the evaluation honest.

What it removes or repairs (and nothing else; legal wording is never rewritten):
  * odd characters: ligatures, soft hyphens, zero-width spaces, non-breaking spaces
  * lines repeated on most pages (browser print headers/footers, site banners)
  * page-number lines, print timestamps, bare URLs
  * short website boilerplate lines ("Skip to main content", "Accept all cookies")
  * line breaks inside a sentence caused by PDF wrapping, and words split by a hyphen
  * a missing space after a full stop or comma ("the service.We may", "data,including")
  * exact duplicate paragraphs (common after manual copy-paste)
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

from .text_utils import is_bullet, is_heading

_ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿"), None)
_SPACES = re.compile(r"[   -   　]+")

# Page furniture: only removed when it sits in the first or last two lines of a page,
# because the same shapes can appear inside real text (a URL that ends a sentence, a list number).
_EDGE_PATTERNS = [
    re.compile(r"^(?:page\s*)?\d{1,4}(?:\s*(?:of|/)\s*\d{1,4})?$", re.I),  # 3 | Page 3 | 3 of 12 | 3/12
    re.compile(r"^\d{1,2}/\d{1,2}/\d{2,4},?\s+\d{1,2}:\d{2}(?:\s*[ap]\.?m\.?)?\b.{0,120}$", re.I),  # print timestamp
    re.compile(r"^(?:https?://|www\.)\S+(?<![.,;:])(?:\s+\d{1,4}/\d{1,4})?$", re.I),  # bare URL, not ending a sentence
]
# A browser footer URL with a page counter ("https://... 3/24") is furniture wherever it is.
_ANYWHERE_PATTERNS = [re.compile(r"^(?:https?://|www\.)\S+\s+\d{1,4}/\d{1,4}$", re.I)]
_BOILERPLATE = {
    "skip to main content", "skip to content", "back to top", "accept all cookies", "accept cookies",
    "reject all", "cookie settings", "manage cookies", "print", "share", "log in", "sign in", "sign up",
    "download the app", "was this page helpful?", "was this article helpful?", "menu", "close",
    "table of contents", "contents", "open in app", "english", "language",
}


@dataclass
class CleaningReport:
    repeated_lines_removed: int = 0
    noise_lines_removed: int = 0
    wrapped_lines_joined: int = 0
    duplicate_paragraphs_removed: int = 0
    glued_fixed: int = 0
    removed_examples: list[str] = field(default_factory=list)

    def note(self, line: str) -> None:
        if len(self.removed_examples) < 15:
            self.removed_examples.append(line)


def normalize_chars(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)  # also turns "ﬁ" into "fi" and nbsp into space
    text = text.translate(_ZERO_WIDTH).replace("­", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ").replace("\f", "\n")
    return "\n".join(_SPACES.sub(" ", line).strip() for line in text.split("\n"))


def _line_key(line: str) -> str:
    return re.sub(r"\d+", "#", line.lower()).strip()


def _is_noise(line: str, at_page_edge: bool) -> bool:
    s = line.strip()
    if not s:
        return False
    if s.lower().rstrip(".") in _BOILERPLATE or any(p.match(s) for p in _ANYWHERE_PATTERNS):
        return True
    return at_page_edge and any(p.match(s) for p in _EDGE_PATTERNS)


def remove_noise_lines(pages: list[str], report: CleaningReport) -> list[str]:
    """Drop page furniture: lines repeated on most pages, page numbers, timestamps, boilerplate."""
    repeated: set[str] = set()
    if len(pages) >= 3:
        counts = Counter()
        for page in pages:
            counts.update({_line_key(l) for l in page.split("\n") if l.strip() and len(l) <= 120})
        threshold = max(3, int(0.5 * len(pages)))
        repeated = {key for key, n in counts.items() if n >= threshold}

    cleaned = []
    for page in pages:
        kept = []
        lines = page.split("\n")
        filled = [i for i, l in enumerate(lines) if l.strip()]
        edges = set(filled[:2] + filled[-2:])
        for i, line in enumerate(lines):
            if line.strip() and _line_key(line) in repeated:
                report.repeated_lines_removed += 1
                report.note(line)
            elif _is_noise(line, at_page_edge=i in edges):
                report.noise_lines_removed += 1
                report.note(line)
            else:
                kept.append(line)
        cleaned.append("\n".join(kept))
    return cleaned


def join_wrapped_lines(page: str, report: CleaningReport) -> str:
    """Re-join sentences that the PDF broke across lines; keep real paragraph and list breaks."""
    lines = page.split("\n")
    lengths = sorted(len(l) for l in lines if l.strip())
    wrap_width = lengths[int(0.9 * (len(lengths) - 1))] if lengths else 0

    paragraphs: list[str] = []
    current = ""
    for raw in lines:
        line = raw.strip()
        if not line:
            if current:
                paragraphs.append(current)
                current = ""
            continue
        if not current:
            current = line
            continue
        if _should_join(current, line, wrap_width):
            if current.endswith("-") and line[:1].islower():
                current = current[:-1] + line  # "informa-\ntion" -> "information"
            else:
                current = f"{current} {line}"
            report.wrapped_lines_joined += 1
        else:
            paragraphs.append(current)
            current = line
    if current:
        paragraphs.append(current)
    return "\n\n".join(paragraphs)


def _should_join(prev: str, line: str, wrap_width: int) -> bool:
    if is_bullet(line):
        return False
    prev_is_long = wrap_width >= 50 and len(prev) >= 0.7 * wrap_width
    if is_heading(prev) and not prev_is_long:
        return False
    if prev.endswith("-") and line[:1].islower():
        return True
    if prev[-1] in ".!?:;" or prev.endswith((".\"", ".'", ".)", ".”")):
        return False
    if line[:1].islower() or line[:1] in ",;)]":
        return True
    return prev_is_long


_GLUED_SENTENCE = re.compile(r"(\S*[a-z]{2}[.!?])([A-Z][a-z])")  # "the service.We may" -> "the service. We may"
_GLUED_COMMA = re.compile(r"([a-z],)([a-z])")  # "data,including" -> "data, including" (numbers like 1,000 untouched)


def fix_glued_punctuation(page: str, report: CleaningReport) -> str:
    """Add the space that copy-paste sometimes loses after a full stop or comma.
    Web addresses and file names (www.Example, example.com/Terms) are left alone."""

    def sentence(match: re.Match) -> str:
        before = match.group(1)
        if "://" in before or before.lower().startswith("www") or "@" in before:
            return match.group(0)
        report.glued_fixed += 1
        return f"{before} {match.group(2)}"

    def comma(match: re.Match) -> str:
        report.glued_fixed += 1
        return f"{match.group(1)} {match.group(2)}"

    return _GLUED_COMMA.sub(comma, _GLUED_SENTENCE.sub(sentence, page))


def remove_duplicate_paragraphs(pages: list[str], report: CleaningReport) -> list[str]:
    seen: set[str] = set()
    out = []
    for page in pages:
        kept = []
        for para in page.split("\n\n"):
            key = re.sub(r"\s+", " ", para.lower()).strip()
            if len(key) >= 100 and key in seen:
                report.duplicate_paragraphs_removed += 1
                report.note(para[:80] + "...")
                continue
            seen.add(key)
            kept.append(para)
        out.append("\n\n".join(kept))
    return out


def clean_pages(pages: list[str]) -> tuple[list[str], CleaningReport]:
    """Clean every page of one document. Returns the cleaned pages and a report of what changed."""
    report = CleaningReport()
    pages = [normalize_chars(p) for p in pages]
    pages = remove_noise_lines(pages, report)
    pages = [join_wrapped_lines(p, report) for p in pages]
    pages = [fix_glued_punctuation(p, report) for p in pages]
    pages = remove_duplicate_paragraphs(pages, report)
    pages = [re.sub(r"\n{3,}", "\n\n", p).strip() for p in pages]
    return pages, report

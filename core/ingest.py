"""Load a ToS from a PDF, a text/markdown/HTML file, a URL or pasted text, then clean it.

Every loader returns one string per page. Cleaning happens per page so that page
numbers survive, and the final Document keeps the character range of each page:
that is how a finding can later say "page 4".
"""
from __future__ import annotations

import re
from pathlib import Path

from .cleaning import CleaningReport, clean_pages
from .models import Document, PageSpan

PAGE_SEPARATOR = "\n\n"


def make_doc_id(name: str) -> str:
    """'TikTok Terms 2026' -> 'tiktok_terms_2026'. Used as the key in the vector store."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:80] or "document"


# ---------- page extractors ----------

def _pdf_pages(path: Path) -> list[str]:
    try:  # PyMuPDF: fastest and best reading order
        import fitz  # type: ignore

        with fitz.open(path) as pdf:
            return [page.get_text("text") for page in pdf]
    except ImportError:
        pass
    try:
        import pdfplumber  # type: ignore

        with pdfplumber.open(path) as pdf:
            return [page.extract_text() or "" for page in pdf.pages]
    except ImportError:
        pass
    from pypdf import PdfReader  # last resort

    return [page.extract_text() or "" for page in PdfReader(str(path)).pages]


def _html_to_text(html: str) -> str:
    try:
        import trafilatura  # type: ignore

        text = trafilatura.extract(html, include_comments=False, include_tables=True, favor_recall=True)
        if text:
            return text
    except ImportError:
        pass
    # crude fallback: drop scripts/styles and tags
    html = re.sub(r"(?is)<(script|style|nav|footer|header)[^>]*>.*?</\1>", " ", html)
    html = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>|</div>", "\n", html)
    return re.sub(r"<[^>]+>", " ", html)


def _url_pages(url: str) -> list[str]:
    import trafilatura  # type: ignore  # required for links

    downloaded = trafilatura.fetch_url(url)
    if not downloaded:
        raise ValueError(f"Could not download {url}. Some sites block automated access; save the page as PDF instead.")
    return [_html_to_text(downloaded)]


# ---------- public API ----------

def assemble(doc_id: str, source: str, raw_pages: list[str], title: str = "") -> tuple[Document, CleaningReport]:
    pages, report = clean_pages(raw_pages)
    parts, spans, offset = [], [], 0
    for number, page in enumerate(pages, start=1):
        if not page:
            continue
        if parts:
            parts.append(PAGE_SEPARATOR)
            offset += len(PAGE_SEPARATOR)
        parts.append(page)
        spans.append(PageSpan(page=number, start=offset, end=offset + len(page)))
        offset += len(page)
    text = "".join(parts)
    if not text.strip():
        raise ValueError(
            f"No text found in {source}. If it is a scanned/image PDF, the text cannot be read without OCR."
        )
    return Document(doc_id=doc_id, source=source, text=text, pages=spans, title=title or doc_id), report


def load_document(source: str | Path, doc_id: str | None = None) -> tuple[Document, CleaningReport]:
    """Load and clean one document from a path or an http(s) URL."""
    source_str = str(source)
    if source_str.startswith(("http://", "https://")):
        return assemble(doc_id or make_doc_id(re.sub(r"^https?://(www\.)?", "", source_str)), source_str, _url_pages(source_str))

    path = Path(source)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        raw = _pdf_pages(path)
    elif suffix in {".html", ".htm"}:
        raw = [_html_to_text(path.read_text(encoding="utf-8", errors="ignore"))]
    elif suffix in {".txt", ".md", ""}:
        raw = path.read_text(encoding="utf-8", errors="ignore").split("\f")  # form feed = page break
    else:
        raise ValueError(f"Unsupported file type: {suffix}. Use PDF, TXT, MD or HTML.")
    return assemble(doc_id or make_doc_id(path.stem), str(path), raw, title=path.stem)


def load_text(text: str, doc_id: str = "pasted_text") -> tuple[Document, CleaningReport]:
    """For text pasted into the web app."""
    return assemble(doc_id, "pasted text", text.split("\f"))

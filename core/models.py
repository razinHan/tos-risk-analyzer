"""Plain data objects passed between pipeline steps."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class PageSpan:
    """Where one original page sits inside Document.text (character offsets)."""

    page: int  # 1-based page number, as a person would cite it
    start: int
    end: int


@dataclass
class Document:
    doc_id: str
    source: str  # file path or URL
    text: str  # cleaned full text; every offset in the project points into this string
    pages: list[PageSpan] = field(default_factory=list)
    title: str = ""

    def page_at(self, offset: int) -> int:
        """Page number that contains a character offset (1 if the source had no pages)."""
        for span in self.pages:
            if span.start <= offset < span.end:
                return span.page
        return self.pages[-1].page if self.pages else 1


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    index: int
    text: str  # exact slice of Document.text: Document.text[start:end]
    start: int
    end: int
    page_start: int
    page_end: int
    section: str = ""  # nearest heading(s) above the chunk, may be empty

    @property
    def embed_text(self) -> str:
        """What gets embedded: the heading gives the chunk context it may not repeat."""
        return f"{self.section}\n{self.text}" if self.section else self.text

    def metadata(self) -> dict:
        # Chroma only accepts str/int/float/bool values, never None
        return {
            "doc_id": self.doc_id,
            "index": self.index,
            "start": self.start,
            "end": self.end,
            "page_start": self.page_start,
            "page_end": self.page_end,
            "section": self.section,
        }

    @classmethod
    def from_metadata(cls, chunk_id: str, text: str, meta: dict) -> "Chunk":
        return cls(
            chunk_id=chunk_id,
            doc_id=str(meta["doc_id"]),
            index=int(meta["index"]),
            text=text,
            start=int(meta["start"]),
            end=int(meta["end"]),
            page_start=int(meta["page_start"]),
            page_end=int(meta["page_end"]),
            section=str(meta.get("section", "")),
        )


@dataclass
class Hit:
    """One retrieved chunk for one risk category."""

    chunk: Chunk
    category: str
    score: float  # cosine similarity of the best-matching query, higher is closer
    query: str  # the query that matched best (useful in the XAI panel and in debugging)

"""One entry point for the whole RAG stage: load -> clean -> chunk -> embed -> store -> retrieve.

The web app and the scripts call these two functions, so they always use the same settings.
"""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from config import Settings, get_settings

from .chunking import chunk_document
from .cleaning import CleaningReport
from .embeddings import get_embedder
from .ingest import load_document
from .models import Chunk, Document, PageSpan
from .retriever import HybridRetriever, Retriever
from .store import ChromaStore, MemoryStore


def make_retriever(embedder_kind: str | None = None, persistent: bool = True, settings: Settings | None = None):
    """embedder_kind: gemini | local | lexical, or hybrid (lexical + gemini, merged by rank)."""
    settings = settings or get_settings()
    kind = embedder_kind or settings.embedder
    if kind in ("hybrid", "hybrid-local"):
        return HybridRetriever([
            make_retriever("lexical", persistent, settings),
            make_retriever("gemini" if kind == "hybrid" else "local", persistent, settings),
        ])
    embedder = get_embedder(kind, settings)
    store = ChromaStore(settings.chroma_path, embedder.name) if persistent else MemoryStore()
    return Retriever(store, embedder)


def ingest_and_index(
    source: str | Path,
    retriever: Retriever,
    settings: Settings | None = None,
    replace: bool = False,
) -> tuple[Document, list[Chunk], CleaningReport]:
    settings = settings or get_settings()
    doc, report = load_document(source)
    chunks = chunk_document(doc, settings.chunk_max_tokens, settings.chunk_overlap_ratio, settings.chunk_min_tokens)
    retriever.index(doc, chunks, replace=replace)
    save_processed(doc, chunks, settings.processed_path)
    return doc, chunks, report


def save_processed(doc: Document, chunks: list[Chunk], folder: Path) -> Path:
    """Keep the cleaned full text: the quote verifier (Objective 2) checks quotes against it."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{doc.doc_id}.json"
    path.write_text(
        json.dumps({"document": asdict(doc), "chunks": [asdict(c) for c in chunks]}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    return path


def load_processed(doc_id: str, folder: Path | None = None) -> tuple[Document, list[Chunk]]:
    folder = folder or get_settings().processed_path
    data = json.loads((folder / f"{doc_id}.json").read_text(encoding="utf-8"))
    d = data["document"]
    doc = Document(d["doc_id"], d["source"], d["text"], [PageSpan(**p) for p in d["pages"]], d.get("title", ""))
    return doc, [Chunk(**c) for c in data["chunks"]]

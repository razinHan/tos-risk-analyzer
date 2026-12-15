"""Per-category retrieval: the RAG step of Objective 1.

For each risk category, every one of its queries searches the uploaded document's chunks.
A chunk's score for the category is its best score over those queries, and the top k
chunks per category become candidates for the Scanner agent.

Searching per category (instead of one "privacy risks" query) means a rare category such
as arbitration still gets its own k slots instead of being crowded out by common ones.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import taxonomy
from .embeddings import Embedder
from .models import Chunk, Document, Hit
from .store import VectorStore


@dataclass
class Candidate:
    """A chunk worth sending to the Scanner, with every category it was retrieved for."""

    chunk: Chunk
    scores: dict[str, float] = field(default_factory=dict)  # category id -> similarity

    @property
    def categories(self) -> list[str]:
        return sorted(self.scores, key=self.scores.get, reverse=True)


class Retriever:
    def __init__(self, store: VectorStore, embedder: Embedder, category_ids: list[str] | None = None):
        self.store = store
        self.embedder = embedder
        self.categories = taxonomy.get(category_ids)
        self._query_vectors: dict[str, np.ndarray] = {}

    # ---------- indexing ----------
    def index(self, doc: Document, chunks: list[Chunk], replace: bool = False) -> int:
        """Embed and store a document's chunks. Returns the number of chunks added (0 if already there)."""
        if self.store.has_doc(doc.doc_id):
            if not replace:
                return 0
            self.store.delete_doc(doc.doc_id)
        if not chunks:
            return 0
        vectors = self.embedder.embed_documents([c.embed_text for c in chunks])
        self.store.add(chunks, vectors)
        return len(chunks)

    # ---------- searching ----------
    def _vectors_for(self, queries: list[str]) -> list[np.ndarray]:
        missing = [q for q in queries if q not in self._query_vectors]
        if missing:
            for q, v in zip(missing, self.embedder.embed_queries(missing)):
                self._query_vectors[q] = v
        return [self._query_vectors[q] for q in queries]

    def search(self, doc_id: str, query: str, k: int = 5) -> list[tuple[Chunk, float]]:
        """Free-text search, for debugging and the demo."""
        return self.store.query(self._vectors_for([query])[0], k, doc_id)

    def retrieve(self, doc_id: str, k: int = 5) -> dict[str, list[Hit]]:
        """Top-k chunks for every category. Returns {category_id: [Hit, ...]} with best first."""
        results: dict[str, list[Hit]] = {}
        for category in self.categories:
            best: dict[str, Hit] = {}
            for query, vector in zip(category.queries, self._vectors_for(list(category.queries))):
                for chunk, score in self.store.query(vector, k, doc_id):
                    if chunk.chunk_id not in best or score > best[chunk.chunk_id].score:
                        best[chunk.chunk_id] = Hit(chunk=chunk, category=category.id, score=score, query=query)
            results[category.id] = sorted(best.values(), key=lambda h: h.score, reverse=True)[:k]
        return results

    @staticmethod
    def candidates(results: dict[str, list[Hit]]) -> list[Candidate]:
        """Merge per-category hits into unique chunks, in document order (what the Scanner reads)."""
        merged: dict[str, Candidate] = {}
        for hits in results.values():
            for hit in hits:
                candidate = merged.setdefault(hit.chunk.chunk_id, Candidate(chunk=hit.chunk))
                candidate.scores[hit.category] = hit.score
        return sorted(merged.values(), key=lambda c: c.chunk.start)


class HybridRetriever:
    """Keyword + semantic retrieval, merged with Reciprocal Rank Fusion (Cormack et al., 2009).

    Each retriever ranks the chunks for a category on its own; a chunk's fused score is
    the sum of 1 / (rrf_k + rank) over the rankings it appears in. Keyword search catches
    fixed legal phrases ("governed by the laws of"); embeddings catch the same idea in other
    words. RRF needs no tuning of score scales, which differ between the two methods.
    """

    def __init__(self, retrievers: list[Retriever], depth: int = 20, rrf_k: int = 60):
        self.retrievers = retrievers
        self.depth = depth
        self.rrf_k = rrf_k
        self.categories = retrievers[0].categories
        self.store = retrievers[0].store  # used only to check whether a document is indexed
        names = "+".join(r.embedder.name.split("-")[0] for r in retrievers)
        self.name = f"hybrid({names})"

    def index(self, doc: Document, chunks: list[Chunk], replace: bool = False) -> int:
        return max(r.index(doc, chunks, replace=replace) for r in self.retrievers)

    def retrieve(self, doc_id: str, k: int = 5) -> dict[str, list[Hit]]:
        for r in self.retrievers:
            r.categories = self.categories
        ranked = [r.retrieve(doc_id, k=max(k, self.depth)) for r in self.retrievers]
        results: dict[str, list[Hit]] = {}
        for category in self.categories:
            fused: dict[str, float] = {}
            best: dict[str, Hit] = {}
            for result in ranked:
                for rank, hit in enumerate(result[category.id], start=1):
                    cid = hit.chunk.chunk_id
                    fused[cid] = fused.get(cid, 0.0) + 1.0 / (self.rrf_k + rank)
                    if cid not in best or hit.score > best[cid].score:
                        best[cid] = hit
            order = sorted(fused, key=fused.get, reverse=True)[:k]
            results[category.id] = [
                Hit(chunk=best[c].chunk, category=category.id, score=fused[c], query=best[c].query) for c in order
            ]
        return results

    def search(self, doc_id: str, query: str, k: int = 5) -> list[tuple[Chunk, float]]:
        fused: dict[str, float] = {}
        chunks: dict[str, Chunk] = {}
        for r in self.retrievers:
            for rank, (chunk, _) in enumerate(r.search(doc_id, query, max(k, self.depth)), start=1):
                fused[chunk.chunk_id] = fused.get(chunk.chunk_id, 0.0) + 1.0 / (self.rrf_k + rank)
                chunks[chunk.chunk_id] = chunk
        return [(chunks[c], fused[c]) for c in sorted(fused, key=fused.get, reverse=True)[:k]]

    candidates = staticmethod(Retriever.candidates)

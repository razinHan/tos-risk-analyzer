"""Vector stores. ChromaDB is the persistent vector database used by the app;
MemoryStore does the same job in RAM for tests and fast evaluation sweeps.
Both return results in the same shape, so the retriever does not care which one it has.
"""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

import numpy as np

from .models import Chunk


class VectorStore(Protocol):
    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None: ...

    def query(self, vector: np.ndarray, k: int, doc_id: str) -> list[tuple[Chunk, float]]: ...

    def has_doc(self, doc_id: str) -> bool: ...

    def delete_doc(self, doc_id: str) -> None: ...

    def doc_ids(self) -> list[str]: ...


class MemoryStore:
    def __init__(self) -> None:
        self._chunks: list[Chunk] = []
        self._vectors: list[np.ndarray] = []

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        self._chunks.extend(chunks)
        self._vectors.extend(np.asarray(vectors, dtype=np.float32))

    def query(self, vector: np.ndarray, k: int, doc_id: str) -> list[tuple[Chunk, float]]:
        rows = [i for i, c in enumerate(self._chunks) if c.doc_id == doc_id]
        if not rows:
            return []
        scores = np.vstack([self._vectors[i] for i in rows]) @ np.asarray(vector, dtype=np.float32)
        order = np.argsort(-scores)[:k]
        return [(self._chunks[rows[i]], float(scores[i])) for i in order]

    def has_doc(self, doc_id: str) -> bool:
        return any(c.doc_id == doc_id for c in self._chunks)

    def delete_doc(self, doc_id: str) -> None:
        keep = [i for i, c in enumerate(self._chunks) if c.doc_id != doc_id]
        self._chunks = [self._chunks[i] for i in keep]
        self._vectors = [self._vectors[i] for i in keep]

    def doc_ids(self) -> list[str]:
        return sorted({c.doc_id for c in self._chunks})

    def chunks_for(self, doc_id: str) -> list[Chunk]:
        return [c for c in self._chunks if c.doc_id == doc_id]


class ChromaStore:
    """Persistent store on disk. One collection per embedder, because vectors from
    different models cannot be compared with each other."""

    def __init__(self, path: Path, embedder_name: str, collection_prefix: str = "tos"):
        import chromadb  # pip install chromadb

        safe = "".join(ch if ch.isalnum() else "-" for ch in embedder_name).strip("-")
        name = f"{collection_prefix}-{safe}"[:60].strip("-")
        self._client = chromadb.PersistentClient(path=str(path))
        self._collection = self._client.get_or_create_collection(name=name, metadata={"hnsw:space": "cosine"})

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        for i in range(0, len(chunks), 500):
            part = chunks[i : i + 500]
            self._collection.add(
                ids=[c.chunk_id for c in part],
                embeddings=np.asarray(vectors[i : i + 500], dtype=np.float32).tolist(),
                documents=[c.text for c in part],
                metadatas=[c.metadata() for c in part],
            )

    def query(self, vector: np.ndarray, k: int, doc_id: str) -> list[tuple[Chunk, float]]:
        result = self._collection.query(
            query_embeddings=[np.asarray(vector, dtype=np.float32).tolist()],
            n_results=k,
            where={"doc_id": doc_id},
            include=["documents", "metadatas", "distances"],
        )
        hits = []
        for chunk_id, text, meta, distance in zip(
            result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]
        ):
            hits.append((Chunk.from_metadata(chunk_id, text, meta), 1.0 - float(distance)))  # cosine distance -> similarity
        return hits

    def has_doc(self, doc_id: str) -> bool:
        return bool(self._collection.get(where={"doc_id": doc_id}, limit=1)["ids"])

    def delete_doc(self, doc_id: str) -> None:
        self._collection.delete(where={"doc_id": doc_id})

    def doc_ids(self) -> list[str]:
        metas = self._collection.get(include=["metadatas"])["metadatas"]
        return sorted({m["doc_id"] for m in metas})

    def chunks_for(self, doc_id: str) -> list[Chunk]:
        got = self._collection.get(where={"doc_id": doc_id}, include=["documents", "metadatas"])
        chunks = [Chunk.from_metadata(i, t, m) for i, t, m in zip(got["ids"], got["documents"], got["metadatas"])]
        return sorted(chunks, key=lambda c: c.index)

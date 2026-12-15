"""Expert examples for the Auditor: the second RAG index.

Built once from the CLAUDETTE *training* split (scripts/build_reference_kb.py): every sentence
legal experts tagged with a category, with their fairness grade. For each finding, the Auditor
is shown the most similar examples of the same category, so its decision is compared with
expert judgements instead of resting on the model's opinion alone.

Only training documents are used, so the evaluation documents (validation and test splits)
never appear as examples: otherwise the Auditor would be shown the answers.

Similarity uses the keyword embedder (no API quota needed; it matched Gemini on CLAUDETTE).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from .embeddings import LexicalEmbedder
from .rubric import LEVEL_TO_CLAUDETTE

CLAUDETTE_TO_LEVEL = {v: k for k, v in LEVEL_TO_CLAUDETTE.items()}


@dataclass
class Example:
    id: str
    company: str
    categories: list[str]
    level: str  # CLAUDETTE grade: clearly_fair / potentially_unfair / clearly_unfair
    text: str

    @property
    def risk_level(self) -> str:
        return CLAUDETTE_TO_LEVEL.get(self.level, "")


class ReferenceIndex:
    def __init__(self, examples: list[Example]):
        self.examples = examples
        self._embedder = LexicalEmbedder()
        self._vectors = self._embedder.embed_documents([e.text for e in examples]) if examples else np.zeros((0, 1))
        self.by_id = {e.id: e for e in examples}

    def similar(self, category: str, text: str, k: int = 3, exclude_company: str | None = None) -> list[Example]:
        rows = [
            i for i, e in enumerate(self.examples)
            if category in e.categories and (not exclude_company or e.company.lower() != exclude_company.lower())
        ]
        if not rows or k <= 0:
            return []
        query = self._embedder.embed_queries([text])[0]
        scores = self._vectors[rows] @ query
        return [self.examples[rows[i]] for i in np.argsort(-scores)[:k]]

    # ---------- files ----------
    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps([asdict(e) for e in self.examples], ensure_ascii=False, indent=1), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "ReferenceIndex | None":
        if not path.exists():
            return None
        return cls([Example(**e) for e in json.loads(path.read_text(encoding="utf-8"))])


def build_from_eval_docs(docs) -> ReferenceIndex:
    """Every tagged, graded sentence of the given CLAUDETTE documents (pass the train split only)."""
    examples = []
    for doc in docs:
        for s in doc.sentences:
            if s.categories and s.level in CLAUDETTE_TO_LEVEL:
                examples.append(
                    Example(f"E{len(examples) + 1}", doc.company, sorted(s.categories), s.level, doc.document.text[s.start : s.end])
                )
    return ReferenceIndex(examples)

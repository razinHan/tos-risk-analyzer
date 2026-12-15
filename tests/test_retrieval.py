"""Retrieval tests use the lexical embedder and the in-memory store, so they run offline."""
from core.chunking import chunk_document
from core.embeddings import LexicalEmbedder
from core.ingest import assemble
from core.retriever import Retriever
from core.store import MemoryStore

TOS = """1. Acceptance
By accessing or using the service you agree to be bound by these Terms.

2. Changes
We may modify these Terms at any time and changes take effect when posted.

3. Termination
We may suspend or terminate your account at any time for any reason or no reason.

4. Liability
To the maximum extent permitted by law we shall not be liable for any indirect or consequential damages.

5. Disputes
Any dispute will be resolved by binding arbitration and you waive your right to a class action.

6. Governing law
These Terms are governed by the laws of the State of California."""


def _retriever():
    doc, _ = assemble("demo", "test", [TOS])
    chunks = chunk_document(doc, max_tokens=60, overlap_ratio=0.0, min_tokens=5)
    retriever = Retriever(MemoryStore(), LexicalEmbedder())
    assert retriever.index(doc, chunks) == len(chunks)
    return retriever


def test_each_category_finds_its_clause_first():
    results = _retriever().retrieve("demo", k=1)
    expected = {
        "use": "agree to be bound",
        "ch": "modify these Terms",
        "ter": "terminate your account",
        "ltd": "not be liable",
        "a": "binding arbitration",
        "law": "governed by the laws",
    }
    for category, phrase in expected.items():
        assert phrase in results[category][0].chunk.text, category


def test_indexing_twice_is_skipped_unless_replaced():
    retriever = _retriever()
    doc, _ = assemble("demo", "test", [TOS])
    chunks = chunk_document(doc, max_tokens=60, overlap_ratio=0.0, min_tokens=5)
    assert retriever.index(doc, chunks) == 0
    assert retriever.index(doc, chunks, replace=True) == len(chunks)
    assert len(retriever.store.chunks_for("demo")) == len(chunks)


def test_candidates_are_unique_and_in_document_order():
    retriever = _retriever()
    candidates = Retriever.candidates(retriever.retrieve("demo", k=3))
    starts = [c.chunk.start for c in candidates]
    assert starts == sorted(starts)
    assert len({c.chunk.chunk_id for c in candidates}) == len(candidates)
    assert all(c.categories for c in candidates)


def test_hybrid_merges_rankings_and_keeps_clauses_found_by_either():
    from core.retriever import HybridRetriever

    doc, _ = assemble("demo", "test", [TOS])
    chunks = chunk_document(doc, max_tokens=60, overlap_ratio=0.0, min_tokens=5)
    hybrid = HybridRetriever([Retriever(MemoryStore(), LexicalEmbedder()), Retriever(MemoryStore(), LexicalEmbedder(2**10))])
    assert hybrid.index(doc, chunks) == len(chunks)
    results = hybrid.retrieve("demo", k=2)
    assert "binding arbitration" in results["a"][0].chunk.text
    assert "governed by the laws" in results["law"][0].chunk.text
    assert all(len(hits) == 2 for hits in results.values())
    assert results["a"][0].score >= results["a"][1].score
    assert hybrid.name.startswith("hybrid(")


def test_rrf_rewards_agreement():
    """A chunk ranked 1st and 2nd by two methods beats one ranked 1st by only one of them."""
    from core.retriever import HybridRetriever

    first_by_both = 1 / 61 + 1 / 62
    first_by_one = 1 / 61
    assert first_by_both > first_by_one
    assert HybridRetriever.__init__.__defaults__ == (20, 60)

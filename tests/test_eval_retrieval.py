"""The evaluation harness, tested on a tiny synthetic corpus shaped like the CLAUDETTE rows."""
from core.embeddings import LexicalEmbedder
from eval.claudette import build_eval_docs
from eval.run_retrieval import evaluate_retrieval, summarise, to_markdown

FLAGS = ("a", "ch", "cr", "j", "law", "ltd", "ter", "use", "pinc")


def _row(company, line, sentence, level="untagged", **flags):
    row = {"company": company, "split": "test", "line_number": line, "sentence": sentence, "unfairness_level": level}
    row.update({f: flags.get(f, False) for f in FLAGS})
    return row


def _records():
    rows = []
    for company in ("Alpha", "Beta"):
        filler = [_row(company, i, f"Section {i} describes how {company} features work for everyone.") for i in range(30)]
        rows += filler
        rows.append(_row(company, 40, "We may terminate your account at any time for any reason.", "potentially_unfair", ter=True))
        rows.append(_row(company, 41, "Any dispute will be resolved by binding arbitration.", "clearly_unfair", a=True))
        rows.append(_row(company, 42, "These Terms are governed by the laws of Ireland.", "clearly_fair", law=True))
    return rows


def test_documents_rebuild_with_exact_gold_offsets():
    docs = build_eval_docs(_records())
    assert [d.company for d in docs] == ["Alpha", "Beta"]
    doc = docs[0]
    for s in doc.sentences:
        assert doc.document.text[s.start : s.end].strip() == doc.document.text[s.start : s.end]
    gold = doc.gold("ter")
    assert len(gold) == 1 and "terminate" in doc.document.text[gold[0].start : gold[0].end]
    assert doc.gold("law") == []  # clearly_fair is not gold by default
    assert len(doc.gold("law", ("clearly_fair",))) == 1


def test_recall_is_measured_per_category():
    docs = build_eval_docs(_records())
    rows = evaluate_retrieval(docs, LexicalEmbedder(), chunk_tokens=60, overlap=0.0, ks=[1, 3], min_tokens=5)
    categories = {r["category"] for r in rows}
    assert categories == {"ter", "a"}
    assert all(r["recall"] == 1.0 for r in rows if r["k"] == 3)
    summary = summarise(rows)
    assert {s["k"] for s in summary} == {1, 3}
    assert "Micro recall" in to_markdown(summary)
    assert all(0 < r["coverage"] <= 1 for r in rows)


def test_evaluation_accepts_a_hybrid_retriever():
    from core.retriever import HybridRetriever, Retriever
    from core.store import MemoryStore

    docs = build_eval_docs(_records())
    rows = evaluate_retrieval(
        docs, None, chunk_tokens=60, overlap=0.0, ks=[3], min_tokens=5,
        make_retriever=lambda: HybridRetriever([
            Retriever(MemoryStore(), LexicalEmbedder(), list(FLAGS)),
            Retriever(MemoryStore(), LexicalEmbedder(2**10), list(FLAGS)),
        ]),
    )
    assert rows and all(r["embedder"].startswith("hybrid(") for r in rows)
    assert all(r["recall"] == 1.0 for r in rows)


def test_summary_reports_random_baseline_and_lift():
    docs = build_eval_docs(_records())
    summary = summarise(evaluate_retrieval(docs, LexicalEmbedder(), 60, 0.0, [1], min_tokens=5))
    entry = summary[0]
    assert 0 < entry["random_baseline"] < entry["micro_recall"]
    assert entry["lift"] == round(entry["micro_recall"] / entry["random_baseline"], 1)

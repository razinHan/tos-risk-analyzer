"""Objective 1 evaluation: does retrieval bring back the clauses legal experts flagged?

For every document, category, chunking setting and k:
  recall at k = gold unfair sentences inside the top-k retrieved chunks / all gold sentences
A gold sentence counts as retrieved when at least half of it lies inside a retrieved chunk.

Random baseline = recall that randomly chosen chunks of the same total size would get for
each category (its share of the document), weighted like micro recall. Lift = recall / baseline:
how many times better than chance retrieval is. This is the fair measure of retrieval quality.

Coverage (all categories) = share of the document in the union of every category's chunks:
what the Scanner will actually read, i.e. the cost. 100% would mean sending the whole
document, which trivially gives 100% recall.

Usage (from the project folder):
  python -m eval.run_retrieval --embedder lexical                         # quick baseline, no API
  python -m eval.run_retrieval --embedder lexical gemini hybrid            # compare methods
  python -m eval.run_retrieval --embedder lexical gemini hybrid --chunk-tokens 150 300   # chunk size too
Results go to eval/results/ as CSV (detail + summary) and a Markdown results table.
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from collections import defaultdict
from typing import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import get_settings  # noqa: E402
from core.chunking import chunk_document  # noqa: E402
from core.embeddings import Embedder, QuotaExhausted, get_embedder  # noqa: E402
from core.retriever import HybridRetriever, Retriever  # noqa: E402
from core.embeddings import LexicalEmbedder  # noqa: E402
from core.store import MemoryStore  # noqa: E402
from core.taxonomy import BY_ID, MEASURED_IDS  # noqa: E402
from eval.claudette import UNFAIR_LEVELS, EvalDoc  # noqa: E402


def _covered(sentence_start: int, sentence_end: int, spans: list[tuple[int, int]]) -> bool:
    length = max(1, sentence_end - sentence_start)
    best = max((min(sentence_end, e) - max(sentence_start, s) for s, e in spans), default=0)
    return best >= 0.5 * length


def _union_length(spans: list[tuple[int, int]]) -> int:
    total, current_start, current_end = 0, None, None
    for s, e in sorted(spans):
        if current_end is None or s > current_end:
            if current_end is not None:
                total += current_end - current_start
            current_start, current_end = s, e
        else:
            current_end = max(current_end, e)
    if current_end is not None:
        total += current_end - current_start
    return total


def evaluate_retrieval(
    docs: list[EvalDoc],
    embedder: Embedder | None,
    chunk_tokens: int,
    overlap: float,
    ks: list[int],
    min_tokens: int = 40,
    levels: tuple[str, ...] = UNFAIR_LEVELS,
    verbose: bool = False,
    make_retriever: Callable[[], object] | None = None,
) -> list[dict]:
    """One row per (k, document, category) that has at least one gold sentence.
    Pass an embedder for a single method, or make_retriever for e.g. a HybridRetriever."""
    retriever = make_retriever() if make_retriever else Retriever(MemoryStore(), embedder, list(MEASURED_IDS))
    method = getattr(retriever, "name", None) or retriever.embedder.name
    chunk_counts = {}
    for number, doc in enumerate(docs, start=1):
        chunks = chunk_document(doc.document, chunk_tokens, overlap, min_tokens)
        chunk_counts[doc.document.doc_id] = len(chunks)
        if verbose:
            print(f"  [{number}/{len(docs)}] {doc.company}: {len(chunks)} chunks", flush=True)
        retriever.index(doc.document, chunks)  # cached per document, so a stopped run resumes here

    rows = []
    k_max = max(ks)
    for doc in docs:
        results = retriever.retrieve(doc.document.doc_id, k=k_max)  # truncating top-k_max to k equals running with k
        for k in ks:
            all_spans = [(h.chunk.start, h.chunk.end) for hits in results.values() for h in hits[:k]]
            coverage = _union_length(all_spans) / max(1, len(doc.document.text))
            for category in MEASURED_IDS:
                gold = doc.gold(category, levels)
                if not gold:
                    continue
                spans = [(h.chunk.start, h.chunk.end) for h in results[category][:k]]
                hit = sum(_covered(g.start, g.end, spans) for g in gold)
                category_coverage = _union_length(spans) / max(1, len(doc.document.text))
                rows.append(
                    {
                        "embedder": method,
                        "chunk_tokens": chunk_tokens,
                        "overlap": overlap,
                        "k": k,
                        "company": doc.company,
                        "split": doc.split,
                        "category": category,
                        "n_gold": len(gold),
                        "n_hit": hit,
                        "recall": hit / len(gold),
                        "coverage": round(coverage, 4),  # all categories together: what the LLM reads
                        "category_coverage": round(category_coverage, 4),  # this category alone: random baseline
                        "n_chunks": chunk_counts[doc.document.doc_id],
                    }
                )
    return rows


def summarise(rows: list[dict]) -> list[dict]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        groups[(r["embedder"], r["chunk_tokens"], r["overlap"], r["k"])].append(r)
    summary = []
    for (embedder, tokens, overlap, k), items in sorted(groups.items()):
        coverage_by_doc = {r["company"]: r["coverage"] for r in items}
        entry: dict = {
            "embedder": embedder,
            "chunk_tokens": tokens,
            "overlap": overlap,
            "k": k,
            "macro_recall": round(sum(r["recall"] for r in items) / len(items), 3),
            "micro_recall": round(sum(r["n_hit"] for r in items) / sum(r["n_gold"] for r in items), 3),
            "mean_coverage": round(sum(coverage_by_doc.values()) / len(coverage_by_doc), 3),
            # what randomly chosen chunks of the same size would find, weighted like micro recall
            "random_baseline": round(
                sum(r["n_gold"] * r["category_coverage"] for r in items) / sum(r["n_gold"] for r in items), 3
            ),
            "gold_sentences": sum(r["n_gold"] for r in items),
        }
        entry["lift"] = round(entry["micro_recall"] / entry["random_baseline"], 1) if entry["random_baseline"] else ""
        for category in MEASURED_IDS:
            cat_items = [r for r in items if r["category"] == category]
            if cat_items:
                entry[f"recall_{category}"] = round(
                    sum(r["n_hit"] for r in cat_items) / sum(r["n_gold"] for r in cat_items), 3
                )
        summary.append(entry)
    return summary


def to_markdown(summary: list[dict]) -> str:
    cats = [c for c in MEASURED_IDS if any(f"recall_{c}" in s for s in summary)]
    head = ["Embedder", "Chunk tokens", "Overlap", "k", "Micro recall", "Random baseline", "Lift", "Macro recall", "Coverage (all categories)"] + [BY_ID[c].name for c in cats]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for s in summary:
        cells = [s["embedder"], s["chunk_tokens"], f"{s['overlap']:.0%}", s["k"], s["micro_recall"],
                 s["random_baseline"], f"{s['lift']}x", s["macro_recall"], f"{s['mean_coverage']:.0%}"]
        cells += [s.get(f"recall_{c}", "") for c in cats]
        lines.append("| " + " | ".join(str(c) for c in cells) + " |")
    return "\n".join(lines)


def _write_csv(path: Path, rows: list[dict]) -> None:
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


METHODS = ["lexical", "gemini", "local", "hybrid", "hybrid-local"]


def _factories(kinds: list[str], settings) -> dict[str, Callable[[], object]]:
    """One retriever factory per method; embedders are created once and shared (and cached)."""
    lexical = LexicalEmbedder()
    dense: dict[str, Embedder] = {}

    def embedder(kind: str) -> Embedder:
        if kind not in dense:
            dense[kind] = get_embedder(kind, settings)
        return dense[kind]

    factories = {}
    for kind in kinds:
        if kind == "lexical":
            factories[kind] = lambda: Retriever(MemoryStore(), lexical, list(MEASURED_IDS))
        elif kind in ("hybrid", "hybrid-local"):
            dense_kind = "gemini" if kind == "hybrid" else "local"
            factories[kind] = (lambda d=dense_kind: HybridRetriever([
                Retriever(MemoryStore(), lexical, list(MEASURED_IDS)),
                Retriever(MemoryStore(), embedder(d), list(MEASURED_IDS)),
            ]))
        else:
            factories[kind] = (lambda k=kind: Retriever(MemoryStore(), embedder(k), list(MEASURED_IDS)))
    return factories


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--embedder", nargs="+", default=[settings.embedder], choices=METHODS,
                        help="one or more methods, e.g. --embedder lexical gemini hybrid")
    parser.add_argument("--chunk-tokens", type=int, nargs="+", default=[settings.chunk_max_tokens])
    parser.add_argument("--overlap", type=float, nargs="+", default=[settings.chunk_overlap_ratio])
    parser.add_argument("--k", type=int, nargs="+", default=[1, 2, 3, 5, 7, 10])
    parser.add_argument("--splits", nargs="+", default=["train", "validation", "test"],
                        help="Retrieval is not trained, so all English documents can be used.")
    parser.add_argument("--include-fair", action="store_true",
                        help="Also count clauses tagged clearly_fair as gold (default: unfair only).")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "results")
    args = parser.parse_args()

    from eval.claudette import load_claudette_english

    docs = load_claudette_english(tuple(args.splits))
    levels = UNFAIR_LEVELS + (("clearly_fair",) if args.include_fair else ())
    print(f"Loaded {len(docs)} English documents, {sum(len(d.sentences) for d in docs)} sentences.")
    print("Embeddings are saved as they are made: if you stop this run, starting it again resumes.")

    factories = _factories(args.embedder, settings)
    rows, stopped = [], []
    for kind in args.embedder:
        for tokens in args.chunk_tokens:
            for overlap in args.overlap:
                started = time.time()
                print(f"\n== {kind}, chunk_tokens={tokens}, overlap={overlap:.0%}")
                try:
                    rows += evaluate_retrieval(docs, None, tokens, overlap, args.k, settings.chunk_min_tokens,
                                               levels, verbose=True, make_retriever=factories[kind])
                    print(f"   done in {time.time() - started:.0f}s")
                except QuotaExhausted as error:
                    print(f"\n   STOPPED: {error}\n")
                    stopped.append(f"{kind} {tokens} tokens")
    if stopped:
        print(f"Not finished (daily quota): {', '.join(stopped)}. Results below cover only what finished.")
    if not rows:
        return

    summary = summarise(rows)
    args.out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    label = "-".join(args.embedder)
    _write_csv(args.out / f"retrieval_detail_{label}_{stamp}.csv", rows)
    _write_csv(args.out / f"retrieval_summary_{label}_{stamp}.csv", summary)
    table = to_markdown(summary)
    (args.out / f"retrieval_summary_{label}_{stamp}.md").write_text(table + "\n", encoding="utf-8")
    print("\n" + table)
    print(f"\nChart: python -m eval.plot_retrieval {args.out / f'retrieval_summary_{label}_{stamp}.csv'}")


if __name__ == "__main__":
    main()

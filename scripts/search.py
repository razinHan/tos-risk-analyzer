"""See what retrieval returns for an indexed document.

  python scripts/search.py tiktok_terms                       # top-k for every category
  python scripts/search.py tiktok_terms --category ter ltd
  python scripts/search.py tiktok_terms --query "they can delete my account"
"""
from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import get_settings  # noqa: E402
from core import taxonomy  # noqa: E402
from core.rag import make_retriever  # noqa: E402


def show(chunk, score: float) -> None:
    print(f"  [{score:.3f}] {chunk.chunk_id}  p.{chunk.page_start}  section: {chunk.section or '-'}")
    print(textwrap.indent(textwrap.shorten(chunk.text, 400), "      "))


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("doc_id")
    parser.add_argument("--category", nargs="*", help=f"category ids: {', '.join(taxonomy.BY_ID)}")
    parser.add_argument("--query")
    parser.add_argument("--k", type=int, default=settings.top_k)
    parser.add_argument("--embedder", default=settings.embedder, choices=["gemini", "local", "lexical"])
    args = parser.parse_args()

    retriever = make_retriever(args.embedder, persistent=True, settings=settings)
    if not retriever.store.has_doc(args.doc_id):
        sys.exit(f"'{args.doc_id}' is not indexed with {retriever.embedder.name}. Indexed: {retriever.store.doc_ids()}")

    if args.query:
        print(f"Query: {args.query}")
        for chunk, score in retriever.search(args.doc_id, args.query, args.k):
            show(chunk, score)
        return

    retriever.categories = taxonomy.get(args.category)
    for category_id, hits in retriever.retrieve(args.doc_id, args.k).items():
        print(f"\n== {taxonomy.BY_ID[category_id].name} ({category_id}) ==")
        for hit in hits:
            show(hit.chunk, hit.score)


if __name__ == "__main__":
    main()

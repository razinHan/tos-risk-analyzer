"""Clean, chunk, embed and store documents in ChromaDB.

  python scripts/index_documents.py data/tos_samples                     # uses TOS_EMBEDDER (default gemini)
  python scripts/index_documents.py data/tos_samples --embedder local
  python scripts/index_documents.py data/tos_samples/tiktok.pdf --replace  # re-index after changes
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import get_settings  # noqa: E402
from core.rag import ingest_and_index, make_retriever  # noqa: E402
from scripts.inspect_document import collect  # noqa: E402


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--embedder", default=settings.embedder, choices=["gemini", "local", "lexical"])
    parser.add_argument("--replace", action="store_true", help="re-index documents already in the store")
    args = parser.parse_args()

    retriever = make_retriever(args.embedder, persistent=True, settings=settings)
    print(f"Embedder: {retriever.embedder.name} | store: {settings.chroma_path}")
    for path in collect(args.paths):
        try:
            doc, chunks, _ = ingest_and_index(path, retriever, settings, replace=args.replace)
            print(f"  {doc.doc_id:40} {len(chunks):4} chunks")
        except Exception as error:
            print(f"  {path.name:40} ERROR: {error}")


if __name__ == "__main__":
    main()

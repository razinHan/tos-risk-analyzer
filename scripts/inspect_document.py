"""Check what cleaning and chunking do to your documents. No API key needed.

  python scripts/inspect_document.py data/tos_samples            # every PDF/TXT in the folder
  python scripts/inspect_document.py data/tos_samples/tiktok.pdf

For each document it writes two files to reports/:
  <doc>_cleaned.txt   the text exactly as the system will see it (page markers added)
  <doc>_chunks.txt    every chunk with its section and pages
Open a few of them and look for: words glued together, sentences cut in half, menus or
cookie banners that survived, and legal text that was wrongly removed (see "Removed" in the summary).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import get_settings  # noqa: E402
from core.chunking import chunk_document  # noqa: E402
from core.ingest import load_document  # noqa: E402
from core.text_utils import estimate_tokens  # noqa: E402

SUPPORTED = {".pdf", ".txt", ".md", ".html", ".htm"}


def collect(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for p in map(Path, paths):
        files += sorted(f for f in p.iterdir() if f.suffix.lower() in SUPPORTED) if p.is_dir() else [p]
    return files


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--out", type=Path, default=Path("reports"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    print(f"{'document':32} {'pages':>5} {'words':>7} {'chunks':>6} {'removed':>7} {'joined':>6}  note")
    for path in collect(args.paths):
        try:
            doc, report = load_document(path)
        except Exception as error:
            print(f"{path.name[:32]:32}  ERROR: {error}")
            continue
        chunks = chunk_document(doc, settings.chunk_max_tokens, settings.chunk_overlap_ratio, settings.chunk_min_tokens)

        with (args.out / f"{doc.doc_id}_cleaned.txt").open("w", encoding="utf-8") as f:
            for span in doc.pages:
                f.write(f"\n===== page {span.page} =====\n{doc.text[span.start:span.end]}\n")
            f.write("\n===== removed lines (examples) =====\n" + "\n".join(report.removed_examples) + "\n")
        with (args.out / f"{doc.doc_id}_chunks.txt").open("w", encoding="utf-8") as f:
            for c in chunks:
                f.write(f"\n----- {c.chunk_id} | pages {c.page_start}-{c.page_end} | ~{estimate_tokens(c.text)} tokens | section: {c.section or '-'}\n{c.text}\n")

        words = len(doc.text.split())
        removed = report.repeated_lines_removed + report.noise_lines_removed + report.duplicate_paragraphs_removed
        note = "very short: is this the full document?" if words < 800 else ""
        print(f"{doc.doc_id[:32]:32} {len(doc.pages):>5} {words:>7} {len(chunks):>6} {removed:>7} {report.wrapped_lines_joined:>6}  {note}")
    print(f"\nReports written to {args.out.resolve()}")


if __name__ == "__main__":
    main()

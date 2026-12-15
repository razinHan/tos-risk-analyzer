"""Build the Auditor's expert examples from the CLAUDETTE training split (run once).

  python scripts/build_reference_kb.py

Writes data/reference_examples.json and prints how many examples each category and grade has.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import get_settings  # noqa: E402
from core.references import build_from_eval_docs  # noqa: E402
from core.taxonomy import BY_ID  # noqa: E402
from eval.claudette import load_claudette_english  # noqa: E402


def main() -> None:
    settings = get_settings()
    docs = load_claudette_english(("train",))  # never validation/test: those are for evaluation
    index = build_from_eval_docs(docs)
    index.save(settings.reference_path)

    counts = Counter((c, e.level) for e in index.examples for c in e.categories)
    print(f"{len(index.examples)} expert examples from {len(docs)} training documents -> {settings.reference_path}\n")
    print(f"{'category':26} {'clearly fair':>12} {'potentially':>12} {'clearly unfair':>15}")
    for cid in sorted({c for c, _ in counts}):
        row = [counts[(cid, lvl)] for lvl in ("clearly_fair", "potentially_unfair", "clearly_unfair")]
        print(f"{BY_ID[cid].name:26} {row[0]:>12} {row[1]:>12} {row[2]:>15}")


if __name__ == "__main__":
    main()

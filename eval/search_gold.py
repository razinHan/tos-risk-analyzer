"""How did the legal experts label sentences containing some wording?

  python -m eval.search_gold "as is"
  python -m eval.search_gold "beyond our reasonable control" --show 20

Use it before changing a prompt or a query because of one document: it shows whether the
experts actually flag that kind of sentence, and in which category and at which level.

Only the training and validation splits are searched. The test split stays unseen, so
that the final Objective 2 numbers are not influenced by looking at it.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.taxonomy import BY_ID  # noqa: E402


def search(docs, phrase: str) -> list[tuple[str, str, list[str], str]]:
    """(company, level, categories, sentence) for every sentence containing the phrase as whole words."""
    pattern = re.compile(r"\b" + r"\s+".join(map(re.escape, phrase.split())) + r"\b", re.I)
    hits = []
    for doc in docs:
        for s in doc.sentences:
            text = doc.document.text[s.start : s.end]
            if pattern.search(text):
                hits.append((doc.company, s.level, sorted(s.categories), text))
    return hits


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("phrase")
    parser.add_argument("--show", type=int, default=10, help="how many example sentences to print")
    args = parser.parse_args()

    from eval.claudette import load_claudette_english

    docs = load_claudette_english(("train", "validation"))
    hits = search(docs, args.phrase)
    if not hits:
        print(f'No sentence contains "{args.phrase}".')
        return
    tagged = [h for h in hits if h[2]]
    print(f'"{args.phrase}": {len(hits)} sentences in {len({h[0] for h in hits})} documents; '
          f"{len(tagged)} tagged by the experts, {len(hits) - len(tagged)} not tagged.\n")
    counts = Counter((c, level) for _, level, cats, _ in tagged for c in cats)
    for (c, level), n in sorted(counts.items()):
        print(f"  {BY_ID[c].name:26} {level:20} {n}")
    print()
    for company, level, cats, text in (tagged + [h for h in hits if not h[2]])[: args.show]:
        label = ", ".join(BY_ID[c].name for c in cats) or "not tagged"
        print(f"- {company} [{label}; {level}]: {text[:220]}")


if __name__ == "__main__":
    main()

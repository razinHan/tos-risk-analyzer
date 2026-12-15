"""Split every file in data/raw automatically, in one go.

  python scripts\\split_all.py

For each raw file it finds the Terms and the Privacy title lines, writes
data/tos_samples/<site>_terms.txt and <site>_privacy.txt, and prints one summary line.
Everything is also saved to data/split_log.csv (a record of the curation step).

Check the summary: every site should have both parts with a sensible number of words.
Fix any site that does not with split_document.py (see the NEXT STEP column).
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.ingest import load_document, make_doc_id  # noqa: E402
from scripts.inspect_document import SUPPORTED  # noqa: E402
from scripts.split_document import TITLE_PATTERNS, auto_find, other_documents_after, write_parts  # noqa: E402

# Clean site names for file names: fixes typos and symbols in the raw file names.
SITE_NAMES = {
    "amazon_aws": "aws",
    "disney": "disneyplus",
    "linkedln": "linkedin",
    "openal": "openai",
    "x_twitter": "x",
    "microsoft_store": "microsoft_store",
}


def site_name(path: Path) -> str:
    slug = make_doc_id(path.stem)
    return SITE_NAMES.get(slug, slug)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--out", type=Path, default=Path("data/tos_samples"))
    parser.add_argument("--log", type=Path, default=Path("data/split_log.csv"))
    args = parser.parse_args()

    files = sorted(f for f in args.raw.iterdir() if f.suffix.lower() in SUPPORTED and not f.name.startswith("PUT_"))
    if not files:
        sys.exit(f"No PDF/TXT files found in {args.raw}")

    log = []
    print(f"{'site':16} {'terms':>7} {'privacy':>8}  next step")
    for path in files:
        site = site_name(path)
        row = {"raw_file": path.name, "site": site}
        try:
            doc, _ = load_document(path)
        except Exception as error:
            row["next_step"] = f"UNREADABLE ({error}). Re-capture this site."
            print(f"{site:16} {'-':>7} {'-':>8}  {row['next_step']}")
            log.append(row)
            continue

        found = auto_find(doc)
        written = write_parts(doc, site, [(k, t.offset) for k, t in found.items()], args.out) if found else []
        words = {w["part"]: w["words"] for w in written if w["path"] is not None}
        for kind in TITLE_PATTERNS:
            if kind in found:
                row[f"{kind}_title"] = found[kind].text
                row[f"{kind}_page"] = doc.page_at(found[kind].offset)
                row[f"{kind}_words"] = words.get(kind, 0)

        steps = []
        missing = [k for k in TITLE_PATTERNS if k not in found]
        quoted = f'"{path}"' if " " in str(path) or "+" in str(path) else str(path)
        if missing:
            steps.append(f"{' and '.join(missing)} not found: run  python scripts\\split_document.py {quoted} --list-headings")
        small = [k for k, n in words.items() if n < 800]
        if small:
            steps.append(f"{', '.join(small)} very short: check the title it picked in data\\split_log.csv")
        if found:
            others = other_documents_after(doc, max(t.offset for t in found.values()))
            if others:
                row["other_documents"] = "; ".join(f"p.{doc.page_at(o.offset)} {o.text}" for o in others)
                steps.append(
                    f'{others[0].text!r} follows on p.{doc.page_at(others[0].offset)}. To leave it out: '
                    f'python scripts\\split_document.py {quoted} --site {site} --auto --end "{others[0].text}"'
                )
        row["next_step"] = " | ".join(steps) or "OK"
        log.append(row)
        print(f"{site:16} {words.get('terms', '-'):>7} {words.get('privacy', '-'):>8}  {row['next_step']}")

    args.log.parent.mkdir(parents=True, exist_ok=True)
    fields = ["raw_file", "site", "terms_title", "terms_page", "terms_words", "privacy_title", "privacy_page",
              "privacy_words", "other_documents", "next_step"]
    with args.log.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(log)
    ok = sum(r.get("next_step") == "OK" for r in log)
    print(f"\n{ok}/{len(log)} sites split with no follow-up needed. Details: {args.log}")


if __name__ == "__main__":
    main()

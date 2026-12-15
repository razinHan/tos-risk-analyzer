"""Is every document in data/tos_samples ready for evaluation? Run until everything says READY.

  python scripts/check_dataset.py --init-manifest   # once: creates data/manifest.csv with one row per file
  (fill in the manifest columns in Excel, then:)
  python scripts/check_dataset.py                   # checks files + manifest, writes data/dataset_report.csv

Checks per file
  ERROR  no readable text (image-only PDF, e.g. "Microsoft Print to PDF")      -> re-save or copy the text
  ERROR  missing from the manifest, or a required manifest field is empty      -> fill in data/manifest.csv
  WARN   fewer than 800 words (copy may be incomplete)
  WARN   leftover website text (menus, marketing, image descriptions)          -> run split_document.py
  WARN   does not start with a document title                                  -> split_document.py
  WARN   may not be English
  WARN   two files are near-duplicates
A file is READY when it has no ERROR; read every WARN once and decide.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.ingest import load_document  # noqa: E402
from scripts.inspect_document import SUPPORTED  # noqa: E402

MANIFEST_FIELDS = [
    "file", "site", "doc_type", "source_url", "accessed_date", "capture_method",
    "last_updated_in_doc", "tosdr_service_id", "tosdr_grade", "tosdr_checked_date", "notes",
]
REQUIRED = ["file", "site", "doc_type", "source_url", "accessed_date", "capture_method"]
DOC_TYPES = {"terms", "privacy", "cookies", "guidelines", "other"}
CAPTURE_METHODS = {"save_as_pdf", "copied_text", "url"}

_WEB_LEFTOVERS = re.compile(
    r"^(?:the image shows|read customer story|navigation menu|skip to|sign up|sign in|log in|subscribe|"
    r"save your seat|view all|learn more|explore |get started|download the app|follow us|"
    r"cookie preferences|accept all|was this (?:page|article) helpful)",
    re.IGNORECASE,
)
_TITLE_WORDS = re.compile(r"terms|privacy|policy|agreement|conditions|statement|notice|guidelines|cookie", re.I)
_ENGLISH = {"the", "and", "to", "of", "you", "or", "we", "your", "in", "any", "for", "that", "is", "with", "by"}


def _doc_type_from_name(stem: str) -> str:
    last = stem.lower().rsplit("_", 1)[-1]
    return last if last in DOC_TYPES else ""


def _shingles(text: str, size: int = 8) -> set[int]:
    words = re.findall(r"\w+", text.lower())
    return {hash(" ".join(words[i : i + size])) for i in range(0, max(0, len(words) - size))}


def init_manifest(files: list[Path], manifest: Path) -> None:
    existing = {}
    if manifest.exists():
        with manifest.open(encoding="utf-8-sig") as f:
            existing = {row["file"]: row for row in csv.DictReader(f)}
    rows = []
    for path in files:
        row = existing.get(path.name) or {
            "file": path.name,
            "site": path.stem.rsplit("_", 1)[0] if _doc_type_from_name(path.stem) else path.stem,
            "doc_type": _doc_type_from_name(path.stem),
            "capture_method": "" if path.suffix.lower() == ".pdf" else "copied_text",  # PDFs: you say how it was made
        }
        rows.append({k: row.get(k, "") for k in MANIFEST_FIELDS})
    with manifest.open("w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig opens cleanly in Excel
        writer = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Manifest with {len(rows)} rows written to {manifest}. Fill in the empty columns, then run without --init-manifest.")


def check_file(path: Path, manifest_row: dict | None) -> tuple[list[str], list[str], dict]:
    errors, warnings, stats = [], [], {"words": 0, "pages": 0}
    try:
        doc, _ = load_document(path)
    except Exception as error:
        return [f"unreadable: {error}"], warnings, stats

    words = doc.text.split()
    stats.update(words=len(words), pages=len(doc.pages), text=doc.text)
    if len(words) < 800:
        warnings.append(f"only {len(words)} words: is the copy complete?")

    lines = [l.strip() for l in doc.text.split("\n") if l.strip()]
    # website buttons and menus are short; a long "Learn more about..." line is part of the policy itself
    leftovers = [l for l in lines if _WEB_LEFTOVERS.match(l) and len(l.split()) <= 8]
    if len(leftovers) >= 3:
        warnings.append(f"{len(leftovers)} website lines left, e.g. {leftovers[0][:50]!r}: run split_document.py")

    if not _TITLE_WORDS.search(" ".join(words[:300])):
        warnings.append(f"the first 300 words never mention terms/privacy/policy (starts {lines[0][:50]!r}): is this the right document?")

    sample = [w.lower().strip(".,;:()") for w in words[:2000]]
    if sample and sum(w in _ENGLISH for w in sample) / len(sample) < 0.12:
        warnings.append("may not be English")

    if manifest_row is None:
        errors.append("not in data/manifest.csv (run --init-manifest)")
    else:
        empty = [k for k in REQUIRED if not manifest_row.get(k, "").strip()]
        if empty:
            errors.append(f"manifest fields empty: {', '.join(empty)}")
        if manifest_row.get("doc_type") and manifest_row["doc_type"] not in DOC_TYPES:
            errors.append(f"doc_type must be one of {sorted(DOC_TYPES)}")
        if manifest_row.get("capture_method") and manifest_row["capture_method"] not in CAPTURE_METHODS:
            errors.append(f"capture_method must be one of {sorted(CAPTURE_METHODS)}")
        accessed = manifest_row.get("accessed_date", "").strip()
        if accessed:
            try:
                date.fromisoformat(accessed)
            except ValueError:
                errors.append("accessed_date must look like 2026-12-09")
    return errors, warnings, stats


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", nargs="?", type=Path, default=Path("data/tos_samples"))
    parser.add_argument("--manifest", type=Path, default=Path("data/manifest.csv"))
    parser.add_argument("--init-manifest", action="store_true")
    args = parser.parse_args()

    files = sorted(f for f in args.folder.iterdir() if f.suffix.lower() in SUPPORTED and not f.name.startswith("PUT_"))
    if not files:
        sys.exit(f"No PDF/TXT/MD/HTML files in {args.folder}")
    if args.init_manifest:
        init_manifest(files, args.manifest)
        return

    manifest = {}
    if args.manifest.exists():
        with args.manifest.open(encoding="utf-8-sig") as f:
            manifest = {row["file"]: row for row in csv.DictReader(f)}

    results = []
    for path in files:
        errors, warnings, stats = check_file(path, manifest.get(path.name))
        results.append({"path": path, "errors": errors, "warnings": warnings, **stats})

    texts = [(r["path"].name, _shingles(r.get("text", ""))) for r in results if r.get("text")]
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            a, b = texts[i][1], texts[j][1]
            if a and b and len(a & b) / min(len(a), len(b)) > 0.6:
                for r in results:
                    if r["path"].name in (texts[i][0], texts[j][0]):
                        other = texts[j][0] if r["path"].name == texts[i][0] else texts[i][0]
                        r["warnings"].append(f"largely the same text as {other}")

    orphan_rows = sorted(set(manifest) - {f.name for f in files})
    print(f"{'file':38} {'status':7} {'words':>6} {'pages':>5}  issues")
    for r in results:
        status = "ERROR" if r["errors"] else ("WARN" if r["warnings"] else "READY")
        issues = "; ".join(r["errors"] + r["warnings"])
        print(f"{r['path'].name[:38]:38} {status:7} {r['words']:>6} {r['pages']:>5}  {issues}")
    for name in orphan_rows:
        print(f"{name[:38]:38} {'ERROR':7} {'':>6} {'':>5}  in manifest but file not found")

    report = args.manifest.parent / "dataset_report.csv"
    with report.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["file", "status", "words", "pages", "errors", "warnings"])
        for r in results:
            status = "ERROR" if r["errors"] else ("WARN" if r["warnings"] else "READY")
            writer.writerow([r["path"].name, status, r["words"], r["pages"], "; ".join(r["errors"]), "; ".join(r["warnings"])])

    ready = sum(not r["errors"] for r in results)
    print(f"\n{ready}/{len(results)} files ready (no errors). Report: {report}")
    sites = {(manifest.get(r['path'].name) or {}).get("site", "") for r in results} - {""}
    if sites:
        print(f"{len(sites)} sites in the manifest.")


if __name__ == "__main__":
    main()

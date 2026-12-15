"""Split one collected file into its legal documents and drop everything else.

Your copied PDFs often hold several documents (terms, privacy policy, cookie policy) plus
website text that is not a contract (menus, marketing pages, image descriptions). This
script cuts the cleaned text at the title line of each document, writes each part to its
own .txt file, and discards whatever comes before the first title.

Automatic (finds the title lines itself):
  python scripts\\split_document.py data\\raw\\Google.pdf --site google --auto

Manual (when automatic picks the wrong line):
  python scripts\\split_document.py data\\raw\\Google.pdf --list-headings
  python scripts\\split_document.py data\\raw\\Google.pdf --site google --part terms="Google Terms of Service" --part privacy="Google Privacy Policy"

A part may start at the beginning of any line, not only a title, when the title was not copied:
  ... --part terms="Effective 30 July 2026" --part privacy="Effective 30 November 2026"

Cut out a section between parts (e.g. an old version of the terms) by naming it skip:
  ... --part terms="Part A: New version" --part skip="Part B: Old version" --part privacy="(Last Updated"

Stop the last part early (e.g. a cookie policy or the website footer follows):
  ... --end "Cookies Policy"

Parts are searched for in the order given, each after the previous one.

Output: data/tos_samples/<site>_terms.txt and <site>_privacy.txt. Each part runs from its title
line to the next part's title (the last part runs to the end, or to --end). Page breaks are kept.
This is the dataset curation step: the same rule is applied to every site.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.ingest import load_document, make_doc_id  # noqa: E402
from core.models import Document  # noqa: E402
from core.text_utils import is_heading, normalise_for_match  # noqa: E402

# What the title line of each kind of document usually contains.
TITLE_PATTERNS = {
    "terms": re.compile(
        r"\b(?:terms\s+of\s+(?:service|use|sale)|terms\s+(?:and|&)\s+conditions|conditions\s+of\s+use|"
        r"(?:user|subscriber|customer|services?|member)\s+agreement)\b",
        re.I,
    ),
    "privacy": re.compile(r"\bprivacy\s+(?:policy|statement|notice)\b", re.I),
}
# Other documents that often follow in the same file. Reported, never cut automatically,
# because the same words can be a heading inside a policy.
OTHER_PATTERN = re.compile(
    r"\b(?:cookies?\s+(?:policy|notice|statement)|community\s+(?:guidelines|standards)|acceptable\s+use\s+policy|"
    r"copyright\s+policy|advertising\s+polic(?:y|ies)|data\s+processing\s+(?:addendum|agreement)|"
    r"intellectual\s+property\s+policy|refund\s+policy)\b",
    re.I,
)
SKIP = "skip"  # a part with this name is cut out and not written (e.g. an old version of the terms)
LONG_LINE_WORDS = 15  # a "real paragraph" has at least this many words
LOOKAHEAD_LINES = 120  # blank lines count too, so about 60 paragraphs
GOOD_SCORE = 250  # words of real paragraphs right after a title line


@dataclass
class TitleLine:
    kind: str
    offset: int
    text: str
    score: int  # words in long paragraphs within the next LOOKAHEAD_LINES lines


def _lines_with_offsets(doc: Document) -> list[tuple[int, str]]:
    out, offset = [], 0
    for line in doc.text.split("\n"):
        out.append((offset, line))
        offset += len(line) + 1
    return out


_NUMBERED = re.compile(r"^(?:\d+(?:\.\d+)*|[A-Za-z]|[IVXivx]{1,5})[.)]\s|^(?:section|article|part)\s", re.I)


def _is_title_candidate(line: str) -> bool:
    """A short line that could be a document title. Numbered headings ("7. Privacy Policy")
    are sections inside a document, never the start of a new one."""
    s = line.strip()
    words = s.split()
    return 0 < len(words) <= 14 and len(s) <= 120 and s[-1] not in ".;," and not _NUMBERED.match(s)


def _is_document_title(line: str) -> bool:
    return _is_title_candidate(line) and (
        any(p.search(line) for p in TITLE_PATTERNS.values()) or bool(OTHER_PATTERN.search(line))
    )


def _score(lines: list[tuple[int, str]], index: int) -> int:
    """Words of real paragraphs after a title line, counted only up to the next document title.
    A menu ("Terms of Service / Privacy Policy / Cookies") scores 0: the next line is another title."""
    total = 0
    for _, line in lines[index + 1 : index + 1 + LOOKAHEAD_LINES]:
        if _is_document_title(line):
            break
        words = len(line.split())
        if words >= LONG_LINE_WORDS:
            total += words
    return total


def find_titles(doc: Document, pattern: re.Pattern, kind: str) -> list[TitleLine]:
    lines = _lines_with_offsets(doc)
    return [
        TitleLine(kind, offset, line.strip(), _score(lines, i))
        for i, (offset, line) in enumerate(lines)
        if _is_title_candidate(line) and pattern.search(line)
    ]


def auto_find(doc: Document) -> dict[str, TitleLine]:
    """The start of each document: the first title line followed by real paragraphs.
    Navigation links ("Terms of Service" in a menu) are skipped because short menu lines follow them."""
    found = {}
    lines = _lines_with_offsets(doc)
    for kind, pattern in TITLE_PATTERNS.items():
        candidates = find_titles(doc, pattern, kind)
        good = [c for c in candidates if c.score >= GOOD_SCORE]
        if good:
            found[kind] = _include_stacked_titles(lines, good[0], pattern)
        elif candidates and max(c.score for c in candidates) >= 80:
            found[kind] = _include_stacked_titles(lines, max(candidates, key=lambda c: c.score), pattern)
    return found


def _include_stacked_titles(lines: list[tuple[int, str]], title: TitleLine, pattern: re.Pattern) -> TitleLine:
    """Pages often show a title twice in a row ("GitHub General Privacy Statement" then
    "GitHub Privacy Statement"). Start at the first of them so no title words are left behind."""
    index = next(i for i, (offset, _) in enumerate(lines) if offset == title.offset)
    steps = 0
    while steps < 2:
        previous = index - 1
        while previous >= 0 and not lines[previous][1].strip():
            previous -= 1
        if previous < 0 or not (_is_title_candidate(lines[previous][1]) and pattern.search(lines[previous][1])):
            break
        index, steps = previous, steps + 1
    offset, text = lines[index]
    return TitleLine(title.kind, offset, text.strip(), title.score)


def find_line(doc: Document, title: str, after: int = 0) -> int | None:
    """Character offset of the first line, at or after `after`, that equals `title` or starts
    with it (ignoring case, spacing and curly quotes). Starting text works for documents whose
    title was not copied, e.g. "Effective 30 July 2026"."""
    target = normalise_for_match(title)
    if not target:
        return None
    for offset, line in _lines_with_offsets(doc):
        if offset >= after and normalise_for_match(line).startswith(target):
            return offset
    return None


def slice_with_pages(doc: Document, start: int, end: int) -> str:
    """Text between two offsets, with a form feed wherever the original had a page break."""
    pieces = []
    for span in doc.pages:
        s, e = max(start, span.start), min(end, span.end)
        if s < e:
            pieces.append(doc.text[s:e].strip())
    return "\f".join(p for p in pieces if p)


def write_parts(doc: Document, site: str, starts: list[tuple[str, int]], out: Path, end: int | None = None) -> list[dict]:
    """starts: [(part name, offset)], any order. Returns one summary dict per written file."""
    starts = sorted(starts, key=lambda item: item[1])
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for i, (name, start) in enumerate(starts):
        stop = starts[i + 1][1] if i + 1 < len(starts) else (end if end and end > start else len(doc.text))
        text = slice_with_pages(doc, start, stop)
        if name == SKIP:
            written.append({"part": SKIP, "path": None, "words": len(text.split()), "pages": text.count("\f") + 1,
                            "page_start": doc.page_at(start)})
            continue
        path = out / f"{site}_{name}.txt"
        path.write_text(text + "\n", encoding="utf-8")
        written.append({"part": name, "path": path, "words": len(text.split()), "pages": text.count("\f") + 1,
                        "page_start": doc.page_at(start)})
    return written


def other_documents_after(doc: Document, after: int) -> list[TitleLine]:
    return [t for t in find_titles(doc, OTHER_PATTERN, "other") if t.offset > after and t.score >= GOOD_SCORE]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("path", type=Path)
    parser.add_argument("--site", help="short site name used in file names, e.g. github")
    parser.add_argument("--auto", action="store_true", help="find the terms and privacy title lines automatically")
    parser.add_argument("--part", action="append", default=[], metavar='NAME="Title line"')
    parser.add_argument("--end", help="title line where the last part should stop (e.g. a cookie policy)")
    parser.add_argument("--list-headings", action="store_true", help="print candidate title lines and exit")
    parser.add_argument("--out", type=Path, default=Path("data/tos_samples"))
    args = parser.parse_args()

    doc, _ = load_document(args.path)

    if args.list_headings or not (args.part or args.auto):
        print(f"Candidate title lines in {args.path.name} (page | words of text after it | line):")
        for offset, line in _lines_with_offsets(doc):
            if is_heading(line) and len(line.split()) >= 2:
                lines = _lines_with_offsets(doc)
                index = next(i for i, (o, _) in enumerate(lines) if o == offset)
                print(f"  p.{doc.page_at(offset):<3} {_score(lines, index):>5}  {line.strip()}")
        return

    site = make_doc_id(args.site or args.path.stem)
    starts: list[tuple[str, int]] = []
    if args.auto:
        for kind, title in auto_find(doc).items():
            print(f"{kind:8} starts p.{doc.page_at(title.offset):<3} at: {title.text!r}")
            starts.append((kind, title.offset))
        missing = set(TITLE_PATTERNS) - {k for k, _ in starts}
        for kind in sorted(missing):
            print(f"{kind:8} NOT FOUND. Use --list-headings and --part {kind}=\"<title line>\".")
    cursor = 0  # each --part is searched for after the previous one, in the order given
    for item in args.part:
        if "=" not in item:
            sys.exit(f'--part needs NAME="start of a line", got: {item}')
        name, title = item.split("=", 1)
        title = title.strip().strip('"')
        position = find_line(doc, title, after=cursor)
        if position is None:
            sys.exit(f'No line starting with "{title}" found{" after the previous part" if cursor else ""}. '
                     f"Run with --list-headings, or copy the exact start of the line from the PDF.")
        name = make_doc_id(name)
        starts = [s for s in starts if s[0] != name or name == SKIP] + [(name, position)]
        cursor = position + 1
    if not starts:
        sys.exit("Nothing to split.")

    end = None
    if args.end:
        end = find_line(doc, args.end, after=max(o for _, o in starts) + 1)
        if end is None:
            sys.exit(f'--end title line not found after the last part: "{args.end}"')

    first = min(o for _, o in starts)
    dropped = doc.text[:first].strip()
    if dropped:
        print(f"Dropped {len(dropped.split())} words before the first title, starting: {dropped[:80]!r}")
    for part in write_parts(doc, site, starts, args.out, end):
        if part["path"] is None:
            print(f"Skipped {part['words']} words from p.{part['page_start']}")
        else:
            print(f"Wrote {part['path']}  ({part['words']} words, {part['pages']} pages)")
    if end:
        tail = doc.text[end:].strip()
        print(f"Dropped {len(tail.split())} words after --end")
    if not end:
        for other in other_documents_after(doc, max(o for _, o in starts)):
            print(f"NOTE: another document may start on p.{doc.page_at(other.offset)}: {other.text!r}. "
                  f"To leave it out, add --end \"{other.text}\"")


if __name__ == "__main__":
    main()

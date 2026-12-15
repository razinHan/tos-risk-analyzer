"""Analyse a Terms of Service document with the agents and write a readable report.

  python scripts/analyze.py data/tos_samples/github_terms.txt --embedder lexical
  python scripts/analyze.py data/tos_samples/github_terms.txt --mode 2        # Auditor+Translator merged
  python scripts/analyze.py data/tos_samples/github_terms.txt --mode 1        # single-prompt baseline
  python scripts/analyze.py data/tos_samples/github_terms.txt --full-scan     # Scanner reads every passage

  python scripts/analyze.py data/tos_samples/github_terms.txt --model gemini-3.6-flash   # if the default is busy
  python scripts/analyze.py data/tos_samples/github_terms.txt --embedder lexical --find "refuse or remove"
        # why was a clause missed? (re-uses saved answers: no new Gemini calls)

Writes reports/<doc>_report.md (open it to read) and reports/<doc>_report.json (for the app).
Every Gemini answer is cached, so running the same command again is instant and free.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import get_settings  # noqa: E402
from core.embeddings import QuotaExhausted  # noqa: E402
from core.pipeline import analyze  # noqa: E402


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("path")
    parser.add_argument("--embedder", default=settings.embedder, choices=["lexical", "gemini", "local", "hybrid", "hybrid-local"])
    parser.add_argument("--mode", type=int, choices=[1, 2, 3], default=settings.agent_mode)
    parser.add_argument("--full-scan", action="store_true")
    parser.add_argument("--model", default=settings.llm_model,
                        help="Gemini model, e.g. gemini-3.6-flash if the default is busy (default from .env)")
    parser.add_argument("--out", type=Path, default=settings.reports_path)
    parser.add_argument("--find", action="append", default=[], metavar="TEXT",
                        help='diagnose a clause you expected, e.g. --find "refuse or remove" (repeatable)')
    args = parser.parse_args()

    settings = replace(settings, llm_model=args.model)
    trace: dict = {}
    try:
        report = analyze(args.path, settings, mode=args.mode, embedder=args.embedder, full_scan=args.full_scan, trace=trace)
    except QuotaExhausted as error:
        sys.exit(f"\nSTOPPED: {error}")

    suffix = {1: "_baseline", 2: "_2agents", 3: ""}[args.mode] + ("_fullscan" if args.full_scan else "")
    report.doc_id += suffix
    json_path, md_path = report.save(args.out)
    print(f"\nGrade {report.grade}: {report.grade_reason}")
    for f in report.sorted_findings()[:5]:
        print(f"  [{f.risk_level or '?':6}] {f.category_name} (p.{f.page}): {f.plain_warning or f.quote[:100]}")
    if len(report.findings) > 5:
        print(f"  ... and {len(report.findings) - 5} more")
    print(f"\nReport: {md_path}\nData:   {json_path}")

    if args.find and args.mode != 1:
        from core.diagnose import diagnose, summary

        print("\n== Diagnosis ==")
        for line in summary(trace):
            print(line)
        for text in args.find:
            print()
            for line in diagnose(trace, text):
                print(line)


if __name__ == "__main__":
    main()

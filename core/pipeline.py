"""Analyse one document end to end. Used by scripts/analyze.py, the evaluation and the web app.

  load + clean -> chunk -> index -> retrieve per category -> Scanner -> verify quotes
  -> Auditor (rubric + expert examples) -> Translator -> grade -> Report
"""
from __future__ import annotations

import time
from pathlib import Path

from config import Settings, get_settings

from . import scoring
from .agents.agents import run_auditor, run_baseline, run_scanner, run_translator
from .chunking import chunk_document
from .ingest import load_document
from .models import Document
from .references import ReferenceIndex
from .report import Report
from .retriever import Candidate, Retriever


def _union(spans: list[tuple[int, int]]) -> int:
    total, end = 0, -1
    for s, e in sorted(spans):
        if s > end:
            total += e - s
        elif e > end:
            total += e - end
        end = max(end, e)
    return total


def _merge(spans: list[tuple[int, int]]) -> list[list[int]]:
    """Overlapping passages merged, so the web app's document map can shade what the Scanner read."""
    out: list[list[int]] = []
    for s, e in sorted(spans):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


def analyze(
    source: str | Path | Document,
    settings: Settings | None = None,
    llm=None,
    retriever=None,
    refs: ReferenceIndex | None = None,
    mode: int | None = None,
    embedder: str | None = None,
    full_scan: bool = False,
    log=print,
    trace: dict | None = None,
) -> Report:
    """mode 3 = Scanner, Auditor, Translator; 2 = Auditor and Translator merged; 1 = single-prompt baseline.
    full_scan = send every chunk to the Scanner instead of only retrieved ones (ablation)."""
    from .llm import make_llm
    from .rag import make_retriever

    settings = settings or get_settings()
    mode = mode or settings.agent_mode
    started = time.time()
    llm = llm or make_llm(settings)
    doc = source if isinstance(source, Document) else load_document(source)[0]
    log(f"Analysing {doc.title} ({len(doc.text.split())} words, {len(doc.pages)} pages)")

    usage_before = (llm.usage.calls, llm.usage.cached)
    stats: dict = {"words": len(doc.text.split()), "pages": len(doc.pages)}
    retrieval_name = "none (single prompt)"

    if mode == 1:
        findings, scan = run_baseline(llm, doc, log)
    else:
        chunks = chunk_document(doc, settings.chunk_max_tokens, settings.chunk_overlap_ratio, settings.chunk_min_tokens)
        if full_scan:
            candidates = [Candidate(chunk=c) for c in chunks]
            retrieval_name = "none (full scan)"
        else:
            retriever = retriever or make_retriever(embedder, persistent=False, settings=settings)
            retriever.index(doc, chunks, replace=True)
            candidates = Retriever.candidates(retriever.retrieve(doc.doc_id, k=settings.top_k))
            retrieval_name = f"{getattr(retriever, 'name', None) or retriever.embedder.name}, top {settings.top_k} per category"
        coverage = _union([(c.chunk.start, c.chunk.end) for c in candidates]) / max(1, len(doc.text))
        stats.update(chunks=len(chunks), passages_scanned=len(candidates), coverage=round(coverage, 3),
                     read_spans=_merge([(c.chunk.start, c.chunk.end) for c in candidates]))
        log(f"  Retrieval: {len(candidates)} of {len(chunks)} passages ({coverage:.0%} of the text) go to the Scanner")

        findings, scan = run_scanner(llm, doc, candidates, settings.scanner_batch_tokens, log)
        log(f"  Verifier: {scan.exact + scan.fuzzy} quotes verified ({scan.fuzzy} fuzzy), {scan.rejected} rejected")
        if findings:
            if refs is None:
                refs = ReferenceIndex.load(settings.reference_path)
                if refs is None:
                    log("  Note: no expert examples (run scripts/build_reference_kb.py); the Auditor uses the rubric only")
            run_auditor(llm, doc, findings, refs, settings.precedents_per_finding, settings.auditor_batch,
                        combined=(mode == 2), log=log)
            if mode == 3:
                run_translator(llm, doc, findings, settings.auditor_batch, log)

    if trace is not None:
        trace.update(doc=doc, passages=scan.passages, raw=scan.raw_items, findings=findings)
    levels = scoring.category_levels(findings)
    letter, reason = scoring.grade(levels)
    stats.update(
        scanner_raw=scan.raw, verified_exact=scan.exact, verified_fuzzy=scan.fuzzy,
        rejected_quotes=scan.rejected, merged_duplicates=scan.merged_duplicates,
        rejected_examples=scan.rejected_examples,
        not_assessed=sum(not f.risk_level for f in findings),
        llm_calls=llm.usage.calls - usage_before[0], llm_cached=llm.usage.cached - usage_before[1],
        seconds=round(time.time() - started, 1),
    )
    report = Report(
        doc_id=doc.doc_id, title=doc.title, source=doc.source,
        analysed_at=time.strftime("%Y-%m-%d %H:%M"),
        settings={"model": llm.model, "agents": {1: "1 (single prompt)", 2: 2, 3: 3}[mode],
                  "retrieval": retrieval_name, "chunk_tokens": settings.chunk_max_tokens,
                  "overlap": settings.chunk_overlap_ratio, "thinking": settings.llm_thinking or "default"},
        grade=letter, grade_reason=reason, points=scoring.points(levels),
        category_levels=levels, findings=findings, stats=stats, document_text=doc.text,
    )
    log(f"  Grade {letter}: {reason} ({stats['llm_calls']} Gemini calls, {stats['llm_cached']} from cache, {stats['seconds']}s)")
    return report

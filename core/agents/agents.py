"""The three agents (and the 2-agent and single-prompt variants).

  Scanner     reads the retrieved passages, returns sentences + category      (1 call per ~12k tokens)
  [verifier]  plain code: every quote must exist in the document              (no AI)
  Auditor     rates each verified clause with the rubric + expert examples    (1 call per 15 clauses)
  Translator  rewrites each assessed clause in plain English                  (1 call per 15 clauses)

  2-agent mode: Auditor and Translator in one call (combined=True).
  Baseline:     one prompt reads the whole document and does everything (for comparison).

Each agent works in batches, so a document costs a handful of calls, not one per clause.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Iterable

from .. import rubric
from ..chunking import section_at, section_index
from ..models import Chunk, Document
from ..report import Finding, Precedent
from ..retriever import Candidate
from ..schemas import AuditResult, BaselineResult, CombinedResult, ScanResult, TranslationResult
from ..taxonomy import BY_ID
from ..text_utils import estimate_tokens
from ..verify import verify_quote
from . import prompts as P

Log = Callable[[str], None]


@dataclass
class ScanStats:
    raw: int = 0
    exact: int = 0
    fuzzy: int = 0
    rejected: int = 0
    merged_duplicates: int = 0
    rejected_examples: list[str] = field(default_factory=list)
    # for diagnosis (--trace / --find): what the Scanner was shown and everything it answered
    passages: list[dict] = field(default_factory=list)
    raw_items: list[dict] = field(default_factory=list)


def _even(items: list, batch_size: int) -> list[list]:
    """Split into as few batches as batch_size allows, of nearly equal size (16 -> 8 + 8, not 15 + 1)."""
    if not items:
        return []
    count = -(-len(items) // batch_size)
    size = -(-len(items) // count)
    return [items[i : i + size] for i in range(0, len(items), size)]


def _batches(items: list, size_of: Callable, limit: float) -> Iterable[list]:
    """As few batches as `limit` allows, of nearly equal total size (6,100 tokens at a 6,000 limit
    becomes 2 x ~3,050, not 6,000 + 100), keeping the items in order."""
    sizes = [size_of(item) for item in items]
    if not items:
        return
    count = max(1, -(-int(sum(sizes)) // int(limit)))
    target = sum(sizes) / count
    batch, total = [], 0
    for item, size in zip(items, sizes):
        if batch and total + size / 2 > target and count > 1:
            yield batch
            batch, total, count = [], 0, count - 1
            target = (sum(sizes) - sum(sizes[: items.index(item)])) / count
        batch.append(item)
        total += size
    if batch:
        yield batch


# ====================================================================== Scanner
def _passage(label: str, candidate: Candidate) -> str:
    """The Scanner is not told which categories a passage was retrieved for: in the GitHub test,
    that hint coincided with it skipping a liability clause retrieved only for 'Contract by using'."""
    chunk = candidate.chunk
    where = f"page {chunk.page_start}" + (f"; section: {chunk.section}" if chunk.section else "")
    return f"[{label}] ({where})\n{chunk.text}"


def run_scanner(llm, doc: Document, candidates: list[Candidate], batch_tokens: int, log: Log = print) -> tuple[list[Finding], ScanStats]:
    labelled = [(f"P{i + 1}", c) for i, c in enumerate(candidates)]
    chunks = {label: c.chunk for label, c in labelled}
    raw = []
    batches = list(_batches(labelled, lambda lc: estimate_tokens(lc[1].chunk.text) + 30, batch_tokens))
    for n, batch in enumerate(batches, start=1):
        log(f"  Scanner: passages {batch[0][0]}-{batch[-1][0]} (call {n}/{len(batches)})")
        passages = "\n\n".join(_passage(label, c) for label, c in batch)
        result = llm.generate(P.SCANNER_SYSTEM, P.SCANNER_PROMPT.format(title=doc.title, passages=passages), ScanResult, "scanner")
        raw += [(f, chunks.get(f.chunk_id.strip("[] ")), n) for f in result.findings]
    findings, stats = verify_and_merge(doc, [(f.category, f.quote, f.why, chunk) for f, chunk, _ in raw])
    stats.passages = [
        {"label": label, "chunk_id": c.chunk.chunk_id, "start": c.chunk.start, "end": c.chunk.end,
         "page": c.chunk.page_start, "section": c.chunk.section, "retrieved_for": c.categories,
         "call": next(n for n, b in enumerate(batches, start=1) if any(lbl == label for lbl, _ in b))}
        for label, c in labelled
    ]
    for item, (f, _, n) in zip(stats.raw_items, raw):
        item.update(passage=f.chunk_id, call=n)
    return findings, stats


def verify_and_merge(doc: Document, items: list[tuple[str, str, str, Chunk | None]], extra: list[dict] | None = None):
    """Verify every quote, drop the unverifiable, merge overlapping findings of the same category.
    `extra` (optional, same length as items) carries fields to copy onto each Finding (baseline)."""
    stats = ScanStats(raw=len(items))
    sections = section_index(doc)
    kept: list[tuple[Finding, dict]] = []
    for i, (category, quote, note, chunk) in enumerate(items):
        verified = verify_quote(doc, chunk, quote)
        stats.raw_items.append({"category": category, "quote": quote,
                                "verified": verified.method if verified else "rejected",
                                "start": verified.start if verified else None, "end": verified.end if verified else None})
        if verified is None:
            stats.rejected += 1
            if len(stats.rejected_examples) < 10:
                stats.rejected_examples.append(quote[:160])
            continue
        setattr(stats, verified.method, getattr(stats, verified.method) + 1)
        kept.append((
            Finding(
                id="", category=category, category_name=BY_ID[category].name,
                quote=doc.text[verified.start : verified.end], start=verified.start, end=verified.end,
                page=doc.page_at(verified.start), section=section_at(sections, verified.start),
                chunk_id=chunk.chunk_id if chunk else "", verification=verified.method,
                similarity=verified.similarity, scanner_note=note,
            ),
            (extra or [{}] * len(items))[i],
        ))

    kept.sort(key=lambda fe: (fe[0].category, fe[0].start))
    merged: list[tuple[Finding, dict]] = []
    for finding, fields in kept:
        last = merged[-1][0] if merged else None
        if last and last.category == finding.category and finding.start < last.end:
            last.end = max(last.end, finding.end)
            last.quote = doc.text[last.start : last.end]
            stats.merged_duplicates += 1
            continue
        merged.append((finding, fields))

    merged.sort(key=lambda fe: (fe[0].start, fe[0].category))
    findings = []
    for n, (finding, fields) in enumerate(merged, start=1):
        finding.id = f"F{n}"
        for key, value in fields.items():
            setattr(finding, key, value)
        findings.append(finding)
    return findings, stats


# ====================================================================== Auditor (and combined)
def _context(doc: Document, f: Finding, width: int = 300) -> str:
    start, end = max(0, f.start - width), min(len(doc.text), f.end + width)
    text = " ".join(doc.text[start:end].split())
    return ("..." if start else "") + text + ("..." if end < len(doc.text) else "")


def _apply_audit(f: Finding, item, shown: dict) -> None:
    level = item.risk_level
    if rubric.rule_text(rubric.rule_id(f.category, level)).startswith("Not used"):
        level = "Medium"  # the experts never use this level for this category
    f.risk_level = level
    f.rule_id = rubric.rule_id(f.category, level)  # the level decides; keep id and level consistent
    f.rule_text = rubric.rule_text(f.rule_id)
    f.reason = item.reason.strip()
    relied = [shown[p] for p in item.precedent_ids if p in shown]
    f.precedents = [Precedent(e.id, e.text, e.risk_level, e.company) for e in (relied or shown.values())]


def _apply_translation(f: Finding, item) -> None:
    f.plain_warning, f.what_it_means, f.what_you_can_do = (
        item.plain_warning.strip(), item.what_it_means.strip(), item.what_you_can_do.strip())


def run_auditor(llm, doc: Document, findings: list[Finding], refs, k: int, batch_size: int,
                combined: bool = False, log: Log = print) -> int:
    """Fills risk fields (and plain-English fields if combined). Returns the number of calls made."""
    by_id = {f.id: f for f in findings}
    pending = list(findings)
    calls = 0
    for attempt in (1, 2):  # second pass only for findings the model skipped
        batches = _even(pending, batch_size)
        for n, batch in enumerate(batches, start=1):
            name = "Auditor+Translator" if combined else "Auditor"
            log(f"  {name}: findings {batch[0].id}-{batch[-1].id} (call {n}/{len(batches)}{', retry' if attempt == 2 else ''})")
            blocks, shown = [], {}
            for f in batch:
                examples = refs.similar(f.category, f.quote, k) if refs else []
                shown[f.id] = {e.id: e for e in examples}
                precedents = "\n".join(
                    f'  [{e.id}] experts: {e.level.replace("_", " ")} ({e.risk_level}): "{e.text[:400]}"' for e in examples
                ) or "  (none available)"
                blocks.append(P.AUDITOR_FINDING.format(
                    finding_id=f.id, category_name=f.category_name, category_id=f.category,
                    section=f.section or "-", quote=f.quote, context=_context(doc, f),
                    rubric=rubric.describe(f.category), precedents=precedents))
            prompt = P.AUDITOR_PROMPT.format(title=doc.title, findings="\n\n".join(blocks))
            if combined:
                items = llm.generate(P.COMBINED_SYSTEM, prompt, CombinedResult, "auditor+translator").items
            else:
                items = llm.generate(P.AUDITOR_SYSTEM, prompt, AuditResult, "auditor").audits
            calls += 1
            for item in items:
                f = by_id.get(item.finding_id.strip())
                if f is None or f.id not in shown:
                    continue
                _apply_audit(f, item, shown[f.id])
                if combined:
                    _apply_translation(f, item)
        pending = [f for f in findings if not f.risk_level]
        if not pending:
            break
    return calls


# ====================================================================== Translator
def run_translator(llm, doc: Document, findings: list[Finding], batch_size: int, log: Log = print) -> int:
    by_id = {f.id: f for f in findings}
    pending = [f for f in findings if f.risk_level]
    calls = 0
    for attempt in (1, 2):
        batches = _even(pending, batch_size)
        for n, batch in enumerate(batches, start=1):
            log(f"  Translator: findings {batch[0].id}-{batch[-1].id} (call {n}/{len(batches)}{', retry' if attempt == 2 else ''})")
            blocks = [P.TRANSLATOR_FINDING.format(finding_id=f.id, category_name=f.category_name,
                                                  risk_level=f.risk_level, quote=f.quote, reason=f.reason) for f in batch]
            prompt = P.TRANSLATOR_PROMPT.format(title=doc.title, findings="\n\n".join(blocks))
            allowed = {f.id for f in batch}
            for item in llm.generate(P.TRANSLATOR_SYSTEM, prompt, TranslationResult, "translator").translations:
                if item.finding_id.strip() in allowed:
                    _apply_translation(by_id[item.finding_id.strip()], item)
            calls += 1
        pending = [f for f in findings if f.risk_level and not f.plain_warning]
        if not pending:
            break
    return calls


# ====================================================================== Single-prompt baseline
def run_baseline(llm, doc: Document, log: Log = print) -> tuple[list[Finding], ScanStats]:
    """Whole document, one call, no retrieval, no rubric, no expert examples (the baseline)."""
    log("  Baseline: whole document in one call")
    result = llm.generate(P.BASELINE_SYSTEM, P.BASELINE_PROMPT.format(title=doc.title, text=doc.text), BaselineResult, "baseline")
    whole = Chunk(f"{doc.doc_id}::all", doc.doc_id, 0, doc.text, 0, len(doc.text), 1, doc.page_at(len(doc.text) - 1))
    items = [(f.category, f.quote, "", whole) for f in result.findings]
    extra = [{
        "risk_level": f.risk_level, "rule_id": rubric.rule_id(f.category, f.risk_level),
        "rule_text": rubric.rule_text(rubric.rule_id(f.category, f.risk_level)),
        "reason": f.reason, "plain_warning": f.plain_warning,
    } for f in result.findings]
    findings, stats = verify_and_merge(doc, items, extra)
    for f in findings:
        f.chunk_id = ""
    return findings, stats

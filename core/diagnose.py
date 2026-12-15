"""Why was a clause missed? Follow one sentence through the pipeline.

For a piece of text you expected in the report, says where it is in the document, whether
retrieval sent it to the Scanner (and for which categories), whether the Scanner flagged it
(and how the verifier treated that), and whether it reached the final report.
Runs on a cached analysis, so diagnosing costs no Gemini quota.
"""
from __future__ import annotations

from .chunking import section_at, section_index
from .taxonomy import BY_ID
from .verify import _normalise, _normalise_with_map


def _locate_all(doc, text: str, limit: int = 4) -> list[tuple[int, int]]:
    norm_doc, positions = _normalise_with_map(doc.text)
    needle = _normalise(text)
    spans, i = [], norm_doc.find(needle) if needle else -1
    while i >= 0 and len(spans) < limit:
        spans.append((positions[i], positions[i + len(needle) - 1] + 1))
        i = norm_doc.find(needle, i + 1)
    return spans


def _overlaps(a_start, a_end, b_start, b_end) -> bool:
    return a_start is not None and b_start is not None and a_start < b_end and b_start < a_end


def diagnose(trace: dict, text: str) -> list[str]:
    doc = trace["doc"]
    spans = _locate_all(doc, text)
    if not spans:
        return [f'"{text}": NOT in the cleaned document. Check the spelling, or run inspect_document.py to see the text.']
    lines = []
    for n, (start, end) in enumerate(spans, start=1):
        label = f" (occurrence {n} of {len(spans)}{'+' if len(spans) == 4 else ''})" if len(spans) > 1 else ""
        lines += _diagnose_span(trace, doc, text + label, start, end)
    return lines


def _diagnose_span(trace: dict, doc, text: str, start: int, end: int) -> list[str]:
    lines = [f'"{text}": page {doc.page_at(start)}, section "{section_at(section_index(doc), start) or "-"}".']

    sent = [p for p in trace["passages"] if p["start"] < end and start < p["end"]]
    if not sent:
        lines.append("  1. Retrieval: NOT sent to the Scanner. -> a retrieval miss: improve that category's queries in core/taxonomy.py, or raise top_k.")
        return lines
    for p in sent:
        cats = ", ".join(BY_ID[c].name for c in p["retrieved_for"]) or "-"
        lines.append(f"  1. Retrieval: sent as passage {p['label']} (Scanner call {p['call']}), retrieved for: {cats}.")

    flagged = [r for r in trace["raw"] if _overlaps(r["start"], r["end"], start, end)]
    rejected = [r for r in trace["raw"] if r["verified"] == "rejected" and r.get("passage") in {p["label"] for p in sent}]
    if flagged:
        for r in flagged:
            lines.append(f"  2. Scanner: flagged it as {BY_ID[r['category']].name}; verifier: {r['verified']}.")
    else:
        lines.append("  2. Scanner: did NOT flag it. -> a Scanner miss (the passage was there; the model skipped the sentence).")
        for r in rejected:
            lines.append(f"     (a quote from the same passage was rejected by the verifier: \"{r['quote'][:100]}\")")

    final = [f for f in trace["findings"] if _overlaps(f.start, f.end, start, end)]
    if final:
        lines += [f"  3. Report: {f.id} {f.category_name}, {f.risk_level or 'not assessed'}." for f in final]
    elif flagged:
        lines.append("  3. Report: missing although the Scanner flagged it (merged into another finding or rejected).")
    return lines


def summary(trace: dict) -> list[str]:
    """How many passages each category got, and how many raw Scanner answers per call."""
    per_call: dict[int, list] = {}
    for r in trace["raw"]:
        per_call.setdefault(r.get("call", 0), []).append(r)
    calls = sorted({p["call"] for p in trace["passages"]})
    lines = [f"Scanner calls: {len(calls)}"]
    for n in calls:
        labels = [p["label"] for p in trace["passages"] if p["call"] == n]
        answers = per_call.get(n, [])
        lines.append(f"  call {n}: passages {labels[0]}-{labels[-1]} -> {len(answers)} sentences flagged "
                     f"({sum(a['verified'] == 'rejected' for a in answers)} rejected)")
    return lines

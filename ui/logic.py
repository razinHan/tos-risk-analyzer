"""Everything the web app needs except Streamlit itself, so it can be tested with pytest
(and reused unchanged if the interface is ever rebuilt in HTML).
"""
from __future__ import annotations

import html
import json
import re
import tempfile
from pathlib import Path

from core.ingest import load_document, load_text, make_doc_id
from core.report import Report
from core.taxonomy import BY_ID, CATEGORIES

LEVEL_ORDER = {"High": 0, "Medium": 1, "Low": 2, "": 3}
# Colours are CSS variables set by theme_css(), so the same HTML works in the light and dark theme.
LEVEL_COLOUR = {"High": "var(--tos-high)", "Medium": "var(--tos-medium)", "Low": "var(--tos-low)", "": "var(--tos-muted)"}
LEVEL_TINT = {k: f"color-mix(in srgb, {v} 16%, transparent)" for k, v in LEVEL_COLOUR.items()}
GRADE_COLOUR = {"A": "var(--tos-low)", "B": "color-mix(in srgb, var(--tos-low) 55%, var(--tos-medium))",
                "C": "var(--tos-medium)", "D": "color-mix(in srgb, var(--tos-high) 70%, var(--tos-medium))",
                "E": "var(--tos-high)"}
GRADE_SCALE = [
    ("A", "No high-risk area, at most 1 medium-risk area", "The terms treat you fairly."),
    ("B", "No high-risk area, 2-3 medium-risk areas", "Fair, with a few points worth knowing."),
    ("C", "1 high-risk area, or 4 or more medium-risk areas", "Some issues need your attention."),
    ("D", "2-3 high-risk areas", "Uneven, with important issues."),
    ("E", "4 or more high-risk areas", "Very serious concerns."),
]
MODES = {3: "3 agents: Scanner, Auditor, Translator", 2: "2 agents: Auditor and Translator merged",
         1: "1 prompt: no retrieval, no rubric (baseline)"}

# what each step of the pipeline is called on screen, and how its log lines start
STAGES = [
    ("retrieval", "Retrieval", "finding the passages worth reading"),
    ("scanner", "Scanner", "flagging risky sentences"),
    ("verifier", "Verifier", "checking every quote exists in the document"),
    ("auditor", "Auditor", "rating each clause against the rubric and expert examples"),
    ("translator", "Translator", "writing plain-English explanations"),
    ("grade", "Grade", "summing up the document"),
]
_STAGE_PREFIX = [("Retrieval", "retrieval"), ("Scanner", "scanner"), ("Baseline", "scanner"), ("Verifier", "verifier"),
                 ("Auditor+Translator", "auditor"), ("Auditor", "auditor"), ("Translator", "translator"), ("Grade", "grade")]


def stage_of(message: str) -> str | None:
    text = message.strip()
    for prefix, stage in _STAGE_PREFIX:
        if text.startswith(prefix):
            return stage
    return None


def report_suffix(mode: int, full_scan: bool) -> str:
    """Same file names as scripts/analyze.py, so both tools share saved analyses."""
    return {1: "_baseline", 2: "_2agents", 3: ""}[mode] + ("_fullscan" if full_scan else "")


# ====================================================================== input
def load_input(kind: str, value, name: str = ""):
    """kind: 'upload' (value = bytes, name = file name), 'paste' (value = text, name = a title)
    or 'url' (value = address). Returns (Document, CleaningReport)."""
    if kind == "upload":
        suffix = Path(name).suffix.lower() or ".txt"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / f"{make_doc_id(Path(name).stem)}{suffix}"
            path.write_bytes(value)
            doc, cleaning = load_document(path)
        doc.source = name
        return doc, cleaning
    if kind == "paste":
        if not str(value).strip():
            raise ValueError("The text box is empty.")
        doc, cleaning = load_text(str(value), make_doc_id(name or "pasted text"))
        doc.title = name or "Pasted text"
        return doc, cleaning
    if kind == "url":
        address = str(value).strip()
        if not address.startswith(("http://", "https://")):
            address = "https://" + address
        return load_document(address)
    raise ValueError(f"Unknown input kind: {kind}")


def friendly_error(error: Exception) -> str:
    text = str(error)
    name = type(error).__name__
    if name == "QuotaExhausted":
        return f"The free daily Gemini quota is used up. {text}"
    if "503" in text or "busy" in text.lower() or "high demand" in text.lower():
        return ("Gemini is overloaded on Google's side right now. Your progress is saved: try again in "
                "30-60 minutes and it continues where it stopped.")
    if "API key" in text or "401" in text or "403" in text:
        return "Gemini refused the API key. Check GEMINI_API_KEY in your .env file."
    if "no text" in text.lower() or "image" in text.lower():
        return ("No text could be read from this file. It is probably a scanned or 'printed to PDF' image. "
                "Open the page in Chrome and use Print > Save as PDF, or paste the text instead.")
    if "Unsupported file type" in text or "Could not download" in text:
        return text
    return f"{name}: {text}"


# ====================================================================== saved analyses
def list_saved_reports(folder: Path) -> list[dict]:
    """Newest first: what the 'Saved analyses' box and the Compare page offer."""
    items = []
    for path in Path(folder).glob("*_report.json"):
        try:
            report = Report.load(path)
        except Exception:  # a half-written or older file: skip it
            continue
        items.append({"path": path, "title": report.title, "grade": report.grade, "analysed_at": report.analysed_at,
                      "agents": report.settings.get("agents"), "findings": len(report.findings), "doc_id": report.doc_id})
    return sorted(items, key=lambda i: i["analysed_at"], reverse=True)


def label(item: dict) -> str:
    variant = "" if item["agents"] in (3, "3") else f", {item['agents']} agents"
    return f"{pretty_title(item['title'], 60)} (grade {item['grade']}{variant}, {item['analysed_at']})"


# ====================================================================== results
def sorted_findings(findings, levels=None, categories=None):
    chosen = [f for f in findings if (not levels or (f.risk_level or "") in levels)
              and (not categories or f.category in categories)]
    return sorted(chosen, key=lambda f: (LEVEL_ORDER.get(f.risk_level, 3), f.start))


def level_counts(report) -> dict[str, int]:
    counts = {"High": 0, "Medium": 0, "Low": 0}
    for lvl in report.category_levels.values():
        counts[lvl] = counts.get(lvl, 0) + 1
    return counts


def category_rows(report) -> list[dict]:
    """One row per category the system checked, worst first (categories with no clause too)."""
    clauses: dict[str, int] = {}
    for f in report.findings:
        clauses[f.category] = clauses.get(f.category, 0) + 1
    rows = []
    for c in CATEGORIES:
        lvl = report.category_levels.get(c.id, "")
        rows.append({"Category": c.name, "Highest risk": lvl or ("not assessed" if c.id in clauses else "none found"),
                     "Clauses": clauses.get(c.id, 0), "What it means": c.definition, "_order": LEVEL_ORDER.get(lvl, 3)})
    rows.sort(key=lambda r: (r["_order"], -r["Clauses"], r["Category"]))
    for r in rows:
        r.pop("_order")
    return rows


def compare_rows(reports: list) -> list[dict]:
    rows = []
    for c in CATEGORIES:
        row = {"Category": c.name}
        for r in reports:
            n = sum(f.category == c.id for f in r.findings)
            lvl = r.category_levels.get(c.id, "")
            row[r.title] = f"{lvl} ({n})" if lvl else ("-" if not n else f"? ({n})")
        rows.append(row)
    worst = lambda row: min((LEVEL_ORDER.get(v.split(" ")[0], 3) for k, v in row.items() if k != "Category"), default=3)
    return sorted(rows, key=worst)


# ====================================================================== theme
# Two palettes of one design ("Redline"): neutral ink and paper, and colour only where it means risk.
PALETTES = {
    "dark": {"high": "#F0564A", "medium": "#E3A53A", "low": "#7CB892", "bg": "#111214"},
    "light": {"high": "#C8362B", "medium": "#A8670A", "low": "#2E7D52", "bg": "#FAF9F6"},
}
SERIF = "'Source Serif 4','Source Serif Pro','Source Serif',Georgia,serif"
MONO = "'Source Code Pro',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"


def theme_css(kind: str = "") -> str:
    """One <style> block: theme variables for the HTML pieces below, and the restyling of Streamlit itself.
    The page script (PAGE_SCRIPT) marks <html> with data-tos-theme="light" or "dark" from the page's real
    background, so the colours follow the theme the reader picks, even mid-session. Until then, mid-tones."""
    d, l = PALETTES["dark"], PALETTES["light"]
    return f"""<style>
:root {{ --tos-high:#E0483E; --tos-medium:#C98A1E; --tos-low:#3F9D6A;
  --tos-muted:color-mix(in srgb, currentColor 66%, transparent);
  --tos-line:color-mix(in srgb, currentColor 14%, transparent);
  --tos-fill:color-mix(in srgb, currentColor 5%, transparent);
  --tos-fill2:color-mix(in srgb, currentColor 9%, transparent); }}
html[data-tos-theme="dark"] {{ --tos-high:{d['high']}; --tos-medium:{d['medium']}; --tos-low:{d['low']}; }}
html[data-tos-theme="light"] {{ --tos-high:{l['high']}; --tos-medium:{l['medium']}; --tos-low:{l['low']}; }}
[data-testid="stDecoration"], .stDeployButton, [data-testid="stAppDeployButton"] {{ display:none !important; }}
[data-testid="stElementContainer"]:has(iframe[height="0"]), .element-container:has(iframe[height="0"]) {{ display:none; }}
[data-testid="stHeader"] {{ background:transparent; }}
[data-testid="stMainBlockContainer"] {{ max-width:1180px; padding-top:2.5rem; }}
h1 {{ letter-spacing:-0.01em; }}
.tos-muted {{ color:var(--tos-muted); }}
.tos-mono {{ font-family:{MONO}; font-size:0.82em; }}
.tos-card {{ border:1px solid var(--tos-line); border-radius:8px; padding:16px 18px; }}
.tos-kicker {{ font-family:{MONO}; font-size:0.72em; letter-spacing:0.14em; text-transform:uppercase;
  color:var(--tos-muted); }}
/* sidebar: brand, navigation as a menu, status */
[data-testid="stSidebar"] [role="radiogroup"] {{ gap:2px; width:100%; }}
[data-testid="stSidebar"] label[data-baseweb="radio"] {{ width:100%; margin:0; padding:9px 12px; border-radius:6px;
  cursor:pointer; transition:background .15s; }}
[data-testid="stSidebar"] label[data-baseweb="radio"] > div:first-child:not(:has([data-testid="stMarkdownContainer"])) {{
  display:none; }}
[data-testid="stSidebar"] label[data-baseweb="radio"]:hover {{ background:var(--tos-fill); }}
[data-testid="stSidebar"] label[data-baseweb="radio"]:has(input:checked) {{ background:var(--tos-fill2);
  box-shadow:inset 3px 0 0 currentColor; }}
[data-testid="stSidebar"] label[data-baseweb="radio"]:has(input:checked) p {{ font-weight:600; }}
[data-testid="stSidebar"] label[data-baseweb="radio"] p {{ font-size:0.98rem; }}
.tos-brand {{ display:flex; gap:12px; align-items:center; margin:4px 0 22px; }}
.tos-logo {{ width:40px; height:40px; flex:none; border-radius:8px; border:1.5px solid currentColor;
  display:flex; align-items:center; justify-content:center; font-family:{SERIF}; font-size:24px; font-weight:700; }}
.tos-status {{ border-top:1px solid var(--tos-line); padding-top:14px; margin-top:8px; font-size:0.85em; line-height:1.6; }}
/* front page */
.tos-steps {{ display:grid; grid-template-columns:repeat(4, minmax(0,1fr)); gap:18px; }}
.tos-steps > div {{ border-top:1px solid var(--tos-line); padding-top:10px; }}
.tos-steps b {{ display:block; margin:4px 0 2px; }}
/* evidence trail and processing steps: a line between numbered dots */
.tos-trail {{ margin-left:9px; padding-left:18px; }}
.tos-step {{ position:relative; padding-bottom:14px; }}
.tos-step::before {{ content:""; position:absolute; left:-19px; top:21px; bottom:-1px;
  border-left:1px solid var(--tos-line); }}
.tos-step:last-child::before {{ display:none; }}
.tos-step:last-child {{ padding-bottom:0; }}
.tos-dot {{ position:absolute; left:-28px; top:1px; width:19px; height:19px; border-radius:50%; box-sizing:border-box;
  border:1px solid var(--tos-line); font-size:11px; line-height:17px; text-align:center; font-family:{MONO}; }}
.tos-label {{ font-size:0.78em; letter-spacing:0.02em; color:var(--tos-muted); margin-bottom:4px; }}
.tos-head {{ font-size:0.74em; font-weight:700; letter-spacing:0.09em; text-transform:uppercase; margin-bottom:6px; }}
.tos-k {{ font-size:0.8em; font-weight:600; color:var(--tos-muted); margin:10px 0 1px; }}
.tos-v {{ line-height:1.6; }}
.tos-ev .tos-step {{ padding-bottom:22px; }}
.tos-ev .tos-step:last-child {{ padding-bottom:4px; }}
.tos-ev {{ margin-bottom:18px; }}
.tos-paper {{ margin-bottom:18px; }}
.tos-ev .tos-dot {{ top:-2px; }}
.tos-ev .tos-step::before {{ top:18px; }}
.tos-paper {{ background:var(--tos-fill); border-radius:6px; padding:12px 14px; }}
.tos-warn {{ font-weight:600; line-height:1.55; padding:8px 12px; border-left:3px solid var(--tos-accent, currentColor);
  background:var(--tos-fill); }}
.tos-ev details {{ margin-top:12px; border:1px solid var(--tos-line); border-radius:6px; padding:8px 12px; }}
.tos-ev summary {{ cursor:pointer; font-size:0.85em; font-weight:600; color:var(--tos-muted); }}
.tos-ev details[open] summary {{ margin-bottom:6px; }}
.tos-prec {{ margin-top:8px; line-height:1.55; font-size:0.93em; }}
.tos-jump {{ display:inline-block; user-select:none; -webkit-user-select:none; text-decoration:none !important;
  font-family:{MONO}; font-size:0.72em; line-height:1; padding:2px 5px; margin:0 3px; border-radius:4px; vertical-align:2px;
  border:1px solid var(--tos-line); color:var(--tos-muted) !important; background:var(--tos-fill); cursor:pointer; }}
.tos-jump:hover {{ color:inherit !important; border-color:currentColor; }}
.tos-flash {{ box-shadow:0 0 0 2px var(--tos-medium) !important; border-radius:8px; transition:box-shadow .4s; }}
.tos-tick {{ position:absolute; left:0; right:0; height:14px; padding:3px 2px; box-sizing:border-box; cursor:pointer;
  display:flex; gap:1px; }}
.tos-tick > span {{ flex:1; border-radius:2px; }}
.tos-tick:hover {{ background:var(--tos-fill2); }}
.tos-table {{ width:100%; border-collapse:collapse; font-size:0.9em; }}
.tos-table th {{ text-align:left; font-weight:500; color:var(--tos-muted); padding:6px 8px;
  border-bottom:1px solid var(--tos-line); }}
.tos-table td {{ padding:5px 8px; border-bottom:1px solid var(--tos-line); }}
.tos-cell {{ text-align:center; font-family:{MONO}; border-radius:4px; }}
.tos-lock {{ font-size:0.9em; margin:0 0 6px; }}
/* phones: tighter margins, smaller title, two-column steps, compact grade card and tables */
@media (max-width: 640px) {{
  [data-testid="stMainBlockContainer"] {{ padding:1.2rem 0.85rem 3rem; }}
  h1 {{ font-size:1.85rem !important; }}
  .tos-steps {{ grid-template-columns:repeat(2, minmax(0,1fr)); gap:14px; }}
  .tos-card {{ padding:12px 13px; }}
  .tos-gradecard {{ gap:14px !important; align-items:flex-start !important; }}
  .tos-gradecard > div:first-child {{ width:68px !important; height:68px !important; }}
  .tos-gradecard > div:first-child > div:first-child {{ font-size:38px !important; }}
  .tos-table {{ font-size:0.8em; }}
  .tos-table th, .tos-table td {{ padding:4px 5px; }}
  .tos-paper {{ padding:10px 11px; }}
  .tos-trail {{ padding-left:14px; }}
}}
</style>"""


# ====================================================================== HTML pieces
def _esc(text: str) -> str:
    return html.escape(text).replace("\f", "\n").replace("\n", "<br>")


def badge(level: str) -> str:
    colour = LEVEL_COLOUR.get(level, LEVEL_COLOUR[""])
    return (f'<span style="border:1px solid {colour};color:{colour};background:{LEVEL_TINT.get(level, LEVEL_TINT[""])};'
            f'padding:1px 8px;border-radius:4px;font-weight:600;font-size:0.78em;white-space:nowrap">'
            f'{html.escape(level or "Not assessed")}</span>')


def _dot(level: str, text: str) -> str:
    return (f'<span style="white-space:nowrap"><span style="color:{LEVEL_COLOUR[level]}">&#9679;</span> '
            f'{html.escape(text)}</span>')


def grade_card(report, compact: bool = False) -> str:
    """The document's grade, what it means and the evidence behind it, in one card."""
    colour = GRADE_COLOUR.get(report.grade, LEVEL_COLOUR[""])
    counts = level_counts(report)
    s = report.stats or {}
    verified = s.get("verified_exact", 0) + s.get("verified_fuzzy", 0)
    facts = [f"{len(report.findings)} risky clauses found"]
    if s.get("chunks"):
        facts.append(f"{s.get('passages_scanned', 0)} of {s['chunks']} passages read")
    facts.append(f"{verified} quotes verified" + (f", {s['rejected_quotes']} rejected" if s.get("rejected_quotes") else ""))
    areas = " &nbsp; ".join(_dot(lvl, f"{counts[lvl]} {lvl.lower()}-risk area{'s' if counts[lvl] != 1 else ''}")
                            for lvl in ("High", "Medium", "Low"))
    box = 72 if compact else 96
    tile = (f'<div style="flex:none;width:{box}px;height:{box}px;border-radius:10px;border:2px solid {colour};'
            f'background:color-mix(in srgb, {colour} 16%, transparent);display:flex;flex-direction:column;'
            f'align-items:center;justify-content:center">'
            f'<div style="font-family:{SERIF};font-weight:700;font-size:{box * 0.55:.0f}px;line-height:1;'
            f'color:{colour}">{html.escape(report.grade)}</div>'
            f'<div class="tos-mono" style="font-size:10px;letter-spacing:0.12em;color:{colour};margin-top:4px">'
            f'GRADE</div></div>')
    return (f'<div class="tos-card tos-gradecard" style="display:flex;gap:22px;align-items:center">{tile}'
            f'<div style="min-width:0"><div style="font-size:1.15em;font-weight:600">{html.escape(pretty_title(report.title, 70))}</div>'
            f'<div class="tos-muted" style="margin:2px 0 8px">{html.escape(report.grade_reason)}</div>'
            f'<div style="font-size:0.9em;margin-bottom:6px">{areas}</div>'
            f'<div class="tos-mono tos-muted">{" &middot; ".join(facts)}</div></div></div>')


def context_html(text: str, finding, width: int = 280) -> str:
    """The clause marked inside the text around it, like a redline on a contract."""
    colour = LEVEL_COLOUR.get(finding.risk_level, LEVEL_COLOUR[""])
    tint = LEVEL_TINT.get(finding.risk_level, LEVEL_TINT[""])
    mark = (f'<span style="border-bottom:2px solid {colour};background:{tint};padding:1px 2px;'
            f'color:inherit">')
    if not text or finding.end > len(text):
        return (f'<div style="border-left:2px solid {colour};background:{tint};padding:8px 12px;'
                f'font-family:{SERIF};line-height:1.6">{_esc(finding.quote)}</div>')
    start, end = max(0, finding.start - width), min(len(text), finding.end + width)
    before = ("..." if start else "") + text[start:finding.start]
    after = text[finding.end:end] + ("..." if end < len(text) else "")
    return (f'<div class="tos-paper" style="font-family:{SERIF};line-height:1.65;font-size:0.97em">'
            f'<span class="tos-muted">{_esc(before)}</span>{mark}{_esc(finding.quote)}</span>'
            f'<span class="tos-muted">{_esc(after)}</span></div>')


def evidence_html(finding) -> str:
    """'Why the AI thinks this' as a trail: what the Scanner found, how the Auditor rated it,
    what the Translator says. Each step has a heading, and each piece of evidence its own label."""
    f = finding

    def field(key: str, value: str) -> str:
        return f'<div class="tos-k">{key}</div><div class="tos-v">{value}</div>'

    check = (f"found word for word on page {f.page}" if f.verification == "exact"
             else f"matched the document at {f.similarity:.0%}; the document's own wording is shown")
    scanner = (f'<div class="tos-v">{html.escape(f.category_name)}. {html.escape(f.scanner_note or "")}</div>'
               f'<div class="tos-mono tos-muted" style="margin-top:4px">&#10003; Quote verified: {html.escape(check)}.</div>')
    if f.risk_level:
        chip = (f'<span class="tos-mono" style="border:1px solid var(--tos-line);background:var(--tos-fill);'
                f'border-radius:4px;padding:1px 6px">rule {html.escape(f.rule_id)}</span>') if f.rule_id else ""
        audit = (f'<div style="display:flex;gap:8px;align-items:center">{badge(f.risk_level)}{chip}</div>'
                 + field("Rubric rule", html.escape(f.rule_text)) + field("Why it applies", html.escape(f.reason)))
        if f.precedents:
            n = len(f.precedents)
            audit += (f'<details><summary>Compared with {n} clause{"s" if n != 1 else ""} graded by legal experts</summary>'
                      + "".join(f'<div class="tos-prec">{badge(p.expert_level)} <b>{html.escape(p.company)}</b>: '
                                f'&ldquo;{html.escape(p.text[:300])}{"&hellip;" if len(p.text) > 300 else ""}&rdquo;</div>'
                                for p in f.precedents) + '</details>')
    else:
        audit = '<div class="tos-v tos-muted">Not assessed: the Auditor did not return a rating for this clause.</div>'
    if f.plain_warning:
        colour = LEVEL_COLOUR.get(f.risk_level, LEVEL_COLOUR[""])
        plain = f'<div class="tos-warn" style="--tos-accent:{colour}">{html.escape(f.plain_warning)}</div>'
        if f.what_it_means:
            plain += field("What it means", html.escape(f.what_it_means))
        if f.what_you_can_do:
            plain += field("What you can do", html.escape(f.what_you_can_do))
    else:
        plain = '<div class="tos-v tos-muted">No plain-English explanation for this clause.</div>'
    steps = [("1", "Scanner found it", scanner), ("2", "Auditor rated it", audit), ("3", "Translator explains", plain)]
    body = "".join(f'<div class="tos-step"><span class="tos-dot">{n}</span><div class="tos-head">{t}</div>{c}</div>'
                   for n, t, c in steps)
    return f'<div class="tos-trail tos-ev">{body}</div>'


def merged_spans(spans) -> list[list[int]]:
    """Overlapping (start, end) passages merged, for the document map."""
    out: list[list[int]] = []
    for s, e in sorted((int(a), int(b)) for a, b in spans):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


def highlight_html(text: str, findings, height: int = 600, read_spans=None) -> str:
    """The whole document with every finding marked in its risk colour (overlaps take the worse level),
    beside a map of the document: one tick per clause (click to jump), and shading for the passages
    the Scanner read when the report recorded them."""
    cuts = {0, len(text)}
    for f in findings:
        if 0 <= f.start < f.end <= len(text):
            cuts.update((f.start, f.end))
    points = sorted(cuts)
    anchors = {}
    for i, f in enumerate(sorted(findings, key=lambda f: f.start)):
        anchors.setdefault(f.start, f"tos-m{i}")
    parts = []
    for a, b in zip(points, points[1:]):
        covering = [f for f in findings if f.start <= a and b <= f.end]
        piece = _esc(text[a:b])
        if covering:
            worst = min(covering, key=lambda f: LEVEL_ORDER.get(f.risk_level, 3))
            names = ", ".join(sorted({f"{f.category_name} ({f.risk_level or '?'})" for f in covering}))
            anchor = f' id="{anchors[a]}"' if a in anchors else ""
            piece = (f'<mark{anchor} title="{html.escape(names)}" style="background:{LEVEL_TINT.get(worst.risk_level)};'
                     f'color:inherit;border-bottom:2px solid {LEVEL_COLOUR.get(worst.risk_level)};padding:0;'
                     f'scroll-margin-top:40px">{piece}</mark>')
        for f in sorted((f for f in findings if f.end == b), key=lambda f: LEVEL_ORDER.get(f.risk_level, 3)):
            piece += (f'<a class="tos-jump" data-clause="{html.escape(f.id)}" role="button" '
                      f'title="Show the details of this clause ({html.escape(f.category_name)})">details &#8599;</a>')
        parts.append(piece)
    total = max(1, len(text))
    strip = []
    for s, e in merged_spans(read_spans or []):
        strip.append(f'<div style="position:absolute;left:0;right:0;top:{100 * s / total:.2f}%;'
                     f'height:{max(0.3, 100 * (e - s) / total):.2f}%;background:var(--tos-line)"></div>')
    for group in tick_groups(findings, total, height):
        first = group[0]
        names = "; ".join(f"{f.category_name} ({f.risk_level or '?'}), page {f.page}" for f in group)
        colours = "".join(f'<span style="background:{LEVEL_COLOUR.get(f.risk_level, LEVEL_COLOUR[""])}"></span>'
                          for f in sorted(group, key=lambda f: LEVEL_ORDER.get(f.risk_level, 3)))
        label = f"{len(group)} clauses here: " if len(group) > 1 else ""
        strip.append(f'<a class="tos-tick" href="#{anchors.get(first.start, "")}" title="{html.escape(label + names)}" '
                     f'style="top:calc({100 * first.start / total:.2f}% - 3px)">{colours}</a>')
    return (f'<div style="display:flex;gap:10px;height:{height}px">'
            f'<div title="Document map" style="position:relative;width:22px;flex:none;border:1px solid var(--tos-line);'
            f'border-radius:4px;background:var(--tos-fill)">{"".join(strip)}</div>'
            f'<div style="flex:1;overflow-y:auto;padding:12px 18px;border:1px solid var(--tos-line);border-radius:8px;'
            f'line-height:1.65;font-size:0.95em;font-family:{SERIF}">{"".join(parts)}</div></div>')


def tick_groups(findings, total: int, height: int, gap_px: float = 13) -> list[list]:
    """Clauses that would sit closer than one tick on the map share a tick (one colour segment each)."""
    groups: list[list] = []
    last_y = None
    for f in sorted(findings, key=lambda f: (f.start, LEVEL_ORDER.get(f.risk_level, 3))):
        y = f.start / max(1, total) * height
        if groups and last_y is not None and y - last_y < gap_px:
            groups[-1].append(f)
        else:
            groups.append([f])
            last_y = y
    return groups


def grade_tile(grade: str, size: int = 44) -> str:
    colour = GRADE_COLOUR.get(grade, LEVEL_COLOUR[""])
    return (f'<div style="flex:none;width:{size}px;height:{size}px;border-radius:{max(6, size // 9)}px;'
            f'border:1.5px solid {colour};background:color-mix(in srgb, {colour} 16%, transparent);display:flex;'
            f'align-items:center;justify-content:center;font-family:{SERIF};font-weight:700;font-size:{size * 0.55:.0f}px;'
            f'color:{colour}">{html.escape(grade)}</div>')


def preview_html(text: str, limit: int = 20000, height: int = 420) -> str:
    shown = text[:limit] + ("\n\n[... preview shortened ...]" if len(text) > limit else "")
    return (f'<div class="tos-muted" style="height:{height}px;overflow-y:auto;padding:12px 16px;'
            f'border:1px solid var(--tos-line);border-radius:8px;font-size:0.9em;line-height:1.55;'
            f'font-family:{SERIF}">{_esc(shown)}</div>')


def message_html(text: str) -> str:
    """A quiet note in place of Streamlit's coloured info boxes."""
    return f'<div class="tos-card tos-muted" style="background:var(--tos-fill)">{html.escape(text)}</div>'


# One small script installed in the page once (through an invisible component):
#  - marks <html data-tos-theme="light|dark"> from the page's real background, re-checked twice a second, so
#    the risk colours follow the theme the reader picks in Settings;
#  - makes the whole-document view's "details" buttons open the clause in the Risky clauses tab, showing it
#    even when the filters hide it.
_PAGE_JS = r"""
(() => {
  if (window.__tos) return;
  window.__tos = true;
  const doc = document;
  const theme = () => {
    const app = doc.querySelector('.stApp') || doc.body;
    const m = (getComputedStyle(app).backgroundColor || '').match(/\d+/g);
    if (!m) return;
    const dark = 0.299 * m[0] + 0.587 * m[1] + 0.114 * m[2] < 128;
    const want = dark ? 'dark' : 'light';
    if (doc.documentElement.getAttribute('data-tos-theme') !== want) doc.documentElement.setAttribute('data-tos-theme', want);
  };
  theme();
  setInterval(theme, 500);
  const press = (el) => ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click'].forEach(type =>
    el.dispatchEvent(new MouseEvent(type, {bubbles: true, cancelable: true, view: window})));
  doc.addEventListener('click', (event) => {
    const button = event.target.closest && event.target.closest('.tos-jump');
    if (!button) return;
    event.preventDefault();
    const id = button.getAttribute('data-clause');
    const tab = [...doc.querySelectorAll('[role="tab"]')].find(t => t.innerText.includes('Risky clauses'));
    if (tab) press(tab);
    let tries = 0;
    const go = () => {
      const keyed = doc.querySelector('.st-key-card_' + CSS.escape(id));
      if (keyed) keyed.classList.add('tos-show');
      const mark = doc.getElementById('tos-c-' + id);
      if (mark && mark.offsetParent !== null) {
        const card = mark.closest('[data-testid="stVerticalBlockBorderWrapper"]') || keyed || mark;
        card.scrollIntoView({behavior: 'smooth', block: 'start'});
        card.classList.add('tos-flash');
        setTimeout(() => card.classList.remove('tos-flash'), 1800);
      } else if (tries++ < 25) {
        setTimeout(go, 80);
      }
    };
    go();
  }, true);
})();
"""
PAGE_SCRIPT = ("<script>(() => { const d = window.parent.document; if (d.getElementById('tos-page-js')) return;"
               " const s = d.createElement('script'); s.id = 'tos-page-js'; s.textContent = "
               + json.dumps(_PAGE_JS) + "; d.head.appendChild(s); })();</script>")
JUMP_SCRIPT = PAGE_SCRIPT  # older name


def hidden_cards_css(ids) -> str:
    """Clause cards the filters leave out are still drawn but hidden, so a "details" button can reveal one."""
    rules = []
    for cid in ids:
        key = re.sub(r"[^A-Za-z0-9_-]", "", str(cid))
        rules.append(f".st-key-card_{key}:not(.tos-show), [data-testid=\"stVerticalBlockBorderWrapper\"]:has(> "
                     f".st-key-card_{key}:not(.tos-show)) {{ display:none !important; }}")
    return f"<style>{''.join(rules)}</style>" if rules else ""


# ====================================================================== processing screen
def pipeline_stages(mode: int) -> list[tuple[str, str, str]]:
    """(key, title, job) for each step the chosen set-up runs, in order."""
    jobs = {key: (title, job) for key, title, job in STAGES}
    if mode == 1:
        return [("scanner", "Single prompt", "reading the whole document in one call"), ("grade", *jobs["grade"])]
    keys = ["retrieval", "scanner", "verifier", "auditor", "translator", "grade"]
    out = []
    for key in keys:
        if mode == 2 and key == "translator":
            continue
        title, job = jobs[key]
        if mode == 2 and key == "auditor":
            title, job = "Auditor + Translator", "rating each clause and explaining it in one call"
        out.append((key, title, job))
    return out


_DETAILS = [
    (r"Retrieval: (\d+) of (\d+) passages \((\d+)% of the text\)", lambda m: f"{m[1]} of {m[2]} passages ({m[3]}% of the text)"),
    (r"\(call (\d+)/(\d+)", lambda m: f"call {m[1]} of {m[2]}"),
    (r"Verifier: (\d+) quotes verified \((\d+) fuzzy\), (\d+) rejected", lambda m: f"{m[1]} quotes verified, {m[3]} rejected"),
    (r"Baseline: (.*)", lambda m: m[1]),
    (r"Grade ([A-E]): .*\((\d+) Gemini calls, (\d+) from cache, ([\d.]+)s\)",
     lambda m: f"grade {m[1]} · {m[2]} Gemini calls ({m[3]} from cache) · {float(m[4]):.0f}s"),
]


def parse_progress(message: str) -> tuple[str, str] | None:
    """A pipeline log line as (stage, short detail for the screen), or None for other lines."""
    stage = stage_of(message)
    if not stage:
        return None
    for pattern, fmt in _DETAILS:
        m = re.search(pattern, message)
        if m:
            return stage, fmt(m)
    return stage, ""


def advance(states: dict, stages: list, stage: str, detail: str) -> dict:
    """New screen state after a log line: earlier steps done, this one running (all done after the grade)."""
    keys = [k for k, _, _ in stages]
    if stage not in keys:
        return states
    pos = keys.index(stage)
    new = dict(states)
    for k in keys[:pos]:
        new[k] = ("done", new.get(k, ("", ""))[1])
    new[stage] = ("done" if stage == "grade" else "running", detail or new.get(stage, ("", ""))[1])
    return new


def pipeline_html(stages: list, states: dict, stopped: bool = False) -> str:
    running = next((title for key, title, _ in stages if states.get(key, ("",))[0] == "running"), None)
    head = ""
    if stopped:
        head = f'<div style="color:var(--tos-high);margin-bottom:10px">Stopped{f" at {running}" if running else ""}</div>'
    elif running:
        head = f'<div class="tos-muted" style="margin-bottom:10px">Now running: {html.escape(running)}</div>'
    rows = []
    for n, (key, title, job) in enumerate(stages, start=1):
        state, detail = states.get(key, ("pending", ""))
        if state == "done":
            dot = '<span class="tos-dot" style="border:1.5px solid currentColor;font-weight:700">&#10003;</span>'
        elif state == "running":
            dot = f'<span class="tos-dot" style="border:2px solid currentColor;line-height:15px">{n}</span>'
        else:
            dot = f'<span class="tos-dot tos-muted">{n}</span>'
        style = "" if state in ("done", "running") else ' class="tos-muted"'
        note = f'<div class="tos-mono tos-muted">{html.escape(detail)}</div>' if detail else ""
        rows.append(f'<div class="tos-step">{dot}<div{style}><span style="font-weight:600">{html.escape(title)}</span>'
                    f' <span class="tos-muted">&middot; {html.escape(job)}</span></div>{note}</div>')
    return f'{head}<div class="tos-trail">{"".join(rows)}</div>'


# ====================================================================== overviews
def category_matrix(report) -> list[dict]:
    """Per category: clauses at each level, and the category's highest level; worst first."""
    rows = []
    for c in CATEGORIES:
        mine = [f for f in report.findings if f.category == c.id]
        row = {"id": c.id, "name": c.name, "definition": c.definition,
               "highest": report.category_levels.get(c.id, ""), "total": len(mine)}
        for lvl in ("High", "Medium", "Low"):
            row[lvl] = sum(f.risk_level == lvl for f in mine)
        rows.append(row)
    rows.sort(key=lambda r: (LEVEL_ORDER.get(r["highest"], 3) if r["total"] else 4, -r["total"], r["name"]))
    return rows


def _cell(level: str, n: int, text: str | None = None) -> str:
    if not n:
        return '<td class="tos-cell tos-muted">&middot;</td>'
    strength = min(55, 14 + 10 * n)
    return (f'<td class="tos-cell" style="background:color-mix(in srgb, {LEVEL_COLOUR[level]} {strength}%, transparent)">'
            f'{html.escape(text or str(n))}</td>')


def heatmap_html(report) -> str:
    """Categories down the side, risk levels across: how many clauses sit in each cell."""
    body = []
    for r in category_matrix(report):
        name = (f'<td title="{html.escape(r["definition"])}"' + ('' if r["total"] else ' class="tos-muted"') +
                f'>{html.escape(r["name"])}</td>')
        body.append(f'<tr>{name}{"".join(_cell(l, r[l]) for l in ("High", "Medium", "Low"))}</tr>')
    return ('<table class="tos-table"><tr><th>Category</th><th style="text-align:center;width:16%">High</th>'
            '<th style="text-align:center;width:16%">Medium</th><th style="text-align:center;width:16%">Low</th></tr>'
            f'{"".join(body)}</table>')


def compare_html(reports: list) -> str:
    """Categories down the side, services across: each service's highest level and number of clauses."""
    cols = [(r, {row["id"]: row for row in category_matrix(r)}) for r in reports]
    order = sorted(CATEGORIES, key=lambda c: min(
        (LEVEL_ORDER.get(m[c.id]["highest"], 3) if m[c.id]["total"] else 4) for _, m in cols))
    head = "".join(f'<th style="text-align:center">{html.escape(r.title)}</th>' for r, _ in cols)
    body = []
    for c in order:
        cells = []
        for _, m in cols:
            row = m[c.id]
            if not row["total"]:
                cells.append('<td class="tos-cell tos-muted">&middot;</td>')
            else:
                lvl = row["highest"]
                cells.append(_cell(lvl, row["total"], f'{lvl} ({row["total"]})') if lvl
                             else f'<td class="tos-cell">? ({row["total"]})</td>')
        body.append(f'<tr><td title="{html.escape(c.definition)}">{html.escape(c.name)}</td>{"".join(cells)}</tr>')
    return f'<table class="tos-table"><tr><th>Category</th>{head}</tr>{"".join(body)}</table>'


def example_reports(items: list[dict], limit: int = 3) -> list[dict]:
    """Saved 3-agent analyses to offer as one-click examples: newest first, one per title."""
    out, seen = [], set()
    for item in items:
        if str(item.get("agents")) != "3" or item["title"] in seen:
            continue
        seen.add(item["title"])
        out.append(item)
        if len(out) == limit:
            break
    return out


BRANDS = {"github": "GitHub", "openai": "OpenAI", "youtube": "YouTube", "tiktok": "TikTok", "linkedin": "LinkedIn",
          "whatsapp": "WhatsApp", "paypal": "PayPal", "researchgate": "ResearchGate", "chatgpt": "ChatGPT"}


def pretty_title(title: str, limit: int = 30) -> str:
    """'google_terms' -> 'Google terms'; a title made from a link -> 'GitHub (from a link)'."""
    if " " in title:
        text = title
    else:
        link = re.search(r"(?:^|_)([a-z0-9-]+)_(?:com|org|net|io|ai|co)(?:_|$)", title.lower())
        if link:
            text = f"{link.group(1).capitalize()} (from a link)"
        else:
            text = title.replace("_", " ").strip()
        words = text.split(" ")
        text = " ".join(BRANDS.get(w.lower(), w) for w in words)
        text = text[:1].upper() + text[1:]
        text = " ".join(BRANDS.get(w.lower(), w) for w in text.split(" "))
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def category_definitions() -> list[dict]:
    return [{"Category": c.name, "Measured against experts": "yes (CLAUDETTE)" if c.measured else "no (privacy extra)",
             "What it means": c.definition} for c in CATEGORIES]


def category_name(cid: str) -> str:
    return BY_ID[cid].name


def safe_filename(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9 ._-]+", "", text).strip() or "report"


def passcode_ok(entered: str, required: str | None) -> bool:
    """True when no passcode is set (normal local use) or the entered one matches.

    Used on a public deployment so visitors can open saved analyses freely while new
    analyses, which spend the owner's Gemini quota, need the passcode."""
    if not required:
        return True
    import hmac

    return hmac.compare_digest((entered or "").strip().encode(), required.strip().encode())

"""ToS Risk Analyzer: the web app (Objective 2 deliverable).

  streamlit run app.py

Three main screens:
  Screen 1  input: drag and drop a file (also: paste text, a link, or a saved analysis)
  Screen 2  processing: the document on the left, the agents working on the right
  Screen 3  results: each risky clause boxed on the left; on the right the "Why the AI thinks this"
            box in three blocks: what the Scanner found, how the Auditor scored it, what the
            Translator says
plus a document grade (A-E), a category overview, the whole document with clauses marked,
a Compare page and an About page.

All logic lives in core/ and ui/logic.py; this file only lays out the screen.
"""
from __future__ import annotations

import html
import json
import os
import sys
from dataclasses import replace
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import get_settings  # noqa: E402
from core.report import NOTICE, Report  # noqa: E402
from core.rubric import as_markdown_table  # noqa: E402
from core.taxonomy import CATEGORIES  # noqa: E402
from ui import logic as L  # noqa: E402

st.set_page_config(page_title="ToS Risk Analyzer", page_icon=":material/gavel:", layout="wide")
# On Streamlit Community Cloud the API key and passcode come from the app's Secrets, never from a .env file.
try:
    for _key, _value in st.secrets.items():
        if isinstance(_value, (str, int, float, bool)):  # settings such as TOS_TOP_K = 10 may be numbers
            os.environ.setdefault(_key, str(_value))
except Exception:  # no secrets file: normal local use with .env
    pass
SETTINGS = get_settings()


st.markdown(L.theme_css(), unsafe_allow_html=True)
try:  # installs the page script once: theme-aware colours and the "details" buttons (see ui/logic.py)
    import streamlit.components.v1 as components

    components.html(L.PAGE_SCRIPT, height=0)
except Exception:  # without it the app still works; colours use mid-tones
    pass
PAGES = {"Analyse": ":material/policy:", "Compare": ":material/compare_arrows:", "About": ":material/info:"}


# ====================================================================== sidebar
def sidebar() -> tuple[str, dict]:
    st.sidebar.markdown('<div class="tos-brand"><div class="tos-logo">&sect;</div><div>'
                        '<div style="font-weight:700;font-size:1.08rem;line-height:1.2">ToS Risk Analyzer</div>'
                        '<div class="tos-muted" style="font-size:0.82rem">Read the fine print before you agree</div>'
                        '</div></div><div class="tos-kicker" style="margin:0 0 6px 2px">Menu</div>',
                        unsafe_allow_html=True)
    page = st.sidebar.radio("Page", list(PAGES), label_visibility="collapsed",
                            format_func=lambda p: f"{PAGES[p]}&nbsp;&nbsp;{p}")
    st.sidebar.write("")
    with st.sidebar.expander("Advanced settings", icon=":material/tune:"):
        mode = st.selectbox("Agents", [3, 2, 1], format_func=lambda m: L.MODES[m])
        kinds = {"hybrid": "Hybrid: keyword + Gemini (final)", "lexical": "Keyword only",
                 "gemini": "Gemini embeddings only"}
        default = SETTINGS.embedder if SETTINGS.embedder in kinds else "hybrid"
        embedder = st.selectbox("Retrieval", list(kinds), index=list(kinds).index(default), format_func=kinds.get,
                                help="Hybrid found the most expert-flagged clauses in Objective 1", disabled=mode == 1)
        full_scan = st.checkbox("Scanner reads the whole document (no retrieval)", disabled=mode == 1)
    model = SETTINGS.llm_model  # fixed: the model the report evaluated
    setup = {3: "3 agents", 2: "2 agents", 1: "single prompt"}[mode]
    reading = "whole document" if (full_scan and mode != 1) else (embedder if mode != 1 else "whole document")
    saved = len(L.list_saved_reports(SETTINGS.reports_path))
    st.sidebar.markdown(
        f'<div class="tos-status"><div class="tos-kicker" style="margin-bottom:4px">Current set-up</div>'
        f'<div class="tos-mono">{html.escape(model)}</div>'
        f'<div class="tos-mono tos-muted">{setup} &middot; {html.escape(reading)} &middot; {saved} saved</div>'
        f'<div class="tos-muted" style="font-size:0.8rem;margin-top:12px">Not legal advice. Documents you analyse are '
        f"sent to Google's Gemini API.</div></div>", unsafe_allow_html=True)
    return page, {"mode": mode, "embedder": embedder, "full_scan": full_scan, "model": model}


# ====================================================================== Screen 1: input
STEPS = [("01", "Retrieve", "finds the passages worth reading in a long contract"),
         ("02", "Scan", "flags risky sentences; every quote is checked against the document"),
         ("03", "Audit", "rates each clause with a legal rubric and expert-graded examples"),
         ("04", "Explain", "says what it means for you, and what you can do, in plain English")]


def input_screen(options: dict) -> None:
    st.markdown('<div class="tos-kicker" style="margin-bottom:6px">Terms of Service risk analysis</div>',
                unsafe_allow_html=True)
    st.title("What are you agreeing to?")
    st.markdown('<div class="tos-muted" style="max-width:640px;font-size:1.05rem;margin-bottom:18px">Give the app a '
                "Terms of Service or privacy policy. It finds the risky clauses, explains each one in plain English "
                "and shows its evidence.</div>", unsafe_allow_html=True)
    items = L.list_saved_reports(SETTINGS.reports_path)
    required = os.getenv("TOS_APP_PASSCODE", "")  # set only on a public deployment (Streamlit secrets)

    def check_passcode() -> None:  # remembered for the visit, so the box can disappear once unlocked
        st.session_state.unlocked = L.passcode_ok(st.session_state.get("passcode_box", ""), required)

    locked = bool(required) and not st.session_state.get("unlocked", False)
    with st.container(border=True):
        if locked:
            st.caption(":material/lock: New analyses use the owner's Gemini quota, so they need a passcode on this "
                       "public copy. Saved analyses and examples open freely.")
            st.text_input("Passcode", type="password", key="passcode_box", on_change=check_passcode,
                          placeholder="Passcode for new analyses")
            if st.session_state.get("passcode_box"):
                st.caption(":material/error: That passcode is not right.")
        upload, paste, link, saved = st.tabs([":material/upload_file: Upload a file",
                                              ":material/content_paste: Paste text",
                                              ":material/link: From a link", ":material/history: Saved analyses"])
        with upload:
            file = st.file_uploader("Drag and drop a PDF, TXT, MD or HTML file", type=["pdf", "txt", "md", "html", "htm"])
            if st.button("Analyse this file", type="primary", disabled=locked or file is None, icon=":material/arrow_forward:"):
                start_analysis("upload", file.getvalue(), file.name, options)
        with paste:
            name = st.text_input("Name (for example: TikTok Terms)", "")
            text = st.text_area("Paste the full text", height=250)
            if st.button("Analyse this text", type="primary", disabled=locked or not text.strip(),
                         icon=":material/arrow_forward:"):
                start_analysis("paste", text, name, options)
        with link:
            url = st.text_input("Address of the terms page", placeholder="https://www.example.com/terms")
            st.caption("Some sites block automatic downloads, and pages that load their text with JavaScript may "
                       "come back short. If it fails, save the page as PDF in Chrome and upload it.")
            if st.button("Analyse this page", type="primary", disabled=locked or not url.strip(),
                         icon=":material/arrow_forward:"):
                start_analysis("url", url, "", options)
        with saved:
            if not items:
                st.markdown(L.message_html("No saved analyses yet. Every analysis you run is saved here and opens "
                                           "instantly."), unsafe_allow_html=True)
            else:
                choice = st.selectbox("Open a previous analysis (instant, no Gemini quota)", range(len(items)),
                                      format_func=lambda i: L.label(items[i]))
                if st.button("Open analysis", type="primary", icon=":material/folder_open:"):
                    st.session_state.report = Report.load(items[choice]["path"])
                    st.rerun()

    examples = L.example_reports(items)
    if examples:
        st.markdown('<div class="tos-kicker" style="margin:26px 0 10px">Or open an example &middot; no Gemini calls</div>',
                    unsafe_allow_html=True)
        for col, item in zip(st.columns(3), examples):
            with col, st.container(border=True):
                st.markdown(f'<div style="display:flex;gap:12px;align-items:center">{L.grade_tile(item["grade"], 44)}'
                            f'<div style="min-width:0"><div style="font-weight:600">'
                            f'{html.escape(L.pretty_title(item["title"], 28))}</div>'
                            f'<div class="tos-mono tos-muted">{item["findings"]} risky clauses</div></div></div>',
                            unsafe_allow_html=True)
                if st.button("Open example", key=f"ex_{item['doc_id']}", type="tertiary",
                             icon=":material/arrow_forward:"):
                    st.session_state.report = Report.load(item["path"])
                    st.rerun()

    st.markdown('<div class="tos-kicker" style="margin:30px 0 12px">How it works</div><div class="tos-steps">'
                + "".join(f'<div><span class="tos-mono tos-muted">{n}</span><b>{t}</b>'
                          f'<span class="tos-muted" style="font-size:0.92em">{d}</span></div>' for n, t, d in STEPS)
                + "</div>", unsafe_allow_html=True)


# ====================================================================== Screen 2: processing
def start_analysis(kind: str, value, name: str, options: dict) -> None:
    from core.pipeline import analyze

    try:
        doc, _ = L.load_input(kind, value, name)
    except Exception as error:  # unreadable file, bad link, empty text
        st.error(L.friendly_error(error))
        return

    st.divider()
    left, right = st.columns([1, 1], gap="large")
    with left:
        st.subheader("Your document")
        st.markdown(f'<div class="tos-mono tos-muted" style="margin-bottom:8px">{html.escape(doc.title)} &middot; '
                    f"{len(doc.text.split()):,} words &middot; {len(doc.pages)} page(s)</div>", unsafe_allow_html=True)
        st.markdown(L.preview_html(doc.text), unsafe_allow_html=True)
    with right:
        st.subheader("The agents at work")
        board = st.empty()
        log_box = st.expander("Full log", icon=":material/terminal:").empty()

    stages = L.pipeline_stages(options["mode"])
    progress: dict = {"states": L.advance({}, stages, stages[0][0], ""), "lines": []}
    board.markdown(L.pipeline_html(stages, progress["states"]), unsafe_allow_html=True)

    def log(message: str) -> None:
        progress["lines"].append(message.strip())
        log_box.code("\n".join(progress["lines"][-200:]), language=None)
        parsed = L.parse_progress(message)
        if parsed:
            progress["states"] = L.advance(progress["states"], stages, *parsed)
            board.markdown(L.pipeline_html(stages, progress["states"]), unsafe_allow_html=True)

    settings = replace(SETTINGS, llm_model=options["model"])
    try:
        report = analyze(doc, settings, mode=options["mode"], embedder=options["embedder"],
                         full_scan=options["full_scan"] and options["mode"] != 1, log=log)
    except Exception as error:  # quota, Gemini busy, bad key
        board.markdown(L.pipeline_html(stages, progress["states"], stopped=True), unsafe_allow_html=True)
        st.error(L.friendly_error(error), icon=":material/error:")
        return
    report.doc_id += L.report_suffix(options["mode"], options["full_scan"] and options["mode"] != 1)
    report.save(SETTINGS.reports_path)
    st.session_state.report = report
    st.rerun()


# ====================================================================== Screen 3: results
def results_screen(report: Report) -> None:
    if st.button("Analyse another", icon=":material/arrow_back:", type="tertiary"):
        del st.session_state.report
        st.rerun()
    st.markdown(L.grade_card(report), unsafe_allow_html=True)

    if not report.findings:
        st.markdown(L.message_html("No risky clauses were found in the categories this tool checks. That is good "
                                   "news, but read the terms yourself before relying on it."), unsafe_allow_html=True)
        _footer(report)
        return

    st.write("")
    clauses_tab, overview_tab, document_tab = st.tabs(
        [":material/flag: Risky clauses", ":material/grid_view: By category", ":material/description: Whole document"])
    with clauses_tab:
        f1, f2 = st.columns(2)
        levels = f1.multiselect("Show risk levels", ["High", "Medium", "Low"], default=["High", "Medium", "Low"])
        present = sorted({f.category for f in report.findings}, key=L.category_name)
        categories = f2.multiselect("Show categories", present, format_func=L.category_name)
        chosen = L.sorted_findings(report.findings, levels, categories)
        st.caption(f"Showing {len(chosen)} of {len(report.findings)} clauses, most serious first.")
        shown = {f.id for f in chosen}
        # Every card is drawn; the ones the filters leave out are hidden, so "details" in the document can show them.
        st.markdown(L.hidden_cards_css(f.id for f in report.findings if f.id not in shown), unsafe_allow_html=True)
        for f in chosen + [f for f in L.sorted_findings(report.findings) if f.id not in shown]:
            clause_card(report, f)
    with overview_tab:
        st.caption("Each cell counts the clauses of that category at that level. A category's highest level "
                   "decides the grade (see the About page). Hover over a category for its meaning.")
        st.markdown(L.heatmap_html(report), unsafe_allow_html=True)
    with document_tab:
        spans = report.stats.get("read_spans")
        st.caption("Every flagged clause is marked in its risk colour; hover over a mark to see why, or press "
                   "\"details\" after it to open its explanation. The strip on the left is a map of the document: "
                   "click a tick to jump to that clause."
                   + (" Shaded parts are the passages the Scanner read." if spans else ""))
        if report.document_text:
            st.markdown(L.highlight_html(report.document_text, report.findings, read_spans=spans),
                        unsafe_allow_html=True)
        else:
            st.markdown(L.message_html("This analysis was saved by an older version without the document text. "
                                       "Run it again to see this view."), unsafe_allow_html=True)
    _footer(report)


def clause_card(report: Report, f) -> None:
    with st.container(border=True, key=f"card_{L.re.sub(r'[^A-Za-z0-9_-]', '', f.id)}"):
        where = f"page {f.page}" + (f" · {f.section}" if f.section else "")
        st.markdown(f'<div id="tos-c-{html.escape(f.id)}"></div>{L.badge(f.risk_level)} &nbsp; '
                    f'<span style="font-weight:600">{html.escape(f.category_name)}</span>'
                    f' &nbsp; <span class="tos-mono tos-muted">{html.escape(where)}</span>', unsafe_allow_html=True)
        left, right = st.columns([1, 1], gap="large")
        with left:
            st.markdown('<div class="tos-label">The clause</div>', unsafe_allow_html=True)
            st.markdown(L.context_html(report.document_text, f), unsafe_allow_html=True)
        with right:
            st.markdown('<div class="tos-label">Why the AI thinks this</div>', unsafe_allow_html=True)
            st.markdown(L.evidence_html(f), unsafe_allow_html=True)


def _footer(report: Report) -> None:
    st.divider()
    d1, d2, _ = st.columns([1, 1, 2])
    name = L.safe_filename(report.title)
    d1.download_button("Download report (Markdown)", report.to_markdown(), f"{name} report.md", "text/markdown",
                       icon=":material/download:")
    d2.download_button("Download data (JSON)", json.dumps(report.to_dict(), ensure_ascii=False, indent=1),
                       f"{name} report.json", "application/json", icon=":material/data_object:")
    s = report.settings
    st.caption(f"Analysed {report.analysed_at} with {s.get('model')} ({s.get('agents')} agents; retrieval: "
               f"{s.get('retrieval')}). {report.stats.get('llm_calls', 0)} Gemini calls, "
               f"{report.stats.get('llm_cached', 0)} answered from the saved cache.")
    st.caption(NOTICE)


# ====================================================================== Compare
def compare_page() -> None:
    st.title("Compare services")
    items = L.list_saved_reports(SETTINGS.reports_path)
    if len(items) < 2:
        st.markdown(L.message_html("Analyse at least two documents first; they appear here automatically."),
                    unsafe_allow_html=True)
        return
    chosen = st.multiselect("Pick 2 or 3 saved analyses", range(len(items)), default=[0, 1],
                            format_func=lambda i: L.label(items[i]), max_selections=3)
    if len(chosen) < 2:
        return
    reports = [Report.load(items[i]["path"]) for i in chosen]
    for column, report in zip(st.columns(len(reports)), reports):
        with column:
            st.markdown(L.grade_card(report, compact=True), unsafe_allow_html=True)
            counts = L.level_counts(report)
            st.caption(f"{len(report.findings)} clauses · {counts['High']} high-risk and {counts['Medium']} medium-risk areas")
    st.subheader("Highest risk per category")
    st.caption("Each cell shows the service's highest level in that category and, in brackets, its number of clauses.")
    st.markdown(L.compare_html(reports), unsafe_allow_html=True)


# ====================================================================== About
def about_page() -> None:
    st.title("How it works")
    st.markdown(
        "1. **Retrieval (RAG).** The document is cleaned and cut into overlapping passages. For each risk "
        "category, the passages most likely to contain such a clause are found (keyword + meaning search).\n"
        "2. **Scanner (AI agent 1)** reads those passages and flags risky sentences with a category.\n"
        "3. **Verifier (plain code).** Every quote must exist in the document; invented quotes are thrown away.\n"
        "4. **Auditor (AI agent 2)** rates each clause High, Medium or Low with a fixed rubric based on the "
        "CLAUDETTE legal annotation guidelines, and compares it with similar clauses graded by legal experts.\n"
        "5. **Translator (AI agent 3)** explains each clause in plain English with practical advice.\n"
        "6. **Grade.** The document gets a grade from A to E from its worst categories.")
    st.subheader("The grade")
    st.dataframe([{"Grade": g, "Rule": rule, "Meaning": meaning} for g, rule, meaning in L.GRADE_SCALE],
                 hide_index=True)
    st.caption("Each category counts once, at its highest level, so long documents are not punished for being long. "
               "The thresholds were fixed in advance.")
    st.subheader(f"The {len(CATEGORIES)} risk categories")
    st.dataframe(L.category_definitions(), hide_index=True)
    with st.expander("The Auditor's rubric", icon=":material/rule:"):
        st.markdown(as_markdown_table())
    st.subheader("Limits")
    st.markdown("- " + NOTICE + "\n- Only the categories above are checked; other unfair terms can exist.\n"
                "- Documents are sent to Google's Gemini API for analysis.\n"
                "- Scanned (image-only) PDFs cannot be read, because there is no OCR; paste the text or use the link.")


# ====================================================================== main
page, options = sidebar()
if page == "Analyse":
    if "report" in st.session_state:
        results_screen(st.session_state.report)
    else:
        input_screen(options)
elif page == "Compare":
    compare_page()
else:
    about_page()

"""Web app logic (ui/logic.py), tested without Streamlit."""
import pytest

from config import Settings
from core.llm import FakeLLM
from core.pipeline import analyze
from core.report import Report
from tests.test_agents import REFS, _doc, responder
from ui import logic as L


def _report(tmp_path, mode=3):
    settings = Settings(embedder="lexical", top_k=3, chunk_max_tokens=60, chunk_min_tokens=5,
                        reference_path=tmp_path / "none.json", cache_path=tmp_path)
    return analyze(_doc(), settings, llm=FakeLLM(responder), refs=REFS, mode=mode, log=lambda m: None)


def test_log_lines_map_to_the_agents_on_screen():
    assert L.stage_of("  Retrieval: 4 of 9 passages") == "retrieval"
    assert L.stage_of("  Auditor+Translator: findings F1-F3 (call 1/1)") == "auditor"
    assert L.stage_of("  Translator: findings F1-F3") == "translator"
    assert L.stage_of("  Baseline: whole document in one call") == "scanner"
    assert L.stage_of("Analysing example (100 words)") is None
    assert L.report_suffix(2, False) == "_2agents" and L.report_suffix(3, True) == "_fullscan"


def test_report_keeps_the_document_text_and_round_trips(tmp_path):
    report = _report(tmp_path)
    assert report.document_text and all(report.document_text[f.start:f.end] == f.quote for f in report.findings)
    report.save(tmp_path)
    loaded = Report.load(tmp_path / f"{report.doc_id}_report.json")
    assert loaded.document_text == report.document_text
    items = L.list_saved_reports(tmp_path)
    assert len(items) == 1 and items[0]["grade"] == report.grade and "grade" in L.label(items[0])


def test_old_reports_without_document_text_still_open(tmp_path):
    import json

    report = _report(tmp_path)
    data = report.to_dict()
    data.pop("document_text")
    (tmp_path / "old_report.json").write_text(json.dumps(data), encoding="utf-8")
    assert Report.load(tmp_path / "old_report.json").document_text == ""
    html = L.context_html("", report.findings[0])
    assert "border" in html  # falls back to the quote alone


def test_clause_is_boxed_in_its_context_and_marked_in_the_document(tmp_path):
    report = _report(tmp_path)
    high = next(f for f in report.findings if f.risk_level == "High")
    box = L.context_html(report.document_text, high)
    assert L.LEVEL_COLOUR["High"] in box and "terminate your account" in box
    page = L.highlight_html(report.document_text, report.findings)
    assert page.count("<mark") >= len(report.findings) and "Unilateral termination (High)" in page
    assert "<script" not in L.highlight_html("<script>alert(1)</script>", [])  # text is escaped


def test_findings_are_filtered_and_sorted(tmp_path):
    report = _report(tmp_path)
    ordered = L.sorted_findings(report.findings)
    assert ordered[0].risk_level == "High"
    assert all(f.risk_level == "Medium" for f in L.sorted_findings(report.findings, levels=["Medium"]))
    assert [f.category for f in L.sorted_findings(report.findings, categories=["a"])] == ["a"]
    rows = L.category_rows(report)
    assert rows[0]["Highest risk"] == "High" and len(rows) == 12
    assert L.level_counts(report)["High"] == 1


def test_compare_lines_up_categories(tmp_path):
    one, two = _report(tmp_path), _report(tmp_path, mode=1)
    two.title = "Baseline"
    rows = L.compare_rows([one, two])
    ter = next(r for r in rows if r["Category"] == "Unilateral termination")
    assert ter[one.title].startswith("High") and ter["Baseline"].startswith("High")


def test_inputs_from_paste_and_upload(tmp_path):
    doc, _ = L.load_input("paste", "We may terminate your account at any time.", "My Terms")
    assert doc.title == "My Terms" and doc.doc_id == "my_terms"
    doc, _ = L.load_input("upload", b"Terms of Service\n\nWe may change these terms.", "Example Terms.txt")
    assert "change these terms" in doc.text and doc.source == "Example Terms.txt"
    with pytest.raises(ValueError):
        L.load_input("paste", "   ", "")


def test_errors_are_explained_in_plain_words():
    assert "30-60 minutes" in L.friendly_error(RuntimeError("Gemini kept failing (503) after 10 retries"))
    assert "Save as PDF" in L.friendly_error(ValueError("No text found in x.pdf. If it is a scanned/image PDF"))
    assert "Unsupported file type" in L.friendly_error(ValueError("Unsupported file type: .docx. Use PDF"))


def test_processing_screen_follows_the_log(tmp_path):
    stages = L.pipeline_stages(3)
    assert [k for k, _, _ in stages] == ["retrieval", "scanner", "verifier", "auditor", "translator", "grade"]
    assert [k for k, _, _ in L.pipeline_stages(2)] == ["retrieval", "scanner", "verifier", "auditor", "grade"]
    assert [k for k, _, _ in L.pipeline_stages(1)] == ["scanner", "grade"]
    assert L.parse_progress("  Retrieval: 56 of 95 passages (54% of the text) go to the Scanner") == (
        "retrieval", "56 of 95 passages (54% of the text)")
    assert L.parse_progress("  Verifier: 39 quotes verified (3 fuzzy), 2 rejected") == ("verifier", "39 quotes verified, 2 rejected")
    assert L.parse_progress("  Scanner: passages 1-12 (call 2/4)") == ("scanner", "call 2 of 4")
    assert L.parse_progress("Analysing x (10 words, 1 pages)") is None
    states = {}
    lines = []
    report = analyze(_doc(), Settings(embedder="lexical", top_k=3, chunk_max_tokens=60, chunk_min_tokens=5,
                                      reference_path=tmp_path / "none.json", cache_path=tmp_path),
                     llm=FakeLLM(responder), refs=REFS, mode=3, log=lines.append)
    for line in lines:
        parsed = L.parse_progress(line)
        if parsed:
            states = L.advance(states, stages, *parsed)
            if parsed[0] == "auditor":
                assert states["scanner"][0] == "done" and "Now running: Auditor" in L.pipeline_html(stages, states)
    assert all(states[k][0] == "done" for k, _, _ in stages) and states["grade"][1].startswith("grade ")
    assert "Stopped at Auditor" in L.pipeline_html(stages, {"auditor": ("running", "")}, stopped=True)
    assert report.stats["read_spans"] and all(a < b for a, b in report.stats["read_spans"])


def test_overviews_heatmap_compare_and_document_map(tmp_path):
    report = _report(tmp_path)
    rows = L.category_matrix(report)
    assert len(rows) == 12 and rows[0]["highest"] == "High" and rows[0]["High"] >= 1
    assert "Unilateral termination" in L.heatmap_html(report)
    other = _report(tmp_path, mode=1)
    other.title = "Baseline"
    table = L.compare_html([report, other])
    assert "Baseline" in table and "High (" in table
    page = L.highlight_html(report.document_text, report.findings, read_spans=report.stats["read_spans"])
    assert 'href="#tos-m0"' in page and 'id="tos-m0"' in page and "var(--tos-line)" in page
    assert L.merged_spans([(5, 9), (0, 6), (20, 30)]) == [[0, 9], [20, 30]]


def test_cards_examples_and_theme(tmp_path):
    report = _report(tmp_path)
    card = L.grade_card(report)
    assert "risky clauses found" in card and report.grade in card
    trail = L.evidence_html(next(f for f in report.findings if f.risk_level == "High"))
    assert "Scanner found it" in trail and "Auditor rated it" in trail and "Quote verified" in trail
    assert "<script" not in L.message_html("<script>x</script>")
    for kind in ("light", "dark", "unknown"):
        assert "--tos-high" in L.theme_css(kind)
    items = [{"title": "a", "agents": 3}, {"title": "a", "agents": 3}, {"title": "b", "agents": 2}, {"title": "c", "agents": "3"}]
    assert [i["title"] for i in L.example_reports(items)] == ["a", "c"]
    assert L.pretty_title("github_terms") == "GitHub terms"
    assert L.pretty_title("docs_github_com_en_site_policy_terms") == "GitHub (from a link)" and L.pretty_title("x" * 50, 10).endswith("…")


def test_whole_document_links_each_clause_to_its_details(tmp_path):
    report = _report(tmp_path)
    page = L.highlight_html(report.document_text, report.findings)
    assert page.count('class="tos-jump"') == len(report.findings)
    assert all(f'data-clause="{f.id}"' in page for f in report.findings)
    assert "tos-c-" in L.JUMP_SCRIPT and "Risky clauses" in L.JUMP_SCRIPT
    trail = L.evidence_html(next(f for f in report.findings if f.risk_level == "High"))
    assert "Rubric rule" in trail and "Why it applies" in trail


def test_close_clauses_share_a_tick_and_hidden_cards_can_be_shown(tmp_path):
    report = _report(tmp_path)
    groups = L.tick_groups(report.findings, len(report.document_text), 600)
    assert sum(len(g) for g in groups) == len(report.findings)
    one = L.tick_groups(report.findings, len(report.document_text), 1)  # a 1-pixel map: everything in one tick
    assert len(one) == 1
    css = L.hidden_cards_css(["F1", "F2"])
    assert ".st-key-card_F1:not(.tos-show)" in css and L.hidden_cards_css([]) == ""
    assert "data-tos-theme" in L.PAGE_SCRIPT and "tos-show" in L.PAGE_SCRIPT


def test_passcode_only_needed_when_set():
    assert L.passcode_ok("", None) and L.passcode_ok("anything", "")
    assert L.passcode_ok(" demo-pass ", "demo-pass")
    assert not L.passcode_ok("", "demo-pass") and not L.passcode_ok("wrong", "demo-pass")


def test_phone_layout_rules_present():
    css = L.theme_css()
    assert "@media (max-width: 640px)" in css and "tos-gradecard" in css

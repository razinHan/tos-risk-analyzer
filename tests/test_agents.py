"""Agents, verifier, grading and the Gemini wrapper, all offline (FakeLLM / fake client)."""
import re

import pytest

from config import Settings
from core.ingest import assemble
from core.llm import LLM, FakeLLM, inline_schema
from core.pipeline import analyze
from core.references import Example, ReferenceIndex
from core.schemas import ScanResult
from core.scoring import grade
from core.verify import verify_quote

TERMINATION = "We may suspend or terminate your account at any time, for any reason, without notice."
ARBITRATION = "Any dispute will be resolved by binding arbitration and you waive your right to a class action."
FABRICATED = "We may sell your private messages to advertisers in every country."

TOS = f"""1. Introduction
Welcome to Example. These terms explain how you can use our service and what we expect from you.

2. Accounts
You are responsible for keeping your password safe. {TERMINATION} You may close your account whenever you like.

3. Disputes
{ARBITRATION} These Terms are governed by the laws of the State of California."""


def _doc():
    return assemble("example", "test", [TOS])[0]


# ---------------------------------------------------------------- verifier
def test_exact_quote_with_curly_quotes_and_spacing_is_verified_and_snapped():
    doc = _doc()
    v = verify_quote(doc, None, "“we may suspend or   terminate your account at any time”")
    assert v and v.method == "exact"
    assert doc.text[v.start : v.end] == TERMINATION  # widened to the whole sentence


def test_fuzzy_quote_is_replaced_by_document_text():
    from core.chunking import chunk_document

    doc = _doc()
    chunk = next(c for c in chunk_document(doc, 300, 0.0, 5) if "arbitration" in c.text)
    v = verify_quote(doc, chunk, ARBITRATION.replace("binding ", ""))
    assert v and v.method == "fuzzy" and v.similarity >= 0.9
    assert doc.text[v.start : v.end] == ARBITRATION


def test_invented_quote_is_rejected():
    assert verify_quote(_doc(), None, FABRICATED) is None


# ---------------------------------------------------------------- grading
@pytest.mark.parametrize("levels, letter", [
    ({}, "A"),
    ({"ch": "Medium"}, "A"),
    ({"ch": "Medium", "cr": "Medium"}, "B"),
    ({"ter": "High"}, "C"),
    ({"ch": "Medium", "cr": "Medium", "j": "Medium", "law": "Medium"}, "C"),
    ({"ter": "High", "a": "High"}, "D"),
    ({"ter": "High", "a": "High", "ltd": "High", "cr": "High"}, "E"),
])
def test_grade_thresholds(levels, letter):
    assert grade(levels)[0] == letter


# ---------------------------------------------------------------- schema
def test_schema_sent_to_gemini_has_no_refs_and_lists_categories():
    schema = inline_schema(ScanResult)
    text = str(schema)
    assert "$ref" not in text and "$defs" not in text
    category = schema["properties"]["findings"]["items"]["properties"]["category"]
    assert "ter" in category["enum"] and "content_license" in category["enum"]


# ---------------------------------------------------------------- fake Gemini for the pipeline
def responder(label, system, prompt, schema):
    if label == "scanner":
        findings = []
        for pid, body in re.findall(r"\[(P\d+)\][^\n]*\n(.*?)(?=\n\n\[P\d+\]|\Z)", prompt, re.S):
            if "terminate" in body:
                findings.append({"chunk_id": pid, "category": "ter", "quote": TERMINATION, "why": "can close account"})
            if "arbitration" in body:
                findings.append({"chunk_id": pid, "category": "a", "quote": ARBITRATION.replace("binding ", ""), "why": "no court"})
                findings.append({"chunk_id": pid, "category": "law", "quote": "These Terms are governed by the laws of the State of California.", "why": "CA law"})
        findings.append({"chunk_id": "P1", "category": "data_sharing", "quote": FABRICATED, "why": "invented"})
        return {"findings": findings}
    ids = re.findall(r"### Finding (F\d+)", prompt)
    precedents = re.findall(r"\[(E\d+)\]", prompt)
    audit = lambda fid: {"finding_id": fid, "risk_level": "High" if fid == "F1" else "Medium",
                         "rule_id": "wrong.id", "reason": "Because the clause says so.", "precedent_ids": precedents[:1]}
    words = lambda fid: {"finding_id": fid, "plain_warning": f"Warning for {fid}.", "what_it_means": "It means this.",
                         "what_you_can_do": "Keep a copy."}
    if label == "auditor":
        return {"audits": [audit(i) for i in ids]}
    if label == "translator":
        return {"translations": [words(i) for i in ids]}
    if label == "auditor+translator":
        return {"items": [{**audit(i), **words(i)} for i in ids]}
    if label == "baseline":
        return {"findings": [
            {"category": "ter", "quote": TERMINATION, "risk_level": "High", "reason": "r", "plain_warning": "w"},
            {"category": "data_sharing", "quote": FABRICATED, "risk_level": "High", "reason": "r", "plain_warning": "w"},
        ]}
    raise AssertionError(label)


def _settings(tmp_path):
    return Settings(embedder="lexical", top_k=3, chunk_max_tokens=60, chunk_min_tokens=5,
                    reference_path=tmp_path / "none.json", cache_path=tmp_path)


REFS = ReferenceIndex([
    Example("E1", "Skype", ["ter"], "clearly_unfair", "We may terminate your account at any time for any reason."),
    Example("E2", "Mozilla", ["a"], "potentially_unfair", "Disputes will be resolved by arbitration."),
])


def test_three_agent_pipeline_end_to_end(tmp_path):
    llm = FakeLLM(responder)
    report = analyze(_doc(), _settings(tmp_path), llm=llm, refs=REFS, mode=3, log=lambda m: None)
    by_cat = {f.category: f for f in report.findings}
    assert set(by_cat) == {"ter", "a", "law"}  # the invented data_sharing quote was rejected
    assert report.stats["rejected_quotes"] == 1 and report.stats["verified_fuzzy"] == 1
    assert by_cat["a"].quote == ARBITRATION  # document wording, not the model's
    ter = by_cat["ter"]
    assert ter.risk_level == "High" and ter.rule_id == "ter.high" and "any or no reason" in ter.rule_text
    assert ter.plain_warning == f"Warning for {ter.id}." and ter.precedents[0].id == "E1"
    assert report.grade == "C" and report.stats["not_assessed"] == 0
    assert [label for label, _ in llm.prompts] == ["scanner", "auditor", "translator"]
    md = report.to_markdown()
    assert "## [High] Unilateral termination" in md and "Evidence check" in md and "not legal advice" in md


def test_two_agent_mode_uses_one_combined_call(tmp_path):
    llm = FakeLLM(responder)
    report = analyze(_doc(), _settings(tmp_path), llm=llm, refs=REFS, mode=2, log=lambda m: None)
    assert [label for label, _ in llm.prompts] == ["scanner", "auditor+translator"]
    assert all(f.risk_level and f.plain_warning for f in report.findings)


def test_single_prompt_baseline_is_verified_too(tmp_path):
    llm = FakeLLM(responder)
    report = analyze(_doc(), _settings(tmp_path), llm=llm, mode=1, log=lambda m: None)
    assert [f.category for f in report.findings] == ["ter"]
    assert report.stats["rejected_quotes"] == 1 and report.findings[0].rule_id == "ter.high"


def test_full_scan_sends_every_passage(tmp_path):
    llm = FakeLLM(responder)
    report = analyze(_doc(), _settings(tmp_path), llm=llm, refs=REFS, mode=3, full_scan=True, log=lambda m: None)
    assert report.stats["passages_scanned"] == report.stats["chunks"]  # headings between chunks are not counted
    assert report.settings["retrieval"] == "none (full scan)"


def test_report_round_trips_through_json(tmp_path):
    from core.report import Report

    report = analyze(_doc(), _settings(tmp_path), llm=FakeLLM(responder), refs=REFS, mode=3, log=lambda m: None)
    json_path, md_path = report.save(tmp_path)
    again = Report.load(json_path)
    assert again.grade == report.grade and again.findings[0].precedents == report.findings[0].precedents
    assert md_path.read_text().startswith("# Risk report")


# ---------------------------------------------------------------- Gemini wrapper with a fake client
class _Response:
    def __init__(self, text):
        self.text = text
        self.usage_metadata = type("U", (), {"prompt_token_count": 10, "candidates_token_count": 5})()


class _Error(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


class _Client:
    def __init__(self, outcomes):
        self.outcomes, self.configs = list(outcomes), []
        self.models = self

    def generate_content(self, model, contents, config):
        self.configs.append(config)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return _Response(outcome)


GOOD = '{"findings": []}'


def _llm(tmp_path, outcomes):
    return LLM("test-model", tmp_path, min_interval=0, client=_Client(outcomes))


def test_answers_are_cached(tmp_path):
    llm = _llm(tmp_path, [GOOD])
    llm.generate("sys", "prompt", ScanResult)
    llm.generate("sys", "prompt", ScanResult)
    assert llm.usage.calls == 1 and llm.usage.cached == 1


def test_falls_back_to_older_sdk_config_style(tmp_path):
    llm = _llm(tmp_path, [TypeError("unexpected keyword response_format"), GOOD])
    llm.generate("sys", "prompt", ScanResult)
    configs = llm.client.configs
    assert "response_format" in configs[0] and "response_json_schema" in configs[1]


def test_invalid_json_is_asked_again_once(tmp_path):
    llm = _llm(tmp_path, ['{"oops": 1}', "```json\n" + GOOD + "\n```"])
    assert llm.generate("sys", "prompt", ScanResult).findings == []
    assert llm.usage.calls == 2


def test_bad_key_and_daily_quota_give_clear_errors(tmp_path, monkeypatch):
    from core.embeddings import QuotaExhausted

    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        _llm(tmp_path, [_Error(401, "API key not valid")]).generate("s", "p1", ScanResult)
    with pytest.raises(QuotaExhausted, match="saved"):
        _llm(tmp_path, [_Error(429, "quota exceeded. Please retry in 50000s.")]).generate("s", "p2", ScanResult)


def test_thinking_level_is_only_sent_when_set(tmp_path):
    llm = LLM("m", tmp_path, thinking="low", min_interval=0, client=_Client([GOOD]))
    llm.generate("s", "p3", ScanResult)
    assert llm.client.configs[0]["thinking_config"] == {"thinking_level": "low"}
    plain = _llm(tmp_path, [GOOD])
    plain.generate("s", "p4", ScanResult)
    assert "thinking_config" not in plain.client.configs[0]


def test_batches_are_even():
    from core.agents.agents import _even

    assert [len(b) for b in _even(list(range(16)), 15)] == [8, 8]
    assert [len(b) for b in _even(list(range(15)), 15)] == [15]
    assert [len(b) for b in _even(list(range(31)), 15)] == [11, 11, 9]
    assert _even([], 15) == []


def test_busy_server_is_retried_and_format_fallback_is_not_counted(tmp_path, monkeypatch):
    import core.llm as module

    waits = []
    monkeypatch.setattr(module.time, "sleep", waits.append)
    llm = _llm(tmp_path, [TypeError("unknown response_format"), _Error(503, "high demand"), _Error(503, "high demand"), GOOD])
    llm.generate("s", "p5", ScanResult)
    assert waits == [15, 30]  # two real retries; the format fallback cost nothing


def test_gives_up_with_advice_after_max_retries(tmp_path, monkeypatch):
    import core.llm as module

    monkeypatch.setattr(module.time, "sleep", lambda s: None)
    llm = _llm(tmp_path, [_Error(503, "busy")] * 11)
    with pytest.raises(RuntimeError, match="--model"):
        llm.generate("s", "p6", ScanResult)


def test_finding_cites_the_heading_directly_above_it():
    from core.chunking import section_at, section_index

    doc = assemble("s", "t", ["N. Communications\n3. No Phone Support\nWe do not offer phone support.\n"
                              "O. Disclaimer of Warranties\nGitHub provides the Website as is, without warranty of any kind."])[0]
    index = section_index(doc)
    assert section_at(index, doc.text.index("phone support.")) == "N. Communications > 3. No Phone Support"
    assert section_at(index, doc.text.index("as is")) == "O. Disclaimer of Warranties"
    assert section_at(index, 0) == "" or section_at(index, 0) == "N. Communications"


def test_multi_line_quotes_stay_inside_the_quote_box(tmp_path):
    from core.report import Finding, Report

    f = Finding("F1", "ltd", "Limitation of liability", "line one;\n\nline two;", 0, 1, 1, "", "", "exact", 1.0, "")
    md = Report("d", "T", "s", "now", {}, "A", "r", 0, {}, [f], {}).to_markdown()
    assert "> line one;\n>\n> line two;" in md


def test_rubric_follows_claudette_criteria():
    from core.rubric import rule_text

    assert "physical injury" in rule_text("ltd.high") and "data loss" in rule_text("ltd.medium")
    assert rule_text("ch.high").startswith("Not used") and rule_text("use.high").startswith("Not used")
    assert "or without notice" in rule_text("ter.high")


def test_level_marked_not_used_is_corrected_to_medium():
    from core.agents.agents import _apply_audit
    from core.report import Finding
    from core.schemas import AuditItem

    f = Finding("F1", "ch", "Unilateral change", "We may change these terms.", 0, 1, 1, "", "", "exact", 1.0, "")
    _apply_audit(f, AuditItem(finding_id="F1", risk_level="High", rule_id="ch.high", reason="r", precedent_ids=[]), {})
    assert f.risk_level == "Medium" and f.rule_id == "ch.medium"


def test_scanner_batches_are_even_by_size():
    from core.agents.agents import _batches

    sizes = [len(b) for b in _batches([180] * 34, lambda x: x, 6000)]  # 6,120 tokens
    assert len(sizes) == 2 and abs(sizes[0] - sizes[1]) <= 1
    assert [len(b) for b in _batches([100] * 10, lambda x: x, 6000)] == [10]
    assert list(_batches([], lambda x: x, 6000)) == []


def test_diagnosis_tells_retrieval_miss_from_scanner_miss(tmp_path):
    from core.diagnose import diagnose

    def scanner_ignores_arbitration(label, system, prompt, schema):
        answer = responder(label, system, prompt, schema)
        if label == "scanner":
            answer["findings"] = [f for f in answer["findings"] if f["category"] != "a"]
        return answer

    trace = {}
    analyze(_doc(), _settings(tmp_path), llm=FakeLLM(scanner_ignores_arbitration), refs=REFS, mode=3,
            log=lambda m: None, trace=trace)
    text = "\n".join(diagnose(trace, "binding arbitration"))
    assert "sent as passage" in text and "did NOT flag" in text
    text = "\n".join(diagnose(trace, "terminate your account"))
    assert "flagged it as Unilateral termination" in text and "Report: F" in text
    assert "NOT in the cleaned document" in "\n".join(diagnose(trace, "no such words anywhere"))


def test_diagnosis_checks_every_occurrence(tmp_path):
    from core.diagnose import diagnose

    trace = {}
    analyze(_doc(), _settings(tmp_path), llm=FakeLLM(responder), refs=REFS, mode=3, log=lambda m: None, trace=trace)
    text = "\n".join(diagnose(trace, "your account"))
    assert "occurrence 1 of" in text and "occurrence 2 of" in text


def test_scanner_is_not_told_why_a_passage_was_retrieved(tmp_path):
    llm = FakeLLM(responder)
    analyze(_doc(), _settings(tmp_path), llm=llm, refs=REFS, mode=3, log=lambda m: None)
    scanner_prompt = next(p for label, p in llm.prompts if label == "scanner")
    assert "retrieved for" not in scanner_prompt

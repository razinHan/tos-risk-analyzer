"""Objective 2 evaluation harness, offline: hand-made reports and the FakeLLM."""
import re
from types import SimpleNamespace

from config import Settings
from core.llm import FakeLLM
from core.references import Example, ReferenceIndex
from eval.claudette import build_eval_docs
from eval.readability import grade_level, reading_ease, syllables
from eval.run_agents import kappa, miss_reasons, run_config, score_document, summarise, to_markdown
from eval.search_gold import search

FLAGS = ("a", "ch", "cr", "j", "law", "ltd", "ter", "use", "pinc")
TER = "We may terminate your account at any time for any reason."
ARB = "Any dispute will be resolved by binding arbitration."
LAW = "These Terms are governed by the laws of the country where you live."
CH = "We may change these terms at any time."


def _row(line, sentence, level="untagged", **flags):
    row = {"company": "Acme", "split": "validation", "line_number": line, "sentence": sentence, "unfairness_level": level}
    row.update({f: flags.get(f, False) for f in FLAGS})
    return row


def _doc():
    rows = [_row(i, f"Section {i} explains how Acme features work for every user of the service.") for i in range(20)]
    rows += [_row(30, TER, "potentially_unfair", ter=True), _row(31, ARB, "clearly_unfair", a=True),
             _row(32, LAW, "clearly_fair", law=True), _row(50, CH, "potentially_unfair", ch=True)]
    return build_eval_docs(rows)[0]


def _span(doc, sentence):
    start = doc.document.text.index(sentence)
    return start, start + len(sentence)


def _finding(doc, sentence, category, level):
    start, end = _span(doc, sentence)
    return SimpleNamespace(start=start, end=end, category=category, risk_level=level, quote=sentence,
                           plain_warning="They can close your account.", what_it_means="You lose access.")


def _report(doc):
    findings = [_finding(doc, TER, "ter", "High"), _finding(doc, ARB, "j", "Medium"), _finding(doc, LAW, "law", "Low")]
    return SimpleNamespace(findings=findings, category_levels={"ter": "High", "j": "Medium", "law": "Low"},
                           stats={"scanner_raw": 4, "rejected_quotes": 1, "llm_calls": 3, "llm_cached": 0, "coverage": 0.5})


def test_findings_are_matched_to_expert_sentences_per_category():
    doc = _doc()
    r = score_document(doc, _report(doc), passages=None)
    s = summarise([r])
    assert (s["scanner"]["tp"], s["scanner"]["fp"], s["scanner"]["fn"]) == (2, 1, 2)  # ter + law found; j wrong; a, ch missed
    assert (s["unfair"]["tp"], s["unfair"]["fp"], s["unfair"]["fn"]) == (1, 1, 2)
    assert s["levels"]["pairs"] == 2 and s["levels"]["accuracy"] == 0.5  # ter: experts Medium, system High; law: Low = Low
    assert s["grades"] == [("Acme", "C", "C")]  # experts: a is High; system: ter is High
    assert s["rejected_share"] == 0.25


def test_misses_are_explained():
    doc = _doc()
    sent = [_span(doc, TER), _span(doc, ARB), _span(doc, LAW)]  # the change clause was never retrieved
    assert miss_reasons(score_document(doc, _report(doc), sent)) == {"wrong category": 1, "retrieval miss": 1}
    assert miss_reasons(score_document(doc, _report(doc), None)) == {"wrong category": 1, "Scanner miss": 1}
    report = _report(doc)
    report.findings[0].risk_level = "Low"
    assert miss_reasons(score_document(doc, report, None))["rated Low"] == 1


def test_a_finding_must_cover_half_of_a_sentence():
    doc = _doc()
    report = _report(doc)
    start, end = _span(doc, TER)
    report.findings[0].start, report.findings[0].end = start, start + 10  # a fragment only
    r = score_document(doc, report, None)
    assert not any(c == "ter" for _, c in r.predicted)


def test_kappa():
    assert kappa([("High", "High"), ("Low", "Low"), ("Medium", "Medium")], ["Low", "Medium", "High"]) == 1.0
    pairs = [("Low", "Low")] * 20 + [("High", "High")] * 15 + [("Low", "High")] * 10 + [("High", "Low")] * 5
    assert kappa(pairs, ["Low", "High"]) == 0.4  # textbook example: po 0.7, pe 0.5
    near = [("Low", "Medium"), ("High", "High"), ("Medium", "Medium")]
    far = [("Low", "High"), ("High", "High"), ("Medium", "Medium")]
    assert kappa(near, ["Low", "Medium", "High"], weighted=True) > kappa(far, ["Low", "Medium", "High"], weighted=True)
    assert kappa([], ["Low"]) is None


def test_readability_prefers_plain_words():
    legal = ("IN NO EVENT SHALL THE COMPANY BE LIABLE FOR ANY INDIRECT, INCIDENTAL, CONSEQUENTIAL OR EXEMPLARY "
             "DAMAGES ARISING OUT OF OR IN CONNECTION WITH THE UTILIZATION OF THE SERVICE.")
    plain = "They will not pay you if the app breaks. You carry the loss."
    assert reading_ease(plain) > reading_ease(legal) and grade_level(plain) < grade_level(legal)
    assert (syllables("make"), syllables("liability"), syllables("table")) == (1, 5, 2)
    assert reading_ease("") is None


def _responder(label, system, prompt, schema):
    if label == "scanner":
        found = []
        for pid, body in re.findall(r"\[(P\d+)\][^\n]*\n(.*?)(?=\n\n\[P\d+\]|\Z)", prompt, re.S):
            if "terminate" in body:
                found.append({"chunk_id": pid, "category": "ter", "quote": TER, "why": "w"})
        return {"findings": found}
    ids = re.findall(r"### Finding (F\d+)", prompt)
    if label == "auditor":
        return {"audits": [{"finding_id": i, "risk_level": "High", "rule_id": "x", "reason": "r", "precedent_ids": []} for i in ids]}
    if label == "translator":
        return {"translations": [{"finding_id": i, "plain_warning": "They can close your account.",
                                  "what_it_means": "You lose access.", "what_you_can_do": "Back up."} for i in ids]}
    if label == "baseline":
        return {"findings": [{"category": "ter", "quote": TER, "risk_level": "High", "reason": "r", "plain_warning": "w"},
                             {"category": "ch", "quote": CH, "risk_level": "Medium", "reason": "r", "plain_warning": "w"}]}
    raise AssertionError(label)


def test_runs_the_real_pipeline_and_writes_tables(tmp_path):
    doc = _doc()
    settings = Settings(embedder="lexical", top_k=2, chunk_max_tokens=60, chunk_min_tokens=5,
                        reference_path=tmp_path / "none.json", cache_path=tmp_path)
    refs = ReferenceIndex([Example("E1", "Skype", ["ter"], "clearly_unfair", "We may terminate your account.")])
    summaries = {}
    for name in ("3-agent", "1-prompt"):
        results = run_config([doc], name, settings, FakeLLM(_responder), refs, "lexical", tmp_path / "out", log=lambda m: None)
        summaries[name] = summarise(results)
    assert summaries["3-agent"]["unfair"]["tp"] == 1 and summaries["1-prompt"]["unfair"]["tp"] == 2
    assert summaries["3-agent"]["coverage"] < 1.0 and summaries["1-prompt"]["coverage"] == 1.0
    assert (tmp_path / "out" / "3-agent" / f"{doc.document.doc_id}_report.md").exists()
    md = to_markdown(summaries, "validation", "note")
    assert "| 3-agent |" in md and "Why expert-flagged unfair clauses were missed" in md


def test_gold_search_finds_whole_words_only():
    hits = search([_doc()], "at any time")
    assert {h[3] for h in hits} == {TER, CH}
    assert search([_doc()], "terminat") == []


def test_error_list_names_each_missed_and_wrong_sentence():
    from eval.run_agents import error_list

    doc = _doc()
    sent = [_span(doc, TER), _span(doc, ARB), _span(doc, LAW)]
    text = error_list([score_document(doc, _report(doc), sent, "3-agent")], "3-agent")
    assert "**Arbitration**, experts High, wrong category; system put it under Jurisdiction: " + ARB in text
    assert "**Unilateral change**, experts Medium, retrieval miss: " + CH in text
    assert "**Jurisdiction**, system Medium, experts: not labelled in this category: " + ARB in text

from core.chunking import chunk_document, split_sentences
from core.ingest import assemble
from core.text_utils import estimate_tokens, is_heading


def _doc(raw: str):
    doc, _ = assemble("doc", "test", [raw])
    return doc


def test_sentence_splitter_respects_abbreviations():
    text = "We share data with partners (e.g. Google Inc. and Meta) in the U.S. as described. You agree."
    assert [text[s:e] for s, e in split_sentences(text)] == [
        "We share data with partners (e.g. Google Inc. and Meta) in the U.S. as described.",
        "You agree.",
    ]


def test_heading_detection():
    assert is_heading("1. Introduction")
    assert is_heading("LIMITATION OF LIABILITY")
    assert is_heading("Your Content and Rights")
    assert is_heading("Information we collect:")
    assert not is_heading("We may terminate your account at any time.")
    assert not is_heading("THE SERVICE IS PROVIDED AS IS AND WE SHALL NOT BE LIABLE FOR ANY INDIRECT DAMAGES ARISING FROM USE")


def test_chunks_are_exact_slices_and_respect_size():
    body = " ".join(f"Sentence {i} explains a rule about your account and how we use your data." for i in range(60))
    doc = _doc("1. Account\n" + body + "\n2. TERMINATION\nWe may terminate your account at any time. " + body)
    chunks = chunk_document(doc, max_tokens=120, overlap_ratio=0.15, min_tokens=40)
    assert len(chunks) > 4
    for c in chunks:
        assert doc.text[c.start : c.end] == c.text
        assert estimate_tokens(c.text) <= 120 + 25  # one heading line may ride along
    assert {c.section for c in chunks} == {"1. Account", "2. TERMINATION"}


def test_no_chunk_crosses_into_a_new_section():
    doc = _doc("1. Account\n" + "Rule about accounts here. " * 30 + "\n2. Termination\nWe may close your account at any time.")
    chunks = chunk_document(doc, max_tokens=500, overlap_ratio=0.15, min_tokens=10)
    termination = [c for c in chunks if "close your account" in c.text]
    assert len(termination) == 1 and "Rule about accounts" not in termination[0].text


def test_overlap_keeps_rule_and_exception_together():
    rule = "The app will track your location at all times."
    exception = "This does not apply if you turn off tracking in settings."
    filler = " ".join(f"Filler sentence number {i} about other matters." for i in range(12))
    doc = _doc(f"{filler} {rule} {exception} {filler}")
    chunks = chunk_document(doc, max_tokens=80, overlap_ratio=0.3, min_tokens=10)
    assert any(rule in c.text and exception in c.text for c in chunks)


def test_tiny_section_is_merged_forward():
    doc = _doc("1. Intro\nWelcome.\n2. Arbitration\n" + "All disputes go to binding arbitration. " * 20)
    chunks = chunk_document(doc, max_tokens=300, overlap_ratio=0.15, min_tokens=40)
    assert chunks[0].text.startswith("Welcome.")
    assert chunks[0].section == "1. Intro / 2. Arbitration"


def test_overlong_sentence_is_split():
    doc = _doc("We may " + "share your data and " * 200 + "more.")
    chunks = chunk_document(doc, max_tokens=100, overlap_ratio=0.0, min_tokens=10)
    assert len(chunks) > 3


def test_numbered_subsections_carry_their_lettered_parent():
    doc = _doc(
        "E. Private Repositories\n3. Access\n" + "We may access private content for security purposes. " * 8
        + "\nM. Cancellation and Termination\n3. GitHub May Terminate\n" + "GitHub may terminate your access at any time. " * 8
    )
    sections = {c.section for c in chunk_document(doc, max_tokens=300, overlap_ratio=0.15, min_tokens=10)}
    assert "E. Private Repositories > 3. Access" in sections
    assert "M. Cancellation and Termination > 3. GitHub May Terminate" in sections

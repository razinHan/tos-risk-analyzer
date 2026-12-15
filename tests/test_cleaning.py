from core.cleaning import clean_pages
from core.ingest import assemble

HEADER = "12/8/26, 10:15 PM Terms of Service | ExampleApp"


def _pages():
    return [
        f"{HEADER}\nSkip to main content\n1. Introduction\nBy using the Service you agree to these Terms. If you do not\nagree, do not use the Service and your con-\ntinued use means acceptance.\nhttps://example.com/terms 1/3",
        f"{HEADER}\n2. TERMINATION\nWe may terminate your account at any time, for any reason, without\nnotice to you.\n• You may delete your account;\n• We may keep some data.\nhttps://example.com/terms 2/3",
        f"{HEADER}\n3. Governing Law\nThese Terms are governed by the laws of California.\nPage 3",
    ]


def test_removes_page_furniture():
    pages, report = clean_pages(_pages())
    text = "\n".join(pages)
    assert HEADER not in text
    assert "Skip to main content" not in text
    assert "https://example.com" not in text
    assert "Page 3" not in text
    assert report.repeated_lines_removed == 3


def test_joins_wrapped_lines_and_hyphens():
    pages, _ = clean_pages(_pages())
    assert "If you do not agree, do not use the Service" in pages[0]
    assert "continued use" in pages[0]
    assert "without notice to you." in pages[1]


def test_keeps_headings_and_bullets_separate():
    pages, _ = clean_pages(_pages())
    assert "2. TERMINATION\n\nWe may terminate" in pages[1]
    assert "• You may delete your account;\n\n• We may keep some data." in pages[1]


def test_never_drops_legal_sentences():
    pages, _ = clean_pages(_pages())
    text = " ".join(pages)
    for phrase in ["agree to these Terms", "terminate your account", "governed by the laws of California"]:
        assert phrase in text


def test_removes_duplicate_paragraph_from_copy_paste():
    para = "We may share your personal information with advertising partners and affiliates for marketing purposes worldwide."
    pages, report = clean_pages([f"{para}\n\nOther text.", f"{para}"])
    assert report.duplicate_paragraphs_removed == 1
    assert sum(p.count(para) for p in pages) == 1


def test_page_spans_point_at_page_text():
    doc, _ = assemble("x", "test", _pages())
    assert [s.page for s in doc.pages] == [1, 2, 3]
    page2 = doc.text[doc.pages[1].start : doc.pages[1].end]
    assert page2.startswith("2. TERMINATION")
    assert doc.page_at(doc.text.index("governed by")) == 3


def test_url_that_ends_a_sentence_is_kept():
    pages = [
        "Intro line one.\nTo learn more, please visit\nhttps://www.dataprivacyframework.gov/.\nMore text here.\nhttps://example.com/terms 1/2",
        "https://www.dataprivacyframework.gov/annex.\nFollowing paragraph text.\nhttps://example.com/terms 2/2",
    ]
    cleaned, _ = clean_pages(pages)
    assert "please visit https://www.dataprivacyframework.gov/." in cleaned[0]
    assert "https://www.dataprivacyframework.gov/annex." in cleaned[1]
    assert "1/2" not in cleaned[0] and "2/2" not in cleaned[1]


def test_page_number_inside_text_is_kept():
    pages, _ = clean_pages(["First line.\nSecond line.\nThe fee is:\n30\ndays notice applies.\nLast line.\nAnother.\n4"])
    assert "30" in pages[0]
    assert not pages[0].rstrip().endswith("4")


def test_restores_missing_space_after_punctuation_but_not_in_links():
    pages, report = clean_pages([
        "We may end the service.We will tell you first. We collect data,including your email.\n"
        "Visit www.Example.com or https://site.com/a.Terms for details. The fee is 1,000 dollars."
    ])
    text = pages[0]
    assert "service. We will" in text and "data, including" in text
    assert "www.Example.com" in text and "https://site.com/a.Terms" in text and "1,000" in text
    assert report.glued_fixed == 2

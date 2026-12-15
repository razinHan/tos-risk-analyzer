from core.ingest import assemble
from scripts.split_document import find_line, slice_with_pages


def test_split_drops_preamble_and_keeps_page_breaks():
    doc, _ = assemble("site", "t", [
        "Marketing banner text here.\nBuy our product today.",
        "Example Terms of Service\nYou agree to these terms.",
        "More terms text.\nExample Privacy Statement\nWe collect data.",
    ])
    terms = find_line(doc, "example terms of service")
    privacy = find_line(doc, "Example Privacy Statement", after=terms + 1)
    assert terms is not None and privacy is not None and privacy > terms
    part = slice_with_pages(doc, terms, privacy)
    assert part.startswith("Example Terms of Service") and "Marketing" not in part
    assert "\f" in part and "We collect data" not in part


_COUNTER = iter(range(10**6))


def _paras(n):
    """Distinct paragraphs: identical ones would be removed by the duplicate-paragraph cleaner."""
    return [f"Paragraph {next(_COUNTER)}: we may use, share and keep your information as described here and you agree to these rules when you use the service." for _ in range(n)]


def _site(*blocks):
    doc, _ = assemble("site", "t", ["\n".join(blocks)])
    return doc


def test_auto_find_skips_navigation_menu():
    from scripts.split_document import auto_find

    doc = _site("Home", "Terms of Service", "Privacy Policy", "Cookies",
                "Example Privacy Policy", "Effective 1 May 2026", *_paras(20),
                "User Agreement", *_paras(20))
    found = auto_find(doc)
    assert found["privacy"].text == "Example Privacy Policy"
    assert found["terms"].text == "User Agreement"


def test_auto_find_starts_at_first_of_stacked_titles():
    from scripts.split_document import auto_find

    doc = _site("Intro text.", "Example Terms of Service", *_paras(20),
                "Example General Privacy Statement", "Example Privacy Statement", *_paras(20))
    assert auto_find(doc)["privacy"].text == "Example General Privacy Statement"


def test_numbered_heading_inside_terms_is_not_a_new_document():
    from scripts.split_document import auto_find

    doc = _site("Example Terms of Use", *_paras(10), "7. Privacy Policy", *_paras(20))
    found = auto_find(doc)
    assert found["terms"].text == "Example Terms of Use"
    assert "privacy" not in found


def test_split_all_writes_both_parts_in_document_order(tmp_path):
    from scripts.split_document import auto_find, write_parts

    doc = _site("Example Privacy Policy", *_paras(20), "Example Terms of Service", *_paras(20))
    written = write_parts(doc, "example", [(k, t.offset) for k, t in auto_find(doc).items()], tmp_path)
    texts = {w["part"]: w["path"].read_text() for w in written}
    assert texts["privacy"].startswith("Example Privacy Policy") and "Terms of Service" not in texts["privacy"]
    assert texts["terms"].startswith("Example Terms of Service")

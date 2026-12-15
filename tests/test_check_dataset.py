from scripts.check_dataset import check_file

ROW = {"file": "x_terms.txt", "site": "x", "doc_type": "terms", "source_url": "https://x.com/terms",
       "accessed_date": "2026-12-09", "capture_method": "copied_text"}
TERMS = "Example Terms of Service\n" + "You agree that we may terminate your account at any time for any reason. " * 120


def test_clean_document_is_ready(tmp_path):
    path = tmp_path / "x_terms.txt"
    path.write_text(TERMS)
    errors, warnings, stats = check_file(path, ROW)
    assert errors == [] and warnings == [] and stats["words"] > 800


def test_web_leftovers_and_missing_manifest_are_flagged(tmp_path):
    path = tmp_path / "x_terms.txt"
    path.write_text("Navigation Menu\nSign up\nSave your seat\nRead customer story\n" + TERMS)
    errors, warnings, _ = check_file(path, None)
    assert any("manifest" in e for e in errors)
    assert any("website lines" in w for w in warnings)


def test_bad_manifest_values_are_errors(tmp_path):
    path = tmp_path / "x_terms.txt"
    path.write_text(TERMS)
    errors, _, _ = check_file(path, {**ROW, "accessed_date": "9/12/2026", "capture_method": "ctrl p"})
    assert len(errors) == 2


def test_document_without_policy_words_at_start_is_flagged(tmp_path):
    path = tmp_path / "x_terms.txt"
    path.write_text("Welcome to our shop. " * 400 + TERMS)
    _, warnings, _ = check_file(path, ROW)
    assert any("first 300 words" in w for w in warnings)


def test_long_learn_more_sentences_are_policy_text_not_website_leftovers(tmp_path):
    path = tmp_path / "x_privacy.txt"
    sentence = "Learn more in Privacy Centre about managing your privacy settings and the choices you have."
    path.write_text(TERMS + "\n" + "\n".join([sentence] * 5))
    _, warnings, _ = check_file(path, ROW)
    assert not any("website lines" in w for w in warnings)

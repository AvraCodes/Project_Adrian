"""C13: the notice in an Indian language (checks/c13_indian_languages.py)."""

from adrian.checks.c13_indian_languages import IndianLanguages

from .evidence_builders import page, results, site

check = IndianLanguages()


def test_hindi_switcher_passes() -> None:
    text = "Read this notice in English or Hindi: हिन्दी"
    assert results(check.run(site(page("/privacy", text=text)))) == [("pass", "/privacy")]


def test_english_only_needs_review_at_low_severity() -> None:
    findings = check.run(site(page("/privacy", text="Privacy notice in English.")))
    assert results(findings) == [("needs_review", "/privacy")]
    assert findings[0].severity.value == "low"


def test_a_stray_arabic_comma_is_not_a_language() -> None:
    findings = check.run(site(page("/privacy", text="Privacy notice\u060c in English.")))
    assert results(findings) == [("needs_review", "/privacy")]


def test_indian_script_digits_alone_are_not_a_language() -> None:
    findings = check.run(site(page("/privacy", text="Updated on \u09e7\u09e8\u09e9.")))
    assert results(findings) == [("needs_review", "/privacy")]

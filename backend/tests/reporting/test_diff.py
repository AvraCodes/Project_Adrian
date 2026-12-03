"""What changed between two scans (reporting/diff.py)."""

from types import SimpleNamespace

from adrian.reporting.diff import diff_findings


def f(
    fingerprint: str, result: str = "fail", check_id: str = "C01", page_url: str | None = None
) -> SimpleNamespace:
    return SimpleNamespace(
        fingerprint=fingerprint, result=result, check_id=check_id, page_url=page_url
    )


def test_new_fixed_and_unchanged_by_fingerprint() -> None:
    older = [f("a"), f("b"), f("p", "pass")]
    newer = [f("b"), f("c", "needs_review"), f("a", "pass")]

    d = diff_findings(older, newer, "v1", "v1")

    assert [x.fingerprint for x in d.new] == ["c"]
    assert [x.fingerprint for x in d.fixed] == ["a"]  # now passing
    assert [x.fingerprint for x in d.unchanged] == ["b"]
    assert d.ruleset_changed is False


def test_a_different_ruleset_is_flagged() -> None:
    assert diff_findings([], [], "2026.12.6", "2026.12.7").ruleset_changed is True


def test_a_problem_the_newer_scan_could_not_recheck_is_not_called_fixed() -> None:
    # "a" sits on a page the newer scan couldn't read; "b" belongs to a check that didn't run;
    # "c" is on a page that was read again and is really gone.
    older = [
        f("a", page_url="https://x.in/contact"),
        f("b", check_id="C05"),
        f("c", page_url="https://x.in/"),
    ]

    d = diff_findings(
        older,
        [],
        "v1",
        "v1",
        newer_checks_not_run=["C05"],
        newer_pages_read=["https://x.in/"],
    )

    assert [x.fingerprint for x in d.fixed] == ["c"]
    assert [x.fingerprint for x in d.not_rechecked] == ["a", "b"]

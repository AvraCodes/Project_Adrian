"""What changed between two scans (reporting/diff.py)."""

from types import SimpleNamespace

from adrian.reporting.diff import diff_findings


def f(fingerprint: str, result: str = "fail") -> SimpleNamespace:
    return SimpleNamespace(fingerprint=fingerprint, result=result)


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

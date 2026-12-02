"""C01: every page links to a privacy notice that opens (checks/c01_notice_findable.py)."""

from adrian.checks.c01_notice_findable import NoticeFindable

from .evidence_builders import PRIVACY, form, page, results, site

check = NoticeFindable()


def test_pass_when_every_page_links_to_the_notice() -> None:
    assert results(check.run(site(page("/"), page("/privacy")))) == [("pass", None)]


def test_page_without_a_notice_link_fails() -> None:
    findings = check.run(site(page("/"), page("/kids", footer=[])))
    assert results(findings) == [("fail", "/kids")]


def test_a_notice_link_inside_a_form_counts() -> None:
    kids = page("/kids", footer=[], forms=[form(links=[PRIVACY])])
    assert results(check.run(site(page("/"), kids))) == [("pass", None)]


def test_no_notice_anywhere_is_one_site_wide_failure() -> None:
    findings = check.run(site(page("/", footer=[]), page("/about", footer=[])))
    assert results(findings) == [("fail", None)]


def test_broken_notice_link_fails() -> None:
    findings = check.run(site(page("/"), page("/privacy", http_status=404)))
    assert ("fail", "/privacy") in results(findings)


def test_pages_that_failed_to_capture_are_skipped() -> None:
    frozen = page("/frozen", footer=[], capture_error="page froze")
    assert results(check.run(site(page("/"), frozen))) == [("pass", None)]

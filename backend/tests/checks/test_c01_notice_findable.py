"""C01: a privacy notice is published (checks/c01_notice_findable.py, ADR-0020 L2)."""

from adrian.checks.c01_notice_findable import NoticeFindable

from .evidence_builders import PRIVACY, form, page, results, site

check = NoticeFindable()


def test_pass_when_every_page_links_to_the_notice() -> None:
    assert results(check.run(site(page("/"), page("/privacy")))) == [("pass", None)]


def test_page_without_a_notice_link_is_only_a_low_tip() -> None:
    findings = check.run(site(page("/"), page("/kids", footer=[])))

    assert results(findings) == [("tip", "/kids")]
    assert findings[0].severity.value == "low"


def test_a_notice_link_inside_a_form_counts() -> None:
    kids = page("/kids", footer=[], forms=[form(links=[PRIVACY])])
    assert results(check.run(site(page("/"), kids))) == [("pass", None)]


def test_no_notice_anywhere_is_one_site_wide_failure() -> None:
    findings = check.run(site(page("/", footer=[]), page("/about", footer=[])))
    assert results(findings) == [("fail", None)]


def test_broken_notice_link_fails() -> None:
    findings = check.run(site(page("/"), page("/privacy", http_status=404)))
    assert ("fail", "/privacy") in results(findings)


def test_notice_link_the_crawler_saw_fail_is_broken() -> None:
    # The crawler never captures error pages; it records their status instead.
    broken = site(page("/"))
    broken.evidence.error_pages[PRIVACY] = 404
    assert ("fail", "/privacy") in results(check.run(broken))


def test_a_bot_wall_on_the_notice_page_is_not_a_broken_link() -> None:
    # 403 and 429 are how bot shields and rate limits answer us; people may see the page
    # fine, so calling the link broken would be a false finding (M9 plan, A1).
    for status in (403, 429, 503):
        walled = site(page("/"))
        walled.evidence.error_pages[PRIVACY] = status
        found = results(check.run(walled))
        assert ("fail", "/privacy") not in found, status
        # ...but we couldn't open it, so the check must not pass either: a tip says so.
        assert ("tip", "/privacy") in found, status
        assert not any(result == "pass" for result, _ in found), status


def test_a_gone_notice_page_is_broken() -> None:
    gone = site(page("/"))
    gone.evidence.error_pages[PRIVACY] = 410
    assert ("fail", "/privacy") in results(check.run(gone))


def test_privacy_contact_without_a_notice_page_is_only_a_low_tip() -> None:
    contact = page("/contact", footer=[], text="Privacy questions: privacy@shop.example.in")
    findings = check.run(site(page("/", footer=[]), contact))

    assert results(findings) == [("tip", None)]
    assert findings[0].severity.value == "low"


def test_pages_that_failed_to_capture_are_skipped() -> None:
    frozen = page("/frozen", footer=[], capture_error="page froze")
    assert results(check.run(site(page("/"), frozen))) == [("pass", None)]


def test_privacy_link_only_in_the_header_counts() -> None:
    home = page("/", footer=[]).model_copy(update={"header_links": [PRIVACY]})
    assert results(check.run(site(home, page("/privacy", footer=[])))) == [("pass", None)]


def test_captured_privacy_page_counts_even_without_a_recorded_link() -> None:
    findings = check.run(site(page("/", footer=[]), page("/privacy", footer=[])))
    assert ("fail", None) not in results(findings)


def test_a_notice_behind_a_bot_check_is_a_tip_not_a_pass() -> None:
    # A bot check often answers 200; the page was captured but couldn't be read.
    challenged = page("/privacy", capture_error="bot check", block_reason="challenge")
    found = results(check.run(site(page("/"), challenged)))
    assert ("tip", "/privacy") in found
    assert not any(result == "pass" for result, _ in found)

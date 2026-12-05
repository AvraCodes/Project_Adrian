"""
Acceptance test for M3: the real scanner plus every check, run on the two fixture sites.

Big picture: we serve fixtures/sites/bad-shop and good-shop locally, crawl and capture them
with Chromium exactly as a scan would (trackers' DNS is stubbed so nothing leaves this
machine), run all checks, and compare. bad-shop must produce exactly the findings planted
in fixtures/sites/README.md, none missing and none extra; good-shop must produce no
problems at all. Needs Chromium (skipped locally without it, a failure in CI).
"""

import ipaddress
from collections import Counter
from pathlib import Path

import pytest

from adrian.checks import run_all
from adrian.scanner import egress_proxy, net_guard
from adrian.scanner.crawler import CaptureQueue, LinkChecker, crawl_site
from adrian.scanner.evidence import EnrichedSiteEvidence
from adrian.scanner.page_capture import capture_pages

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures" / "sites"
TRACKER_HOSTS = {"connect.facebook.net"}

# (check, page, result) for every problem planted in bad-shop. None = about the whole site.
# Keep in step with the table in fixtures/sites/README.md.
BAD_SHOP_EXPECTED = {
    ("C01", "/kids-club.html", "tip"),
    ("C02", "/privacy.html", "needs_review"),
    ("C03", "/", "fail"),
    ("C03", "/kids-club.html", "needs_review"),
    ("C04", "/signup.html", "fail"),
    ("C05", "/", "needs_review"),
    ("C06", None, "needs_review"),
    ("C07", "/privacy.html", "needs_review"),
    ("C08", None, "fail"),
    ("C09", "/kids-club.html", "needs_review"),
    ("C10", "/contact.html", "needs_review"),
    ("C11", "/signup.html", "fail"),
    ("C12", "/privacy.html", "needs_review"),
    ("C13", "/privacy.html", "needs_review"),
}


def scan_fixture(name: str, serve_fixture_site, monkeypatch: pytest.MonkeyPatch) -> set:
    """Crawl, capture and check one fixture site; return its problems as (check, page, result)."""
    problems, _captured = scan_fixture_pages(name, serve_fixture_site, monkeypatch)
    return problems


def scan_fixture_pages(
    name: str, serve_fixture_site, monkeypatch: pytest.MonkeyPatch
) -> tuple[set, list[str]]:
    """As `scan_fixture`, plus the paths of the pages captured, in order.

    Capture runs through a CaptureQueue with rendered-link harvesting, as the worker does
    (M9 B1)."""
    real_resolve = net_guard.resolve_host
    real_connect = egress_proxy.socket.create_connection

    def offline_dns(host: str) -> list[net_guard.IPAddress]:
        if host in TRACKER_HOSTS:
            return [ipaddress.ip_address("8.8.8.8")]
        return real_resolve(host)

    def refuse_public(address, *args, **kwargs):
        if str(address[0]) in {"8.8.8.8", "10.0.0.1"}:
            raise OSError("offline fixture run")
        return real_connect(address, *args, **kwargs)

    monkeypatch.setattr(net_guard, "resolve_host", offline_dns)
    monkeypatch.setattr(egress_proxy.socket, "create_connection", refuse_public)
    with (
        serve_fixture_site(FIXTURES / name) as origin,
        egress_proxy.EgressProxy(allow_private=True) as proxy,
    ):
        settings = {
            "proxy_url": proxy.url,
            "user_agent": "AdrianBot-Test/1.0",
            "page_timeout_s": 10,
        }
        plan = crawl_site(origin, max_pages=30, polite_delay_s=0, **settings)
        checker = LinkChecker(
            origin,
            plan.robots,
            proxy_url=proxy.url,
            user_agent="AdrianBot-Test/1.0",
            page_timeout_s=10,
        )
        queue = CaptureQueue(plan, origin, max_pages=30, check_link=checker)
        with checker:
            captured = capture_pages(
                origin,
                queue,
                on_links=queue.add_links,
                is_important=queue.is_important,
                pages_found=plan.pages_found,
                allow_private=True,
                polite_delay_s=0,
                **settings,
            )
    run = run_all(EnrichedSiteEvidence(evidence=captured.evidence))
    assert run.crashed_checks == []
    problems = Counter(
        (f.check_id, f.page_url.removeprefix(origin) if f.page_url else None, f.result.value)
        for f in run.findings
        if f.result.value != "pass"
    )
    # A check reporting the same problem twice would count it twice in the score.
    assert [key for key, count in problems.items() if count > 1] == [], "duplicate findings"
    captured_paths = [page.url.removeprefix(origin) for page in captured.evidence.pages]
    return set(problems), captured_paths


def test_bad_shop_produces_exactly_the_planted_findings(
    chromium_available, serve_fixture_site, monkeypatch: pytest.MonkeyPatch
) -> None:
    found = scan_fixture("bad-shop", serve_fixture_site, monkeypatch)

    assert found - BAD_SHOP_EXPECTED == set(), "extra findings"
    assert BAD_SHOP_EXPECTED - found == set(), "missing findings"


def test_good_shop_has_no_problems(
    chromium_available, serve_fixture_site, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert scan_fixture("good-shop", serve_fixture_site, monkeypatch) == set()


def test_links_built_by_javascript_are_followed(
    chromium_available, serve_fixture_site, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M9 B1: spa-shop's HTML has no links; its footer is built by a script. The legal pages
    in that footer are captured, robots.txt still applies, and files are not visited."""
    problems, captured = scan_fixture_pages("spa-shop", serve_fixture_site, monkeypatch)

    assert captured[0] == "/"
    assert {"/privacy-policy.html", "/contact.html", "/grievance.html"} <= set(captured)
    assert "/blocked.html" not in captured and "/catalogue.pdf" not in captured
    assert not {problem for problem in problems if problem[0] in {"C01", "C08"}}

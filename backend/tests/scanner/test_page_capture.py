"""
Chromium page-capture tests.

Big picture: a fresh browser context captures form defaults, cookie metadata, tracker
requests, banner buttons and screenshots without typing, clicking, or sending traffic to the
public internet. CI skips these tests when its runner has no Chromium binary installed.
"""

import ipaddress
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from adrian.scanner import egress_proxy, net_guard
from adrian.scanner.crawler import crawl_site
from adrian.scanner.page_capture import capture_pages

REPO_ROOT = Path(__file__).resolve().parents[3]
USER_AGENT = "AdrianBot-Test/1.0"


@pytest.fixture(scope="module")
def chromium_available() -> None:
    """Run browser integration tests only when Chromium was explicitly installed."""
    with sync_playwright() as playwright:
        executable = Path(playwright.chromium.executable_path)
    if not executable.is_file():
        pytest.skip("Chromium is not installed in this environment")


def test_page_capture_records_forms_trackers_and_banner_without_values(
    chromium_available, monkeypatch: pytest.MonkeyPatch, serve_fixture_site
) -> None:
    """The bad-shop home page records its tracker request and form defaults without interaction."""
    fixture_folder = REPO_ROOT / "fixtures" / "sites" / "bad-shop"
    real_resolve_host = net_guard.resolve_host
    real_create_connection = egress_proxy.socket.create_connection
    attempts: list[tuple[str, int]] = []

    def offline_tracker_dns(host: str) -> list[net_guard.IPAddress]:
        if host == "connect.facebook.net":
            return [ipaddress.ip_address("8.8.8.8")]
        return real_resolve_host(host)

    def refuse_public_connections(address, *args, **kwargs):
        host, port = str(address[0]), int(address[1])
        if host in {"8.8.8.8", "10.0.0.1"}:
            attempts.append((host, port))
            raise OSError("offline tracker stub")
        return real_create_connection(address, *args, **kwargs)

    monkeypatch.setattr(net_guard, "resolve_host", offline_tracker_dns)
    monkeypatch.setattr(egress_proxy.socket, "create_connection", refuse_public_connections)
    screenshots: list[bytes] = []
    with (
        serve_fixture_site(fixture_folder) as origin,
        egress_proxy.EgressProxy(allow_private=True) as proxy,
    ):
        plan = crawl_site(
            origin,
            proxy_url=proxy.url,
            user_agent=USER_AGENT,
            max_pages=6,
            page_timeout_s=5,
            polite_delay_s=0,
        )
        result = capture_pages(
            origin,
            plan.urls,
            pages_found=plan.pages_found,
            proxy_url=proxy.url,
            user_agent=USER_AGENT,
            allow_private=True,
            page_timeout_s=8,
            on_page=lambda _page, screenshot: screenshots.append(screenshot),
        )

    page = result.evidence.pages[0]
    tracker_requests = [
        request for request in page.requests if "connect.facebook.net" in request.url
    ]
    private_image_requests = [
        request for request in page.requests if "10.0.0.1/x.png" in request.url
    ]
    assert result.partial is False
    assert len(result.evidence.pages) == 6
    assert plan.pages_found == 6
    assert not any(url.endswith("/blocked.html") for url in plan.urls)
    assert all(url.startswith(origin) for url in plan.urls)
    assert page.consent_state == "none"
    assert page.http_status == 200
    assert page.banner.detected is True
    assert page.banner.accept_buttons == ["Accept all"]
    assert page.banner.reject_buttons == []
    assert len(page.forms) == 1
    assert page.forms[0].fields[0].input_type == "email"
    assert page.forms[0].fields[0].label == "Email"
    assert tracker_requests
    assert private_image_requests and private_image_requests[0].status_code == 502
    assert ("8.8.8.8", 443) in attempts
    assert ("10.0.0.1", 80) in attempts
    assert page.footer_links
    assert "value" not in str(page.model_dump())
    signup = next(page for page in result.evidence.pages if page.url.endswith("/signup.html"))
    assert signup.forms[0].action.startswith("http://")
    assert any(field.default_checked for field in signup.forms[0].fields)
    assert len(screenshots) == 6 and all(
        screenshot.startswith(b"\x89PNG") for screenshot in screenshots
    )


def test_page_context_is_fresh_for_each_url(chromium_available, serve_fixture_site) -> None:
    """A cookie set on one page is not visible to the next page's clean context."""
    fixture_folder = REPO_ROOT / "fixtures" / "sites" / "good-shop"
    with (
        serve_fixture_site(fixture_folder) as origin,
        egress_proxy.EgressProxy(allow_private=True) as proxy,
    ):
        result = capture_pages(
            origin,
            (f"{origin}/index.html", f"{origin}/product.html"),
            pages_found=2,
            proxy_url=proxy.url,
            user_agent=USER_AGENT,
            allow_private=True,
            page_timeout_s=5,
        )

    marker_names = [{cookie.name for cookie in page.cookies} for page in result.evidence.pages]
    assert "m2-context-marker" in marker_names[0]
    assert "m2-context-marker" not in marker_names[1]


def test_service_worker_cannot_fetch_a_private_ip(
    chromium_available, tmp_path: Path, serve_fixture_site
) -> None:
    """The browser context blocks service-worker registration before its private fetch runs."""
    (tmp_path / "index.html").write_text(
        "<!doctype html><script>navigator.serviceWorker.register('/sw.js')"
        ".catch(() => {});</script>"
    )
    (tmp_path / "sw.js").write_text(
        "self.addEventListener('install', event => "
        "event.waitUntil(fetch('http://10.0.0.1/from-service-worker')));"
    )
    with (
        serve_fixture_site(tmp_path) as origin,
        egress_proxy.EgressProxy(allow_private=True) as proxy,
    ):
        result = capture_pages(
            origin,
            (f"{origin}/index.html",),
            pages_found=1,
            proxy_url=proxy.url,
            user_agent=USER_AGENT,
            allow_private=True,
            page_timeout_s=5,
        )

    assert not any("10.0.0.1" in request.url for request in result.evidence.pages[0].requests)

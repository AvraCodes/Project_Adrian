"""
Chromium page-capture tests.

Big picture: a fresh browser context captures form defaults, cookie metadata, tracker
requests, banner buttons and screenshots without typing, clicking, or sending traffic to the
public internet. Without Chromium these tests are skipped, except when ADRIAN_REQUIRE_BROWSER
is "1" (as in CI): then a missing browser fails them (see `chromium_available` in conftest).
"""

import ipaddress
from pathlib import Path

import pytest

from adrian.scanner import egress_proxy, net_guard
from adrian.scanner.crawler import crawl_site
from adrian.scanner.page_capture import capture_pages
from adrian.scanner.trackers import match_tracker

REPO_ROOT = Path(__file__).resolve().parents[3]
USER_AGENT = "AdrianBot-Test/1.0"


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
            polite_delay_s=0,
            on_page=lambda _page, screenshot: screenshots.append(screenshot),
        )

    page = result.evidence.pages[0]
    tracker_requests = [
        request
        for request in page.requests
        if (tracker := match_tracker(request.url)) is not None and tracker.company == "Meta"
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
    # Screenshots are JPEGs (M9 D1).
    assert len(screenshots) == 6 and all(
        screenshot.startswith(b"\xff\xd8\xff") for screenshot in screenshots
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
            polite_delay_s=0,
        )

    marker_names = [{cookie.name for cookie in page.cookies} for page in result.evidence.pages]
    assert "m2-context-marker" in marker_names[0]
    assert "m2-context-marker" not in marker_names[1]


def test_service_worker_cannot_fetch_a_private_ip(
    chromium_available,
    serve_routes,
    pinned_public_host,
) -> None:
    """With the safety flag off, no service worker registers and nothing reaches 10.x.

    The page looks public but is served locally. It is called `shop.localhost` because
    Chromium treats that name as a secure context, and service workers only register on
    secure contexts; on plain http the test would pass even if service workers were allowed.
    The page calls `register` through the prototype (Playwright's "block" also swaps the
    instance method for a no-op that resolves), and the title reports whether a real
    registration exists. If service workers are allowed, this test fails.
    """
    pinned_public_host.host = "shop.localhost"
    page_markup = (
        "<!doctype html><title>waiting</title><script>"
        "ServiceWorkerContainer.prototype.register.call(navigator.serviceWorker, '/sw.js')"
        ".catch(() => null)"
        ".then(() => navigator.serviceWorker.getRegistration())"
        ".then((registration) => {"
        " document.title = registration ? 'sw-registered' : 'sw-refused'; });"
        "</script>"
    )
    worker_requests: list[str] = []

    def worker_script(handler) -> None:
        # Chromium fetches the worker's script only if registration is really happening.
        worker_requests.append(handler.path)
        body = (
            b"self.addEventListener('install', event => "
            b"event.waitUntil(fetch('http://10.0.0.1/from-service-worker').catch(() => {})));"
        )
        handler.send_response(200)
        handler.send_header("Content-Type", "text/javascript")
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)

    with serve_routes({"/": page_markup, "/sw.js": worker_script}) as local_origin:
        pinned_public_host.local_port = int(local_origin.rsplit(":", 1)[1])
        with egress_proxy.EgressProxy(allow_private=False) as proxy:
            result = capture_pages(
                pinned_public_host.origin,
                (f"{pinned_public_host.origin}/",),
                pages_found=1,
                proxy_url=proxy.url,
                user_agent=USER_AGENT,
                allow_private=False,
                page_timeout_s=8,
                polite_delay_s=0,
            )

    page = result.evidence.pages[0]
    assert page.title == "sw-refused"
    assert worker_requests == []
    assert not pinned_public_host.attempted("10.0.0.1")
    assert not any("10.0.0.1" in request.url for request in page.requests)


def test_private_image_is_blocked_with_the_safety_flag_off(
    chromium_available, serve_routes, pinned_public_host
) -> None:
    """A "public" page embedding private-IP images: the proxy never even tries to connect."""
    page_markup = (
        "<!doctype html><title>Shop</title><h1>Shop</h1>"
        '<img src="http://10.0.0.1/x.png">'
        '<img src="http://169.254.169.254/latest/meta-data/">'
    )
    with serve_routes({"/": page_markup}) as local_origin:
        pinned_public_host.local_port = int(local_origin.rsplit(":", 1)[1])
        with egress_proxy.EgressProxy(allow_private=False) as proxy:
            result = capture_pages(
                pinned_public_host.origin,
                (f"{pinned_public_host.origin}/",),
                pages_found=1,
                proxy_url=proxy.url,
                user_agent=USER_AGENT,
                allow_private=False,
                page_timeout_s=8,
                polite_delay_s=0,
            )

    page = result.evidence.pages[0]
    private_requests = [request for request in page.requests if "10.0.0.1" in request.url]
    assert page.title == "Shop" and page.http_status == 200
    assert pinned_public_host.attempted(pinned_public_host.public_address)
    assert not pinned_public_host.attempted("10.0.0.1")
    assert not pinned_public_host.attempted("169.254.169.254")
    assert private_requests and private_requests[0].status_code is None

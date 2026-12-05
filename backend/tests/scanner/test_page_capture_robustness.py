"""
Page-capture robustness tests.

Big picture: scanned sites are run by strangers. A page may freeze the browser with an
endless script, break our parsing, redirect to another site, or name its form inputs so they
hide the form's real action. None of that may hang the worker, end the scan early, or put
another site's content into this site's report. These tests use real Chromium; they are
skipped without it, or fail when ADRIAN_REQUIRE_BROWSER is "1" (see conftest).

Tests that could hang if the protection broke arm `faulthandler` so the run is killed (and
the test fails) instead of waiting forever.
"""

import faulthandler
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from adrian.scanner import page_capture
from adrian.scanner.egress_proxy import EgressProxy
from adrian.scanner.evidence import FieldEvidence, PageEvidence
from adrian.scanner.page_capture import capture_pages

REPO_ROOT = Path(__file__).resolve().parents[3]
HOSTILE_SITE = REPO_ROOT / "fixtures" / "sites" / "hostile"
USER_AGENT = "AdrianBot-Test/1.0"


@pytest.fixture
def hang_guard() -> Iterator[None]:
    """Kill the whole test run after 90 s, so a regression shows up as a failure, not a hang."""
    # Write to the real stderr: pytest's captured output is lost when the process exits.
    faulthandler.dump_traceback_later(90, exit=True, file=sys.__stderr__)
    yield
    faulthandler.cancel_dump_traceback_later()


def _capture(origin: str, urls: tuple[str, ...], **overrides) -> page_capture.CaptureResult:
    """Capture through a real checking proxy with test-friendly defaults."""
    options = {"page_timeout_s": 8, "polite_delay_s": 0} | overrides
    with EgressProxy(allow_private=True) as proxy:
        return capture_pages(
            origin,
            urls,
            pages_found=len(urls),
            proxy_url=proxy.url,
            user_agent=USER_AGENT,
            allow_private=True,
            **options,
        )


def test_frozen_page_cannot_outlive_the_scan_deadline(
    chromium_available, hang_guard, serve_fixture_site
) -> None:
    """A page stuck in `while (true) {}` ends the capture at the deadline, keeping earlier pages."""
    saved: list[PageEvidence] = []
    with serve_fixture_site(HOSTILE_SITE) as origin:
        started = time.monotonic()
        result = _capture(
            origin,
            (f"{origin}/calm.html", f"{origin}/index.html", f"{origin}/calm.html?again"),
            page_timeout_s=60,
            deadline=started + 6,
            on_page=lambda page, _screenshot: saved.append(page),
        )
        elapsed = time.monotonic() - started

    assert elapsed < 15
    assert result.partial is True
    assert saved[0].url.endswith("/calm.html") and saved[0].title == "Calm page"
    assert not any(page.url.endswith("?again") for page in saved)


def test_watchdog_kills_the_browser_when_a_page_call_has_no_time_limit(
    chromium_available, hang_guard, monkeypatch: pytest.MonkeyPatch, serve_fixture_site
) -> None:
    """Even an unbounded `page.evaluate` on a frozen page is cut off by the deadline watchdog."""

    def unbounded_extract(page, _timeout_ms):
        # Simulates a future page call that forgot its timeout.
        page.evaluate("document.title")
        return None

    monkeypatch.setattr(page_capture, "_extract_page", unbounded_extract)
    with serve_fixture_site(HOSTILE_SITE) as origin:
        started = time.monotonic()
        result = _capture(
            origin,
            (f"{origin}/calm.html", f"{origin}/index.html"),
            page_timeout_s=60,
            deadline=started + 5,
        )
        elapsed = time.monotonic() - started

    assert elapsed < 12
    assert result.partial is True
    assert [page.url for page in result.evidence.pages] == [f"{origin}/calm.html"]


def test_one_broken_page_is_recorded_as_failed_and_the_scan_continues(
    chromium_available, monkeypatch: pytest.MonkeyPatch, serve_fixture_site
) -> None:
    """A ValidationError on one page marks that page failed; the next page is still captured."""
    real_extract = page_capture._extract_page

    def extract_or_break(page, timeout_ms):
        if "broken" in page.url:
            # Raises pydantic.ValidationError, as odd page data would.
            FieldEvidence.model_validate({"unexpected": "field"})
        return real_extract(page, timeout_ms)

    monkeypatch.setattr(page_capture, "_extract_page", extract_or_break)
    with serve_fixture_site(HOSTILE_SITE) as origin:
        urls = (f"{origin}/calm.html?broken", f"{origin}/calm.html")
        result = _capture(origin, urls)

    broken, healthy = result.evidence.pages
    assert broken.capture_error == page_capture.PAGE_CAPTURE_FAILED
    assert healthy.capture_error is None and healthy.title == "Calm page"
    assert result.partial is False


def test_hidden_inputs_named_action_or_method_do_not_corrupt_forms(
    chromium_available, serve_routes
) -> None:
    """WordPress/Mailchimp-style hidden `action`/`method` inputs leave the real form intact."""
    page_markup = (
        '<!doctype html><title>Forms</title><base href="/news/">'
        '<form action="subscribe" method="post">'
        '<input type="hidden" name="action" value="mc_subscribe">'
        '<input type="hidden" name="method" value="ajax">'
        '<input type="email" name="email"></form>'
        '<form><input type="hidden" name="method" value="x"><input name="q"></form>'
    )
    with serve_routes({"/": page_markup}) as origin:
        result = _capture(origin, (f"{origin}/",))

    page = result.evidence.pages[0]
    assert page.capture_error is None
    assert [(form.action, form.method) for form in page.forms] == [
        (f"{origin}/news/subscribe", "POST"),
        (f"{origin}/", "GET"),
    ]
    assert [field.name for field in page.forms[0].fields] == ["action", "method", "email"]


def test_page_that_redirects_to_another_site_is_skipped(chromium_available, serve_routes) -> None:
    """`/go` -> 302 -> another host is not stored under the on-site URL."""
    routes = {"/": "<!doctype html><title>Home</title><a href='/go'>go</a>"}
    with serve_routes(routes) as origin:
        other_site = origin.replace("127.0.0.1", "localhost")
        routes["/go"] = (302, {"Location": f"{other_site}/elsewhere"}, b"")
        routes["/elsewhere"] = (
            "<!doctype html><title>OFF SITE</title><form><input name='email'></form>"
        )
        result = _capture(origin, (f"{origin}/go", f"{origin}/"))

    assert [page.url for page in result.evidence.pages] == [f"{origin}/"]
    assert all(page.title != "OFF SITE" for page in result.evidence.pages)


def test_www_and_apex_count_as_the_same_site() -> None:
    """A redirect from the apex to `www.` (or back) keeps the page; another host does not."""
    assert not page_capture._left_the_site("https://www.shop.in/a", "https://shop.in")
    assert not page_capture._left_the_site("https://shop.in/a", "https://www.shop.in")
    assert page_capture._left_the_site("https://evil.in/a", "https://shop.in")
    assert not page_capture._left_the_site("chrome-error://chromewebdata/", "https://shop.in")


def test_capture_waits_politely_between_page_loads(chromium_available, serve_routes) -> None:
    """Two page loads are at least the polite delay apart, as seen by the site's server."""
    load_times: list[float] = []

    def timed_page(handler) -> None:
        load_times.append(time.monotonic())
        body = b"<!doctype html><title>Timed</title>"
        handler.send_response(200)
        handler.send_header("Content-Type", "text/html")
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)

    with serve_routes({"/a": timed_page, "/b": timed_page}) as origin:
        _capture(origin, (f"{origin}/a", f"{origin}/b"), polite_delay_s=1.0)

    assert page_capture.POLITE_DELAY_SECONDS >= 1.0
    assert len(load_times) == 2 and load_times[1] - load_times[0] >= 1.0


def test_manage_preferences_is_not_recorded_as_a_refusal(chromium_available, serve_routes) -> None:
    """A banner with Accept + "Manage preferences" has no first-screen refusal (C06)."""
    banner = (
        '<html><body><div id="cookie-banner" role="dialog"><p>We use cookies.</p>'
        "<button>Accept all</button><button>Manage preferences</button></div></body></html>"
    )
    with serve_routes({"/": banner}) as origin:
        result = _capture(origin, (f"{origin}/",))

    [page] = result.evidence.pages
    assert page.banner.detected is True
    assert page.banner.accept_buttons == ["Accept all"]
    assert page.banner.reject_buttons == []


@pytest.mark.parametrize(
    "refusal", ["Only necessary", "Necessary cookies only", "Disagree", "No thanks", "Reject all"]
)
def test_common_refusal_labels_are_recorded(chromium_available, serve_routes, refusal: str) -> None:
    banner = (
        '<html><body><div id="cookie-banner" role="dialog"><p>We use cookies.</p>'
        f"<button>Accept all</button><button>{refusal}</button></div></body></html>"
    )
    with serve_routes({"/": banner}) as origin:
        result = _capture(origin, (f"{origin}/",))

    assert result.evidence.pages[0].banner.reject_buttons == [refusal]


def test_walled_and_broken_pages_are_kept_out_of_the_checks(chromium_available, serve_routes):
    """A 403, a bot-check page and an empty shell are recorded, but with no content to judge."""
    real = "<title>Shop</title><p>" + "Fresh fish delivered daily. " * 10 + "</p><a href='/a'>a</a>"
    check_page = "<title>Just a moment...</title><p>Checking your browser before accessing.</p>"
    forbidden = (
        403,
        {"Content-Type": "text/html"},
        b"<title>Forbidden</title><form><input name=email></form>",
    )
    empty = (200, {"Content-Type": "text/html"}, b"")
    # A real page between the walls, so "two walls in a row" doesn't stop the capture.
    routes = {"/check": check_page, "/": real, "/forbidden": forbidden, "/empty": empty}
    with serve_routes(routes) as origin:
        urls = tuple(f"{origin}{path}" for path in routes)
        result = _capture(origin, urls)

    by_path = {page.url.removeprefix(origin): page for page in result.evidence.pages}
    assert by_path["/"].capture_error is None and by_path["/"].block_reason is None
    assert by_path["/check"].block_reason == "challenge"
    assert by_path["/forbidden"].block_reason == "refused"
    assert by_path["/empty"].block_reason == "empty"
    for path in ("/check", "/forbidden", "/empty"):
        page = by_path[path]
        # No text or forms: no check can mistake the wall for the owner's page.
        assert page.capture_error and page.forms == [] and page.visible_text == ""


def test_capture_stops_after_two_walls_in_a_row(chromium_available, serve_routes):
    """Two refusals in a row: the site is turning us away, so we stop knocking (rule 9)."""
    forbidden = (403, {"Content-Type": "text/html"}, b"<title>Forbidden</title>")
    routes = {"/w1": forbidden, "/w2": forbidden, "/real": "<p>never visited</p>"}
    with serve_routes(routes) as origin:
        result = _capture(origin, tuple(f"{origin}{path}" for path in routes))
    assert [page.url.removeprefix(origin) for page in result.evidence.pages] == ["/w1", "/w2"]


def test_a_429_bot_check_page_still_means_slow_down(chromium_available, serve_routes):
    """bluetokai: a 429 that shows "Just a moment..." is classed as a bot check, but the
    status still makes capture wait and retry (back-off is judged by the status)."""
    answers = iter([429, 200])

    def home(handler) -> None:
        status = next(answers)
        body = (
            b"<title>Just a moment...</title>"
            if status == 429
            else b"<title>Shop</title><p>" + b"Real page. " * 20 + b"</p><a href='/a'>a</a>"
        )
        handler.send_response(status)
        handler.send_header("Content-Type", "text/html")
        handler.send_header("Retry-After", "0")
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)

    with serve_routes({"/": home}) as origin:
        result = _capture(origin, (f"{origin}/",))
    assert result.evidence.pages[0].capture_error is None


def test_capture_retries_a_slow_down_once_then_skips_that_section(chromium_available, serve_routes):
    """429 then 200 on /a: retried and kept. 429 again on /b: the /b section is skipped,
    and /c (another section) is still visited."""
    answers = {"/a": iter([429, 200]), "/b": iter([429, 429])}
    visits: list[str] = []

    def limited(path: str):
        def answer(handler) -> None:
            status = next(answers[path])
            visits.append(f"{path} {status}")
            body = b"<title>ok</title><p>" + b"Real page text. " * 10 + b"</p><a href='/'>home</a>"
            handler.send_response(status)
            handler.send_header("Content-Type", "text/html")
            handler.send_header("Retry-After", "0")
            handler.send_header("Content-Length", str(len(body)))
            handler.end_headers()
            handler.wfile.write(body)

        return answer

    page_c = "<title>c</title><p>" + "Another real page. " * 10 + "</p><a href='/'>home</a>"
    routes = {"/a": limited("/a"), "/b": limited("/b"), "/c": page_c}
    with serve_routes(routes) as origin:
        result = _capture(origin, tuple(f"{origin}{path}" for path in routes))

    assert visits == ["/a 429", "/a 200", "/b 429"]
    assert result.rate_limited is False
    captured_paths = [page.url.removeprefix(origin) for page in result.evidence.pages]
    assert captured_paths == ["/a", "/b", "/c"]
    assert result.evidence.pages[0].capture_error is None
    assert result.evidence.pages[1].block_reason == "rate_limited"


def test_nothing_to_visit_starts_no_browser(monkeypatch: pytest.MonkeyPatch) -> None:
    """On a 1 GB VM, starting Chromium for zero pages is pure waste."""

    def no_browser():
        raise AssertionError("Chromium must not start when there is nothing to visit")

    monkeypatch.setattr(page_capture, "sync_playwright", no_browser)
    result = page_capture.capture_pages(
        "https://shop.example.in",
        (),
        pages_found=3,
        proxy_url="http://127.0.0.1:1",
        user_agent="AdrianBot",
        allow_private=True,
        page_timeout_s=5,
    )
    assert result.evidence.pages == [] and result.evidence.pages_found == 3


def test_javascript_form_action_is_stored_as_the_page_url(chromium_available, serve_routes) -> None:
    """QA B17: React 19 sets `action="javascript:throw new Error(...)"` on forms it handles.

    That script text must never reach a report: the form is recorded as posting back to the
    page itself, the same as a form with no action.
    """
    page_markup = (
        "<!doctype html><title>React form</title>"
        "<form action=\"javascript:throw new Error('A React form was unexpectedly submitted. "
        "If you called form.submit() manually, consider also calling event.preventDefault().')\">"
        '<input type="email" name="email"></form>'
        '<form action=" JavaScript:void(0)"><input name="phone" type="tel"></form>'
    )
    with serve_routes({"/": page_markup}) as origin:
        result = _capture(origin, (f"{origin}/",))

    page = result.evidence.pages[0]
    assert page.capture_error is None
    assert [form.action for form in page.forms] == [f"{origin}/", f"{origin}/"]

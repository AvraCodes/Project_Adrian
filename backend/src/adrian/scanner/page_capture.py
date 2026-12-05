"""
Chromium page capture.

Big picture: once the crawler chooses a page, this module opens a fresh browser context,
records requests and cookie metadata before any interaction, and extracts public forms,
links, visible text and consent-banner buttons. Every browser connection uses the checking
proxy; the Playwright route applies the network guard again as a second layer.

Hostile pages cannot stall the worker: every call into a page has a time limit, and a
watchdog timer kills the whole browser when the scan's hard deadline passes. A page that
breaks is recorded with `capture_error` and the scan moves on to the next one.
"""

from __future__ import annotations

import json
import logging
import os
import signal
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from typing import Literal, TypeGuard
from urllib.parse import urlsplit

from playwright.sync_api import (
    Browser,
    Page,
    Request,
    Route,
    sync_playwright,
)
from playwright.sync_api import (
    Error as PlaywrightError,
)
from playwright.sync_api import (
    TimeoutError as PlaywrightTimeoutError,
)

from adrian.logs import safe_url
from adrian.scanner import net_guard
from adrian.scanner.blocking import (
    BOT_WALL_REASONS,
    RETRY_AFTER_DEFAULT_SECONDS,
    RETRY_AFTER_MAX_SECONDS,
    SLOWED_DOWN_DELAY_SECONDS,
    SlowDownTracker,
    classify_page,
    classify_unreadable_page,
    parse_retry_after,
)
from adrian.scanner.evidence import (
    BannerEvidence,
    CookieRecord,
    FieldEvidence,
    FormEvidence,
    PageEvidence,
    RequestRecord,
    SiteEvidence,
    redact_url,
)

logger = logging.getLogger(__name__)

VISIBLE_TEXT_LIMIT = 12_000
NETWORK_IDLE_CAP_MS = 3_000
WEBRTC_PROXY_ARGS = ["--force-webrtc-ip-handling-policy=disable_non_proxied_udp"]
# Pause between two Chromium page loads so a scan never hammers the site (CLAUDE.md rule 9).
POLITE_DELAY_SECONDS = 1.0
# Short, plain reasons stored in `PageEvidence.capture_error`.
PAGE_UNRESPONSIVE = "page did not respond in time"
PAGE_CAPTURE_FAILED = "page could not be captured"


# After this many pages in a row turn us away, capture stops visiting the site.
WALLS_IN_A_ROW_TO_STOP = 2


@dataclass(frozen=True, slots=True)
class CaptureResult:
    """Captured site models plus whether the hard deadline stopped more page visits."""

    evidence: SiteEvidence
    partial: bool
    # True when the site asked us to slow down twice, so we stopped visiting more pages.
    rate_limited: bool = False
    # True when two walls in a row (403s, bot checks) made capture stop early.
    stopped_by_walls: bool = False


@dataclass(frozen=True, slots=True)
class _CapturedPage:
    """One page's evidence and screenshot, plus the site's Retry-After answer if it sent one."""

    evidence: PageEvidence
    screenshot: bytes
    retry_after_s: float | None = None


def capture_pages(
    origin: str,
    urls: tuple[str, ...],
    *,
    pages_found: int,
    proxy_url: str,
    user_agent: str,
    allow_private: bool,
    page_timeout_s: float,
    deadline: float | None = None,
    initially_partial: bool = False,
    polite_delay_s: float = POLITE_DELAY_SECONDS,
    on_page: Callable[[PageEvidence, bytes], None] | None = None,
    slow_down: SlowDownTracker | None = None,
    is_important: Callable[[str], bool] = lambda _url: False,
) -> CaptureResult:
    """Capture selected pages in one browser process, with a new context for each page."""
    pages: list[PageEvidence] = []
    partial = initially_partial
    rate_limited = False
    stopped_by_walls = False
    walls_in_a_row = 0
    # Nothing to visit (e.g. discovery was told to stop): don't start a browser at all.
    if not urls:
        return CaptureResult(
            evidence=SiteEvidence(origin=origin, pages_found=pages_found, partial=partial),
            partial=partial,
        )
    # Shared with discovery (worker/pipeline.py): a site that already said "slow down" is
    # visited at the slower pace, and sections it refused stay skipped.
    slow_down = slow_down or SlowDownTracker()
    if slow_down.waited:
        polite_delay_s = max(polite_delay_s, SLOWED_DOWN_DELAY_SECONDS)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True,
            proxy={"server": proxy_url, "bypass": "<-loopback>"},
            args=WEBRTC_PROXY_ARGS,
        )
        # The watchdog kills Chromium at the hard deadline, even if a page's script has
        # frozen the browser in a way no per-call time limit catches.
        watchdog = _BrowserWatchdog(browser, deadline)

        def capture(url: str) -> _CapturedPage | None | Literal["stop"]:
            """One page within its time budget; "stop" when the scan's time is up."""
            remaining_s = _remaining_seconds(deadline)
            if remaining_s <= 0 or watchdog.fired.is_set():
                return "stop"
            page_deadline = time.monotonic() + min(page_timeout_s, remaining_s)
            try:
                return _capture_one_page(
                    browser, origin, url, user_agent, allow_private, page_deadline
                )
            except Exception as error:  # noqa: BLE001 - one bad page must not end the scan
                if watchdog.fired.is_set():
                    return "stop"
                # The error's text often repeats the full URL, so log only its type.
                logger.warning("capture of %s failed: %s", safe_url(url), type(error).__name__)
                return _CapturedPage(PageEvidence(url=url, capture_error=PAGE_CAPTURE_FAILED), b"")

        try:
            for index, url in enumerate(urls):
                if slow_down.is_skipped(url):
                    continue
                # Wait politely between page loads, but never past the scan's deadline.
                if index > 0 and polite_delay_s > 0:
                    time.sleep(max(0.0, min(polite_delay_s, _remaining_seconds(deadline))))
                captured = capture(url)
                # The site said "slow down" (429): retry once at a slower pace, then skip
                # that section of the site, or stop (scanner/blocking.SlowDownTracker).
                action = None
                if _is_rate_limited(captured):
                    action = slow_down.on_rate_limited(url, is_important(url))
                    if action == "retry":
                        polite_delay_s = max(polite_delay_s, SLOWED_DOWN_DELAY_SECONDS)
                        _wait_before_retry(captured.retry_after_s, deadline, polite_delay_s)
                        captured = capture(url)
                        action = None
                        if _is_rate_limited(captured):
                            action = slow_down.on_rate_limited(url, is_important(url))
                if captured == "stop":
                    partial = True
                    break
                # A page that redirected to another site is skipped, not stored.
                if captured is None:
                    continue
                pages.append(captured.evidence)
                if on_page is not None:
                    on_page(captured.evidence, captured.screenshot)
                if action == "stop":
                    rate_limited = True
                    break
                # Two walls in a row (403s, bot checks): the site is turning us away, so we
                # stop instead of knocking on every page (rule 9).
                walled = captured.evidence.block_reason in BOT_WALL_REASONS
                walls_in_a_row = walls_in_a_row + 1 if walled else 0
                if walls_in_a_row >= WALLS_IN_A_ROW_TO_STOP:
                    stopped_by_walls = True
                    break
            if watchdog.fired.is_set():
                partial = True
        finally:
            watchdog.cancel()
            with suppress(PlaywrightError):
                browser.close()

    return CaptureResult(
        evidence=SiteEvidence(
            origin=origin,
            pages=pages,
            pages_found=pages_found,
            partial=partial,
        ),
        partial=partial,
        rate_limited=rate_limited,
        stopped_by_walls=stopped_by_walls,
    )


def _is_rate_limited(captured: object) -> TypeGuard[_CapturedPage]:
    """True when a captured page is the site's "slow down" answer (HTTP 429).

    Judged by the status, not the block reason: a 429 often carries a "Just a moment..."
    bot check (bluetokai), which is classed as a challenge but still means "slow down".
    """
    return isinstance(captured, _CapturedPage) and captured.evidence.http_status == 429


def _wait_before_retry(
    retry_after_s: float | None, deadline: float | None, floor_s: float = 0.0
) -> None:
    """Sleep as long as the site asked (or a default), capped, and never past the deadline.

    Never shorter than our own pace (`floor_s`, which includes robots.txt's Crawl-delay).
    """
    wanted_s = RETRY_AFTER_DEFAULT_SECONDS if retry_after_s is None else max(retry_after_s, floor_s)
    time.sleep(max(0.0, min(wanted_s, RETRY_AFTER_MAX_SECONDS, _remaining_seconds(deadline))))


class _BrowserWatchdog:
    """A timer that kills the Chromium process when the scan's hard deadline passes."""

    def __init__(self, browser: Browser, deadline: float | None) -> None:
        self.fired = threading.Event()
        self._timer: threading.Timer | None = None
        if deadline is None:
            return
        browser_pid = _browser_process_id(browser)
        if browser_pid is None:
            # Per-call time limits still apply; this only loses the last-resort kill.
            logger.warning("could not find the Chromium process id; watchdog not armed")
            return
        delay_s = max(0.0, deadline - time.monotonic())
        self._timer = threading.Timer(delay_s, self._kill, args=(browser_pid,))
        self._timer.daemon = True
        self._timer.start()

    def _kill(self, browser_pid: int) -> None:
        """Runs on the timer thread: any Playwright call still waiting then fails at once."""
        self.fired.set()
        logger.warning("scan deadline reached during a page; closing the browser")
        with suppress(OSError):
            os.kill(browser_pid, signal.SIGKILL)

    def cancel(self) -> None:
        """Stop the timer before the browser closes normally, so it never kills a reused pid."""
        if self._timer is not None:
            self._timer.cancel()


def _browser_process_id(browser: Browser) -> int | None:
    """Ask Chromium for its own process id through the DevTools protocol."""
    try:
        session = browser.new_browser_cdp_session()
        try:
            info = session.send("SystemInfo.getProcessInfo")
        finally:
            session.detach()
    except PlaywrightError:
        return None
    for process in info.get("processInfo", []):
        if process.get("type") == "browser":
            return int(process["id"])
    return None


def _capture_one_page(
    browser: Browser,
    origin: str,
    url: str,
    user_agent: str,
    allow_private: bool,
    page_deadline: float,
) -> _CapturedPage | None:
    """Open one no-cookie context, collect events, then extract facts without clicking.

    Returns None when the page redirected off the site, so nothing about it is stored.
    """
    context = browser.new_context(user_agent=user_agent, service_workers="block")
    # The context is always closed, even when a step below raises, so a broken page never
    # leaves a live tab (and its scripts) running while the next page loads.
    try:
        page = context.new_page()
        request_records = _record_requests(page)
        context.route(
            "**/*",
            lambda route: _guard_route(route, page, origin, allow_private),
        )

        response = _navigate(page, url, _ms_left(page_deadline))
        # Playwright's route only sees the first URL of a redirect chain, so we check where
        # the main frame actually ended up and drop pages that left the site.
        if _left_the_site(page.url, origin):
            return None
        _wait_for_network_idle(page, _ms_left(page_deadline))
        status_code = response.status if response is not None else None
        retry_after_s = (
            parse_retry_after(response.headers.get("retry-after")) if response is not None else None
        )
        final_url = page.url
        extracted = _extract_page(page, _ms_left(page_deadline))
        cookies = [_cookie_record(cookie) for cookie in context.cookies()]
        # Is this the real site? (scanner/blocking.py) A page that isn't (an error status, a
        # bot check, Chromium's error page, an empty shell) gets no screenshot: we store as
        # little of it as we can (CLAUDE.md rule 13), and nothing in it is the owner's page.
        if extracted is None:
            block = classify_unreadable_page(status_code, final_url)
        else:
            title, visible_text, *_rest, element_count = extracted
            block = classify_page(status_code, final_url, title, visible_text, element_count)
        screenshot = b"" if block else _take_screenshot(page, page_deadline)
    finally:
        with suppress(PlaywrightError):
            context.close()

    if extracted is None:
        # The page froze or crashed before we could read it; keep its request evidence. An
        # error status still says why (e.g. 403), so the report can tell a wall from a hang.
        return _CapturedPage(
            PageEvidence(
                url=url,
                http_status=status_code,
                requests=request_records,
                cookies=cookies,
                capture_error=block.message if block else PAGE_UNRESPONSIVE,
                block_reason=block.reason if block else None,
            ),
            screenshot,
            retry_after_s,
        )
    title, visible_text, forms, footer_links, header_links, banner, _element_count = extracted

    # Not the real site: keep the requests it made, but none of its content, so no check can
    # read it as the owner's page.
    if block is not None:
        return _CapturedPage(
            PageEvidence(
                url=url,
                http_status=status_code,
                title=title,
                requests=request_records,
                cookies=cookies,
                capture_error=block.message,
                block_reason=block.reason,
            ),
            screenshot,
            retry_after_s,
        )
    return _CapturedPage(
        PageEvidence(
            url=url,
            http_status=status_code,
            title=title,
            consent_state="none",
            visible_text=visible_text,
            forms=forms,
            requests=request_records,
            cookies=cookies,
            footer_links=footer_links,
            header_links=header_links,
            banner=banner,
        ),
        screenshot,
    )


def _take_screenshot(page: Page, page_deadline: float) -> bytes:
    """A full-page PNG within the page's time budget; empty when the page won't render."""
    try:
        return page.screenshot(full_page=True, type="png", timeout=_ms_left(page_deadline))
    except PlaywrightError:
        return b""


def _record_requests(page: Page) -> list[RequestRecord]:
    """Attach listeners that log every request the page makes, in the order it makes them."""
    request_records: list[RequestRecord] = []
    records_by_request_id: dict[int, RequestRecord] = {}

    def record_request(request: Request) -> None:
        """Record the request immediately; response details are filled in if they arrive."""
        record = RequestRecord(
            url=redact_url(request.url),  # no query values: they can carry tokens or emails
            method=request.method,
            resource_type=request.resource_type,
        )
        request_records.append(record)
        records_by_request_id[id(request)] = record

    def record_response(response) -> None:
        """Attach response status to the request row without changing its original URL."""
        record = records_by_request_id.get(id(response.request))
        if record is not None:
            record.status_code = response.status

    def record_failure(request: Request) -> None:
        """Keep a short network failure reason so blocked requests remain visible as evidence."""
        record = records_by_request_id.get(id(request))
        if record is not None:
            record.failure = request.failure

    page.on("request", record_request)
    page.on("response", record_response)
    page.on("requestfailed", record_failure)
    return request_records


def _guard_route(route: Route, page: Page, origin: str, allow_private: bool) -> None:
    """Refuse blocked requests and off-origin main-frame redirects before Chromium sends them."""
    request = route.request
    try:
        net_guard.check_url(request.url, allow_private)
        if (
            request.is_navigation_request()
            and request.frame == page.main_frame
            and not _same_site(request.url, origin)
        ):
            route.abort("blockedbyclient")
            return
        route.continue_()
    except (ValueError, PlaywrightError):
        route.abort("blockedbyclient")


def _navigate(page: Page, url: str, timeout_ms: int):
    """Load the document but keep a failed page open so its request evidence can be saved."""
    try:
        return page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
    except PlaywrightTimeoutError:
        return None
    except PlaywrightError:
        return None


def _wait_for_network_idle(page: Page, timeout_ms: int) -> None:
    """Give late scripts a short chance to settle without letting them stall the scan."""
    idle_timeout_ms = min(NETWORK_IDLE_CAP_MS, timeout_ms)
    with suppress(PlaywrightTimeoutError):
        page.wait_for_load_state("networkidle", timeout=idle_timeout_ms)


def _extract_page(
    page: Page, timeout_ms: int
) -> tuple[str | None, str, list[FormEvidence], list[str], list[str], BannerEvidence, int] | None:
    """Read only public labels and default states; never inspect typed field values.

    Returns None if the page does not answer in time. We use `wait_for_function` rather
    than `evaluate` because only the former accepts a time limit, and a page stuck in an
    endless script loop would otherwise block the worker forever.
    """
    try:
        handle = page.wait_for_function(
            """() => {
              const clean = (value) => (value || '').replace(/\\s+/g, ' ').trim();
              const fieldInfo = (element) => {
                const labels = element.labels ? Array.from(element.labels) : [];
                const parentLabel = element.closest('label');
                // HTML type keywords are case-insensitive: type="CHECKBOX" is a checkbox.
                const inputType = (element.getAttribute('type') || '').toLowerCase() || null;
                return {
                  tag: element.tagName.toLowerCase(),
                  input_type: inputType,
                  name: element.getAttribute('name'),
                  element_id: element.id || null,
                  label: clean(labels[0]?.innerText || parentLabel?.innerText
                    || element.getAttribute('aria-label')),
                  placeholder: element.getAttribute('placeholder'),
                  required: Boolean(element.required),
                  default_checked: inputType === 'checkbox' || inputType === 'radio'
                    ? Boolean(element.defaultChecked) : null,
                  options: element.tagName === 'SELECT'
                    ? Array.from(element.options).map((option) => clean(option.text)) : [],
                };
              };
              // Read attributes, not form.action / form.method: a hidden input named
              // "action" or "method" (common in WordPress and Mailchimp forms) replaces
              // those properties with the input element itself.
              const find = (root, selector) => Array.from(
                Element.prototype.querySelectorAll.call(root, selector));
              // A form with no action posts back to this page. A `javascript:` action
              // (React 19 puts `javascript:throw new Error(...)` there) is handled by a
              // script: it also counts as this page, so script text never reaches a report.
              const formAction = (form) => {
                const raw = Element.prototype.getAttribute.call(form, 'action');
                if (!raw) return location.href;
                try {
                  const resolved = new URL(raw, document.baseURI);
                  return resolved.protocol === 'javascript:' ? location.href : resolved.href;
                } catch { return raw; }
              };
              const formMethod = (form) => {
                const raw = (Element.prototype.getAttribute.call(form, 'method') || '')
                  .trim().toUpperCase();
                return ['GET', 'POST', 'DIALOG'].includes(raw) ? raw : 'GET';
              };
              const formContext = (form) => {
                // The nearest section-like container (past any wrapper divs), or else the
                // immediate parent; never the whole page.
                const sectionSelector = 'section, article, aside, fieldset, [role="region"]';
                const section = form.parentElement && form.parentElement.closest(sectionSelector);
                const parent = section || form.parentElement;
                const wholePage = !parent || ['BODY', 'MAIN', 'HTML'].includes(parent.tagName);
                const scope = wholePage ? form : parent;
                return {
                  context_text: clean(scope.innerText).slice(0, 1000),
                  context_links: find(scope, 'a[href]').map((link) => link.href),
                };
              };
              const forms = Array.from(document.querySelectorAll('form')).map((form) => ({
                action: formAction(form),
                method: formMethod(form),
                fields: find(form, 'input, select, textarea').map(fieldInfo),
                notice_links: find(form, 'a[href]').map((link) => link.href),
                // A notice may sit next to the form rather than inside it (C03): keep the
                // text and links of its nearest container, unless that is the whole page.
                ...formContext(form),
              }));
              const footer_links = Array.from(document.querySelectorAll(
                'footer a[href], [role="contentinfo"] a[href]'
              )).map((link) => link.href);
              const header_links = Array.from(document.querySelectorAll(
                'header a[href], nav a[href], [role="banner"] a[href]'
              )).map((link) => link.href);
              const visible = (element) => {
                const style = getComputedStyle(element);
                return Boolean(element.getClientRects().length) && style.visibility !== 'hidden'
                  && style.display !== 'none';
              };
              const buttonSelector =
                'button, [role="button"], input[type="button"], input[type="submit"]'
              const buttonElements = Array.from(
                document.querySelectorAll(buttonSelector)
              ).filter(visible);
              const buttonLabel = (element) => clean(
                element.innerText || element.value || element.getAttribute('aria-label')
              );
              const accept = /\\b(accept|agree|allow|ok|got it)\\b|स्वीकार/i;
              // Only an actual refusal counts: "Manage preferences" opens more choices, it
              // doesn't say no (C06 asks whether refusing is as easy as accepting).
              const reject = new RegExp(
                // In a JS string a word boundary is written \\b (\b would be a backspace).
                '\\\\b(reject|decline|deny|refuse|disagree|no,? thanks'
                + '|only (strictly )?(necessary|essential)'
                + '|(strictly )?(necessary|essential)( cookies)? only'
                + '|use (only )?(necessary|essential) cookies)\\\\b', 'i');
              const acceptElement = buttonElements.find((element) =>
                accept.test(buttonLabel(element)));
              const container = acceptElement && (
                acceptElement.closest(
                  '[role="dialog"], [aria-label*="cookie" i], [id*="cookie" i], '
                  + '[class*="cookie" i], [id*="consent" i], [class*="consent" i]')
                || acceptElement.parentElement
              );
              const containedButtons = container
                ? Array.from(container.querySelectorAll(buttonSelector)).filter(visible) : [];
              const acceptButtons = containedButtons.map(buttonLabel).filter((label) =>
                accept.test(label));
              const rejectButtons = containedButtons.map(buttonLabel).filter((label) =>
                reject.test(label));
              const banner = {
                detected: acceptButtons.length > 0,
                text: acceptButtons.length ? clean(container.innerText).slice(0, 2000) : '',
                accept_buttons: acceptButtons,
                reject_buttons: rejectButtons,
              };
              // A JSON string, so Python receives a plain value without another page call.
              return JSON.stringify({
                title: document.title,
                visible_text: clean(document.body?.innerText).slice(0, 12000),
                forms,
                footer_links,
                header_links,
                banner,
                // Things a visitor could use; an empty shell has none (scanner/blocking.py).
                // Hidden inputs (e.g. a CSRF token) don't count: a visitor can't use them.
                element_count: document.querySelectorAll(
                  'a[href], form, button, input:not([type=hidden]), select, textarea').length,
              });
            }""",
            timeout=timeout_ms,
        )
        extracted = json.loads(handle.json_value())
    except PlaywrightError:
        return None
    forms = [
        FormEvidence(
            action=redact_url(form["action"]),
            method=form["method"],
            fields=[FieldEvidence.model_validate(field) for field in form["fields"]],
            notice_links=form["notice_links"],
            context_text=form["context_text"],
            context_links=form["context_links"],
        )
        for form in extracted["forms"]
    ]
    return (
        extracted["title"],
        extracted["visible_text"][:VISIBLE_TEXT_LIMIT],
        forms,
        extracted["footer_links"],
        extracted["header_links"],
        BannerEvidence.model_validate(extracted["banner"]),
        int(extracted["element_count"]),
    )


def _cookie_record(cookie: dict[str, object]) -> CookieRecord:
    """Drop the browser's cookie value before it crosses the evidence boundary."""
    expires = float(cookie["expires"]) if cookie.get("expires", -1) not in {-1, None} else None
    same_site = cookie.get("sameSite")
    return CookieRecord(
        name=str(cookie.get("name", "")),
        domain=str(cookie.get("domain", "")),
        path=str(cookie.get("path", "/")),
        expires=expires,
        http_only=bool(cookie.get("httpOnly", False)),
        secure=bool(cookie.get("secure", False)),
        same_site=str(same_site) if same_site else None,
    )


def _same_site(candidate: str, origin: str) -> bool:
    """Compare scheme, host and port, counting `www.example.in` and `example.in` as one site."""
    try:
        candidate_parts = urlsplit(candidate)
        origin_parts = urlsplit(origin)
        candidate_port = candidate_parts.port or (443 if candidate_parts.scheme == "https" else 80)
        origin_port = origin_parts.port or (443 if origin_parts.scheme == "https" else 80)
    except ValueError:
        return False
    if candidate_parts.hostname is None or origin_parts.hostname is None:
        return False
    return (
        candidate_parts.scheme.lower() == origin_parts.scheme.lower()
        and _without_www(candidate_parts.hostname) == _without_www(origin_parts.hostname)
        and candidate_port == origin_port
    )


def _without_www(hostname: str) -> str:
    """Drop one leading `www.` so the apex and www hosts compare equal."""
    hostname = hostname.lower().rstrip(".")
    return hostname.removeprefix("www.")


def _left_the_site(final_url: str, origin: str) -> bool:
    """True when the main frame ended on another site's web page after redirects.

    Browser error pages (`chrome-error://`, `about:blank`) are not another site: they mean
    the load failed, and we still keep that page's request evidence.
    """
    if urlsplit(final_url).scheme not in {"http", "https"}:
        return False
    return not _same_site(final_url, origin)


def _ms_left(page_deadline: float) -> int:
    """Milliseconds left in this page's budget; at least 1 so Playwright fails fast, not never."""
    return max(1, int((page_deadline - time.monotonic()) * 1000))


def _remaining_seconds(deadline: float | None) -> float:
    """Return the time left in the capture budget, or infinity when no deadline was set."""
    return float("inf") if deadline is None else deadline - time.monotonic()

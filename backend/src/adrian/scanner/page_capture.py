"""
Chromium page capture.

Big picture: once the crawler chooses a page, this module opens a fresh browser context,
records requests and cookie metadata before any interaction, and extracts public forms,
links, visible text and consent-banner buttons. Every browser connection uses the checking
proxy; the Playwright route applies the network guard again as a second layer.

Hostile pages cannot stall the worker: every call into a page has a time limit, and a
watchdog timer kills the whole browser when the scan's hard deadline passes. A page that
breaks is recorded with `capture_error` and the scan moves on to the next one.

The pilot runs on a 1 GB machine (M9 plan, part D), so capture stays light:
- the screenshot is a JPEG of the top of the page only (at most 5000 px tall);
- Chromium is replaced with a fresh one every 8 pages, and at once after a page froze or
  crashed, so one bad page can't take every later page down with it;
- video and audio files are never downloaded (they are still listed as requests).
"""

from __future__ import annotations

import json
import logging
import os
import signal
import threading
import time
from collections.abc import Callable, Collection
from contextlib import suppress
from dataclasses import dataclass
from typing import Literal, TypeGuard
from urllib.parse import urlsplit

# Playwright raises this when a page or browser died under us, but doesn't export it publicly.
from playwright._impl._errors import TargetClosedError
from playwright.sync_api import (
    Browser,
    Page,
    Playwright,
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
# Privacy notices are long; withdrawal and rights sections often sit past 12 000 characters,
# so pages ranked as notices keep more of their text (M9 E4).
NOTICE_TEXT_LIMIT = 60_000
# Links read from each rendered page to find more pages (M9 B1); the page script uses 300.
MAX_PAGE_LINKS = 300
NETWORK_IDLE_CAP_MS = 3_000
WEBRTC_PROXY_ARGS = ["--force-webrtc-ip-handling-policy=disable_non_proxied_udp"]
# Pause between two Chromium page loads so a scan never hammers the site (CLAUDE.md rule 9).
POLITE_DELAY_SECONDS = 1.0
# Short, plain reasons stored in `PageEvidence.capture_error`.
PAGE_UNRESPONSIVE = "page did not respond in time"
PAGE_CAPTURE_FAILED = "page could not be captured"

# Screenshots (M9 D1): a 1280 px wide view, cut to the top 5000 px and saved as a JPEG, so a
# very tall page can't make Chromium build a huge image (a likely cause of a frozen worker).
VIEWPORT_WIDTH = 1280
VIEWPORT_HEIGHT = 720
SCREENSHOT_MAX_HEIGHT_PX = 5_000
SCREENSHOT_JPEG_QUALITY = 60

# Browser recycling (M9 D2): a fresh Chromium after this many pages, so memory that builds up
# over a scan is handed back, and right away after a page froze or crashed.
PAGES_PER_BROWSER = 8
# No GPU on the server, and at most two page processes, to keep Chromium small.
CHROMIUM_ARGS = [*WEBRTC_PROXY_ARGS, "--disable-gpu", "--renderer-process-limit=2"]
# The failure reason stored for video and audio requests, which we refuse to download.
MEDIA_BLOCKED = "blocked by Adrian"


# Scrolling (M9 C1): footers that load only when scrolled into view hold the privacy link.
# One viewport per step, within these limits, then a short wait for the network to settle.
SCROLL_MAX_STEPS = 8
SCROLL_MAX_PX = 15_000
SCROLL_MAX_S = 3.0
SCROLL_SETTLE_MAX_S = 1.5
# The settle wait ends once no new request has started for this long.
SCROLL_QUIET_S = 0.5
# A pause after each step so lazy content (IntersectionObserver) gets a chance to load.
SCROLL_STEP_PAUSE_MS = 200
# Total scrolling time per scan (CTO time budget), so 20 pages stay under the scan limit.
SCROLL_BUDGET_PER_SCAN_S = 30.0

# When a request was made: while the page loaded, or after we scrolled it (M9 C1).
RequestPhase = Literal["load", "after_scroll"]
# What `_extract_page` reads: title, visible text, forms, footer links, header links, the
# consent banner, page links, the count of usable elements and the page height.
type _Extracted = tuple[
    str | None,
    str,
    list[FormEvidence],
    list[str],
    list[str],
    BannerEvidence,
    list[tuple[str, str]],
    int,
    int,
]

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
    # True when the page crashed its renderer: the browser is replaced before the next page.
    crashed: bool = False
    # Every link on the rendered page as (address, link text), at most MAX_PAGE_LINKS. Not
    # stored: capture hands them to the crawler's queue to find JS-built pages (M9 B1).
    links: tuple[tuple[str, str], ...] = ()
    # True when the page froze before we could read it, whatever its status (a frozen 403
    # page carries the block message, so the error text alone can't tell us it froze).
    froze: bool = False


def capture_pages(
    origin: str,
    urls: Collection[str],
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
    launch_browser: Callable[[Playwright, str], Browser] | None = None,
    on_links: Callable[[list[tuple[str, str]]], None] | None = None,
    is_notice: Callable[[str], bool] = lambda _url: False,
) -> CaptureResult:
    """Capture selected pages with a new context for each page and a fresh browser every
    `PAGES_PER_BROWSER` pages (or after a crash).

    `launch_browser(playwright, proxy_url)` starts one Chromium; tests swap it for a fake.
    `urls` may grow while we visit it (crawler.CaptureQueue): after each real page,
    `on_links` gets that page's rendered links so JS-built pages can join the queue.
    `is_notice(url)` says whether the crawler ranked a page as a privacy notice, so its text
    is kept up to NOTICE_TEXT_LIMIT characters instead of VISIBLE_TEXT_LIMIT (M9 E4).
    """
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
    launch = launch_browser or _launch_chromium
    # Scrolling time shared by every page of this scan (M9 C1).
    scroll_budget = _ScrollBudget(SCROLL_BUDGET_PER_SCAN_S)
    with sync_playwright() as playwright:
        # One Chromium at a time, started when a page needs it and replaced as it wears out.
        browsers = _RecyclingBrowser(lambda: launch(playwright, proxy_url), deadline)

        def capture(url: str) -> _CapturedPage | None | Literal["stop"]:
            """One page within its time budget; "stop" when the scan's time is up."""
            remaining_s = _remaining_seconds(deadline)
            if remaining_s <= 0 or browsers.deadline_hit.is_set():
                return "stop"
            # A replacement browser can fail to start (on the 1 GB VM, usually out of memory).
            # Once we hold pages, that ends the scan as partial instead of losing them; if
            # not even the first browser starts, the scan fails as before.
            try:
                browser = browsers.get()
            except Exception as error:
                if not pages:
                    raise
                logger.warning("browser relaunch failed: %s", type(error).__name__)
                return "stop"
            page_deadline = time.monotonic() + min(page_timeout_s, remaining_s)
            # Owned here, so a crash is still known when the page raises a plain error.
            crash_seen: list[bool] = []
            try:
                captured = _capture_one_page(
                    browser,
                    origin,
                    url,
                    user_agent,
                    allow_private,
                    page_deadline,
                    crash_seen,
                    text_limit=NOTICE_TEXT_LIMIT if is_notice(url) else VISIBLE_TEXT_LIMIT,
                    scroll_budget=scroll_budget,
                )
            except Exception as error:  # noqa: BLE001 - one bad page must not end the scan
                if browsers.deadline_hit.is_set():
                    return "stop"
                # The error's text often repeats the full URL, so log only its type.
                logger.warning("capture of %s failed: %s", safe_url(url), type(error).__name__)
                captured = _CapturedPage(
                    PageEvidence(url=url, capture_error=PAGE_CAPTURE_FAILED),
                    b"",
                    # "Target closed": the page or the whole browser died under us; or the
                    # renderer crashed and the wait that noticed raised a plain error.
                    crashed=isinstance(error, TargetClosedError) or bool(crash_seen),
                )
            browsers.page_done(wore_out=captured is not None and _wore_out_browser(captured))
            return captured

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
                if on_links is not None and captured.links:
                    on_links(list(captured.links))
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
            if browsers.deadline_hit.is_set():
                partial = True
        finally:
            browsers.close()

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


@dataclass(slots=True)
class _ScrollBudget:
    """Seconds of scrolling left for the whole scan; each scrolled page spends some."""

    seconds_left: float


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


def _launch_chromium(playwright: Playwright, proxy_url: str) -> Browser:
    """Start one headless Chromium whose every connection goes through the checking proxy."""
    return playwright.chromium.launch(
        headless=True,
        proxy={"server": proxy_url, "bypass": "<-loopback>"},
        args=CHROMIUM_ARGS,
    )


def _wore_out_browser(captured: _CapturedPage) -> bool:
    """True when a page froze or crashed: its browser may be stuck, so we start a new one."""
    return (
        captured.crashed or captured.froze or captured.evidence.capture_error == PAGE_UNRESPONSIVE
    )


class _RecyclingBrowser:
    """Hands out one live Chromium, replacing it every `PAGES_PER_BROWSER` pages or when a
    page froze or crashed it (M9 D2). Each browser gets its own deadline watchdog."""

    def __init__(self, launch: Callable[[], Browser], deadline: float | None) -> None:
        self._launch = launch
        self._deadline = deadline
        self._browser: Browser | None = None
        self._watchdog: _BrowserWatchdog | None = None
        self._pages_on_browser = 0
        # Set by any browser's watchdog once the scan's hard deadline has passed.
        self.deadline_hit = threading.Event()

    def get(self) -> Browser:
        """The current browser, launching a fresh one (and arming its watchdog) if needed."""
        if self._browser is None:
            self._browser = self._launch()
            self._watchdog = _BrowserWatchdog(self._browser, self._deadline, self.deadline_hit)
            self._pages_on_browser = 0
        return self._browser

    def page_done(self, *, wore_out: bool) -> None:
        """Count one page; retire the browser when it is due, stuck, or already gone."""
        self._pages_on_browser += 1
        browser_gone = self._browser is not None and not self._browser.is_connected()
        if wore_out or browser_gone or self._pages_on_browser >= PAGES_PER_BROWSER:
            self.close()

    def close(self) -> None:
        """Stop the watchdog first (so it never kills a reused pid), then close the browser."""
        if self._watchdog is not None:
            self._watchdog.cancel()
        if self._browser is not None:
            with suppress(PlaywrightError):
                self._browser.close()
        self._browser = None
        self._watchdog = None


class _BrowserWatchdog:
    """A timer that kills the Chromium process when the scan's hard deadline passes."""

    def __init__(self, browser: Browser, deadline: float | None, fired: threading.Event) -> None:
        self.fired = fired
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
    crashed: list[bool] | None = None,
    *,
    text_limit: int = VISIBLE_TEXT_LIMIT,
    scroll_budget: _ScrollBudget | None = None,
) -> _CapturedPage | None:
    """Open one no-cookie context, collect events, then extract facts without clicking.

    Returns None when the page redirected off the site, so nothing about it is stored.
    `crashed` gets True appended if the renderer crashes (the caller's list, so the crash is
    known even when this function raises). `text_limit` caps the stored visible text;
    `scroll_budget` (None = never scroll) is the scan's scrolling time left (M9 C1).
    """
    context = browser.new_context(
        user_agent=user_agent,
        service_workers="block",
        viewport={"width": VIEWPORT_WIDTH, "height": VIEWPORT_HEIGHT},
    )
    # Set when the page's renderer crashes; the browser is then replaced (M9 D2).
    crashed = crashed if crashed is not None else []
    # The context is always closed, even when a step below raises, so a broken page never
    # leaves a live tab (and its scripts) running while the next page loads.
    try:
        page = context.new_page()
        page.on("crash", lambda _page: crashed.append(True))
        # Requests are tagged "load" until we start scrolling, then "after_scroll".
        phase: list[RequestPhase] = ["load"]
        request_records = _record_requests(page, phase)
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
        # Cookies and the consent banner are read BEFORE we scroll, so they show the page
        # exactly as a first-time visitor who touched nothing sees it.
        cookies = [_cookie_record(cookie) for cookie in context.cookies()]
        if (
            extracted is not None
            and scroll_budget is not None
            and scroll_budget.seconds_left > 0
            and _needs_scroll(url, extracted[3])
        ):
            extracted = _scroll_and_reread(
                page, page_deadline, scroll_budget, phase, request_records, extracted
            )
        # Is this the real site? (scanner/blocking.py) A page that isn't (an error status, a
        # bot check, Chromium's error page, an empty shell) gets no screenshot: we store as
        # little of it as we can (CLAUDE.md rule 13), and nothing in it is the owner's page.
        page_height = 0
        if extracted is None:
            block = classify_unreadable_page(status_code, final_url)
        else:
            title, visible_text, *_rest, element_count, page_height = extracted
            block = classify_page(status_code, final_url, title, visible_text, element_count)
        # A page that froze before we could read it gets no screenshot either: the attempt
        # would only spend the rest of its time budget on a stuck renderer.
        screenshot = (
            _take_screenshot(page, page_deadline, page_height)
            if extracted is not None and block is None
            else b""
        )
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
            crashed=bool(crashed),
            froze=True,
        )
    title, visible_text, forms, footer_links, header_links, banner, page_links, *_counts = extracted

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
            crashed=bool(crashed),
        )
    return _CapturedPage(
        PageEvidence(
            url=url,
            http_status=status_code,
            title=title,
            consent_state="none",
            visible_text=visible_text[:text_limit],
            forms=forms,
            requests=request_records,
            cookies=cookies,
            footer_links=footer_links,
            header_links=header_links,
            banner=banner,
        ),
        screenshot,
        crashed=bool(crashed),
        links=tuple(page_links),
    )


def _take_screenshot(page: Page, page_deadline: float, page_height: int) -> bytes:
    """A JPEG of the top of the page (at most 5000 px), within the page's time budget.

    `full_page=True` lets the picture reach below the first screen; the clip stops Chromium
    from drawing the rest of a very tall page. Empty when the page won't render.
    """
    clip_height = max(1, min(page_height, SCREENSHOT_MAX_HEIGHT_PX))
    try:
        return page.screenshot(
            full_page=True,
            clip={"x": 0, "y": 0, "width": VIEWPORT_WIDTH, "height": clip_height},
            type="jpeg",
            quality=SCREENSHOT_JPEG_QUALITY,
            timeout=_ms_left(page_deadline),
        )
    except PlaywrightError:
        return b""


def _needs_scroll(url: str, footer_links: list[str]) -> bool:
    """Scroll the home page, and any page whose footer shows no privacy link yet: a lazy
    footer may hold it. Other pages are read as loaded, to keep the scan fast."""
    if urlsplit(url).path in ("", "/"):
        return True
    return not any("privacy" in link.lower() for link in footer_links)


def _scroll_and_reread(
    page: Page,
    page_deadline: float,
    budget: _ScrollBudget,
    phase: list[RequestPhase],
    request_records: list[RequestRecord],
    before: _Extracted,
) -> _Extracted:
    """Scroll down the page, let it settle, and read it again (M9 C1).

    The consent banner stays as read before scrolling. If the page stops answering, the
    first reading is kept, so scrolling can only add to what we saw.
    """
    started = time.monotonic()
    phase[0] = "after_scroll"
    scroll_until = started + min(SCROLL_MAX_S, budget.seconds_left)
    _scroll_down(page, min(scroll_until, page_deadline))
    settle_until = time.monotonic() + SCROLL_SETTLE_MAX_S
    _wait_for_quiet_network(page, request_records, min(settle_until, page_deadline))
    budget.seconds_left -= time.monotonic() - started
    after = _extract_page(page, _ms_left(page_deadline))
    if after is None:
        return before
    title, visible_text, forms, footer_links, header_links, _banner, *rest = after
    return (title, visible_text, forms, footer_links, header_links, before[5], *rest)


def _scroll_down(page: Page, scroll_until: float) -> None:
    """Scroll one screen at a time until the bottom, or SCROLL_MAX_STEPS / SCROLL_MAX_PX.

    Each step runs inside `wait_for_function`, which has a time limit, so a page stuck in a
    script loop can't stall us here (a plain `evaluate` would wait forever).
    """
    for _step in range(min(SCROLL_MAX_STEPS, SCROLL_MAX_PX // VIEWPORT_HEIGHT)):
        ms_left = int((scroll_until - time.monotonic()) * 1000)
        if ms_left <= 0:
            return
        try:
            # Returns "bottom" (truthy) when there is nothing left to scroll.
            handle = page.wait_for_function(
                """(step) => {
                  const height = document.documentElement.scrollHeight;
                  if (window.scrollY + window.innerHeight >= height - 2) return 'bottom';
                  window.scrollBy(0, step);
                  return 'scrolled';
                }""",
                arg=VIEWPORT_HEIGHT,
                timeout=ms_left,
            )
            if handle.json_value() == "bottom":
                return
            # A short pause so content that appears when scrolled into view can load.
            page.wait_for_timeout(min(SCROLL_STEP_PAUSE_MS, ms_left))
        except PlaywrightError:
            return


def _wait_for_quiet_network(
    page: Page, request_records: list[RequestRecord], settle_until: float
) -> None:
    """Wait until no new request has started for SCROLL_QUIET_S, or until `settle_until`.

    Playwright's own "networkidle" already fired at load, so we watch our request log.
    `wait_for_timeout` (not `time.sleep`) lets Playwright deliver request events meanwhile.
    """
    count, quiet_since = len(request_records), time.monotonic()
    with suppress(PlaywrightError):
        while (now := time.monotonic()) < settle_until and now - quiet_since < SCROLL_QUIET_S:
            page.wait_for_timeout(100)
            if len(request_records) != count:
                count, quiet_since = len(request_records), time.monotonic()


def _record_requests(page: Page, phase: list[RequestPhase] | None = None) -> list[RequestRecord]:
    """Attach listeners that log every request the page makes, in the order it makes them.

    `phase[0]` is read when each request starts, so requests made after we begin scrolling
    are tagged "after_scroll" (M9 C1).
    """
    phase = phase if phase is not None else ["load"]
    request_records: list[RequestRecord] = []
    records_by_request_id: dict[int, RequestRecord] = {}

    def record_request(request: Request) -> None:
        """Record the request immediately; response details are filled in if they arrive."""
        record = RequestRecord(
            url=redact_url(request.url),  # no query values: they can carry tokens or emails
            method=request.method,
            resource_type=request.resource_type,
            phase=phase[0],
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
            # Video and audio are refused by us (see _guard_route), not by the site: say so.
            record.failure = MEDIA_BLOCKED if request.resource_type == "media" else request.failure

    page.on("request", record_request)
    page.on("response", record_response)
    page.on("requestfailed", record_failure)
    return request_records


def _guard_route(route: Route, page: Page, origin: str, allow_private: bool) -> None:
    """Refuse blocked requests, off-origin main-frame redirects, and video or audio files
    before Chromium sends them."""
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
        # Video and audio files are the heaviest downloads and tell us nothing about privacy,
        # so we never fetch them (M9 D2). The request itself is still kept as evidence.
        if request.resource_type == "media":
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


def _extract_page(page: Page, timeout_ms: int) -> _Extracted | None:
    """Read only public labels and default states; never inspect typed field values.

    Before the last two values come the page's links as (address, link text), at most
    MAX_PAGE_LINKS. The last two values are the count of usable elements and the page's
    height in CSS px.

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
              // Many footers are a plain <div class="site-footer">, so an id or class that
              // says "footer" counts too (M9 E4). A Set drops links seen twice when nested.
              const footer_links = [...new Set(Array.from(document.querySelectorAll(
                'footer a[href], [role="contentinfo"] a[href], [id*="footer" i] a[href], '
                + '[class*="footer" i] a[href]'
              )).map((link) => link.href))];
              const header_links = Array.from(document.querySelectorAll(
                'header a[href], nav a[href], [role="banner"] a[href]'
              )).map((link) => link.href);
              // Every link a visitor could follow, with its words, so pages that only exist
              // as JavaScript-built links can still be found (M9 B1). Capped to stay light.
              const page_links = Array.from(document.querySelectorAll('a[href]'))
                .filter((link) => link.href.startsWith('http'))
                .slice(0, 300)  // MAX_PAGE_LINKS
                .map((link) => [link.href,
                  (link.getAttribute('aria-label') || link.textContent || '').trim().slice(0, 80)]);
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
              // Inputs outside any <form> (React-style forms, M9 E4): group them by their
              // nearest section, and treat a group as a form only when it has a submit-like
              // button. Search boxes are left out: they collect no personal data.
              const submitWords = new RegExp('submit|send|sign ?up|subscribe|register|log ?in'
                + '|sign ?in|continue|otp|enquire|request|book|apply|join|notify|get started', 'i');
              const isSubmit = (button) => !button.closest('form') && (
                (button.getAttribute('type') || '').toLowerCase() === 'submit'
                || submitWords.test(buttonLabel(button)));
              const hasSubmit = (root) => find(root, buttonSelector).filter(visible).some(isSubmit);
              const isSearch = (element) =>
                (element.getAttribute('type') || '').toLowerCase() === 'search'
                || Boolean(element.closest('[role="search"]'))
                || /search/i.test([element.getAttribute('name'), element.id,
                  element.getAttribute('placeholder'), element.getAttribute('aria-label')]
                  .join(' '));
              const groupSelector = 'section, article, aside, fieldset, footer, header, dialog, '
                + '[role="region"], [role="dialog"], main';
              const groups = new Map();
              for (const element of document.querySelectorAll('input, select, textarea')) {
                const type = (element.getAttribute('type') || '').toLowerCase();
                if (element.form || element.closest('form') || isSearch(element)
                  || ['hidden', 'submit', 'button', 'reset', 'image'].includes(type)) continue;
                const scope = element.closest(groupSelector) || document.body;
                if (!groups.has(scope)) groups.set(scope, []);
                groups.get(scope).push(element);
              }
              groups.forEach((fields, scope) => {
                if (!hasSubmit(scope)) return;
                // The smallest box holding all the fields and a submit button stands in for
                // the <form>, so notice links are read from the form itself, not the page.
                let box = fields[0].parentElement;
                while (box !== scope && !(fields.every((field) => box.contains(field))
                  && hasSubmit(box))) box = box.parentElement;
                // A box that is the whole page has no "own" links or text to read.
                const wholePage = ['BODY', 'MAIN', 'HTML'].includes(box.tagName);
                forms.push({
                  action: location.href,
                  method: 'POST',
                  fields: fields.map(fieldInfo),
                  notice_links: wholePage ? [] : find(box, 'a[href]').map((link) => link.href),
                  ...(wholePage ? { context_text: '', context_links: [] } : formContext(box)),
                });
              });
              const banner = {
                detected: acceptButtons.length > 0,
                text: acceptButtons.length ? clean(container.innerText).slice(0, 2000) : '',
                accept_buttons: acceptButtons,
                reject_buttons: rejectButtons,
              };
              // A JSON string, so Python receives a plain value without another page call.
              return JSON.stringify({
                title: document.title,
                // NOTICE_TEXT_LIMIT; capture cuts other pages to VISIBLE_TEXT_LIMIT.
                visible_text: clean(document.body?.innerText).slice(0, 60000),
                forms,
                footer_links,
                header_links,
                banner,
                page_links,
                // Things a visitor could use; an empty shell has none (scanner/blocking.py).
                // Hidden inputs (e.g. a CSRF token) don't count: a visitor can't use them.
                element_count: document.querySelectorAll(
                  'a[href], form, button, input:not([type=hidden]), select, textarea').length,
                // How tall the page is, so the screenshot can stop at 5000 px (M9 D1).
                page_height: Math.max(document.documentElement.scrollHeight,
                  document.body ? document.body.scrollHeight : 0),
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
        extracted["visible_text"][:NOTICE_TEXT_LIMIT],
        forms,
        extracted["footer_links"],
        extracted["header_links"],
        BannerEvidence.model_validate(extracted["banner"]),
        [(str(href), str(text)) for href, text in extracted["page_links"][:MAX_PAGE_LINKS]],
        int(extracted["element_count"]),
        int(extracted["page_height"]),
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

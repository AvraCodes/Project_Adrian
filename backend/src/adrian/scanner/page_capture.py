"""
Chromium page capture.

Big picture: once the crawler chooses a page, this module opens a fresh browser context,
records requests and cookie metadata before any interaction, and extracts public forms,
links, visible text and consent-banner buttons. Every browser connection uses the checking
proxy; the Playwright route applies the network guard again as a second layer.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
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

from adrian.scanner import net_guard
from adrian.scanner.evidence import (
    BannerEvidence,
    CookieRecord,
    FieldEvidence,
    FormEvidence,
    PageEvidence,
    RequestRecord,
    SiteEvidence,
)

VISIBLE_TEXT_LIMIT = 12_000
NETWORK_IDLE_CAP_MS = 3_000
WEBRTC_PROXY_ARGS = ["--force-webrtc-ip-handling-policy=disable_non_proxied_udp"]


@dataclass(frozen=True, slots=True)
class CaptureResult:
    """Captured site models plus whether the hard deadline stopped more page visits."""

    evidence: SiteEvidence
    partial: bool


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
    on_page: Callable[[PageEvidence, bytes], None] | None = None,
) -> CaptureResult:
    """Capture selected pages in one browser process, with a new context for each page."""
    pages: list[PageEvidence] = []
    partial = initially_partial
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True,
            proxy={"server": proxy_url, "bypass": "<-loopback>"},
            args=WEBRTC_PROXY_ARGS,
        )
        try:
            for url in urls:
                remaining_s = _remaining_seconds(deadline)
                if remaining_s <= 0:
                    partial = True
                    break
                timeout_ms = max(1, int(min(page_timeout_s, remaining_s) * 1000))
                page_evidence, screenshot = _capture_one_page(
                    browser,
                    origin,
                    url,
                    user_agent,
                    allow_private,
                    timeout_ms,
                )
                pages.append(page_evidence)
                if on_page is not None:
                    on_page(page_evidence, screenshot)
                if deadline is not None and time.monotonic() >= deadline and len(pages) < len(urls):
                    partial = True
                    break
        finally:
            browser.close()

    return CaptureResult(
        evidence=SiteEvidence(
            origin=origin,
            pages=pages,
            pages_found=pages_found,
            partial=partial,
        ),
        partial=partial,
    )


def _capture_one_page(
    browser: Browser,
    origin: str,
    url: str,
    user_agent: str,
    allow_private: bool,
    timeout_ms: int,
) -> tuple[PageEvidence, bytes]:
    """Open one no-cookie context, collect events, then extract facts without clicking."""
    context = browser.new_context(user_agent=user_agent, service_workers="block")
    page = context.new_page()
    request_records: list[RequestRecord] = []
    records_by_request_id: dict[int, RequestRecord] = {}

    def record_request(request: Request) -> None:
        """Record the request immediately; response details are filled in if they arrive."""
        record = RequestRecord(
            url=request.url,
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
    context.route(
        "**/*",
        lambda route: _guard_route(route, page, origin, allow_private),
    )

    response = _navigate(page, url, timeout_ms)
    _wait_for_network_idle(page, timeout_ms)
    status_code = response.status if response is not None else None
    title, visible_text, forms, footer_links, banner = _extract_page(page)
    cookies = [_cookie_record(cookie) for cookie in context.cookies()]
    try:
        screenshot = page.screenshot(full_page=True, type="png", timeout=timeout_ms)
    except PlaywrightError:
        screenshot = b""
    finally:
        context.close()

    return (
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
            banner=banner,
        ),
        screenshot,
    )


def _guard_route(route: Route, page: Page, origin: str, allow_private: bool) -> None:
    """Refuse blocked requests and off-origin main-frame redirects before Chromium sends them."""
    request = route.request
    try:
        net_guard.check_url(request.url, allow_private)
        if (
            request.is_navigation_request()
            and request.frame == page.main_frame
            and not _same_origin(request.url, origin)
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
    page: Page,
) -> tuple[str | None, str, list[FormEvidence], list[str], BannerEvidence]:
    """Read only public labels and default states; never inspect typed field values."""
    try:
        title = page.title()
        extracted = page.evaluate(
            """() => {
              const clean = (value) => (value || '').replace(/\\s+/g, ' ').trim();
              const fieldInfo = (element) => {
                const labels = element.labels ? Array.from(element.labels) : [];
                const parentLabel = element.closest('label');
                const inputType = element.getAttribute('type');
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
              const forms = Array.from(document.forms).map((form) => ({
                action: form.action || location.href,
                method: (form.method || 'get').toUpperCase(),
                fields: Array.from(form.querySelectorAll('input, select, textarea')).map(fieldInfo),
                notice_links: Array.from(form.querySelectorAll('a[href]')).map((link) => link.href),
              }));
              const footer_links = Array.from(document.querySelectorAll(
                'footer a[href], [role="contentinfo"] a[href]'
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
              const reject = /\\b(reject|decline|deny|necessary only|manage)\\b/i;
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
              return {
                visible_text: clean(document.body?.innerText).slice(0, 12000),
                forms,
                footer_links,
                banner,
              };
            }"""
        )
    except PlaywrightError:
        title = None
        extracted = {"visible_text": "", "forms": [], "footer_links": [], "banner": {}}
    forms = [
        FormEvidence(
            action=form["action"],
            method=form["method"],
            fields=[FieldEvidence.model_validate(field) for field in form["fields"]],
            notice_links=form["notice_links"],
        )
        for form in extracted["forms"]
    ]
    return (
        title,
        extracted["visible_text"][:VISIBLE_TEXT_LIMIT],
        forms,
        extracted["footer_links"],
        BannerEvidence.model_validate(extracted["banner"]),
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


def _same_origin(candidate: str, origin: str) -> bool:
    """Compare page and starting origins so a main-frame redirect cannot leave the site."""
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
        and candidate_parts.hostname.lower() == origin_parts.hostname.lower()
        and candidate_port == origin_port
    )


def _remaining_seconds(deadline: float | None) -> float:
    """Return the time left in the capture budget, or infinity when no deadline was set."""
    return float("inf") if deadline is None else deadline - time.monotonic()

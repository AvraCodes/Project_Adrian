"""
Polite, same-origin page discovery.

Big picture: the worker asks the crawler for a bounded list of useful pages before Chromium
captures them. Robots rules and every discovery request use the checking proxy, and links
outside the submitted site's origin are never added to the crawl.

Only pages that answered 2xx with HTML go into the plan, so redirects, PDFs and error pages
never take one of the scan's page slots. Every download is cut off at the scan deadline and
at a per-page wall clock, because a server that drips one byte a second never trips httpx's
per-read timeout.
"""

from __future__ import annotations

import heapq
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from html.parser import HTMLParser
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import httpx

from adrian.scanner.blocking import (
    RETRY_AFTER_DEFAULT_SECONDS,
    RETRY_AFTER_MAX_SECONDS,
    SLOWED_DOWN_DELAY_SECONDS,
    SlowDownTracker,
    parse_retry_after,
)
from adrian.scanner.sitemaps import MAX_SITEMAP_BYTES, find_legal_pages, sitemaps_in_robots

MAX_DISCOVERY_BYTES = 2 * 1024 * 1024
DEFAULT_POLITE_DELAY_SECONDS = 0.5
# RFC 9309: crawlers follow at least five redirects for robots.txt and may stop reading
# after 500 KiB.
ROBOTS_MAX_REDIRECTS = 5
ROBOTS_MAX_BYTES = 500 * 1024
# Redirects and broken links don't take page slots, so cap the total number of discovery
# requests separately to stay polite on sites full of redirects.
FETCHES_PER_PAGE_SLOT = 2
REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
# robots.txt may ask for a pause between requests ("Crawl-delay"). We honour it, but never
# more than this, so one site can't make a scan take ten minutes.
MAX_CRAWL_DELAY_SECONDS = 5.0
SITEMAP_MAX_REDIRECTS = 2
# Where privacy notices usually live (WordPress, Shopify, Shopify-style page builders). Tried
# only when no link or sitemap named a notice (M9 B5).
NOTICE_PROBE_PATHS = (
    "/privacy-policy",
    "/privacy",
    "/policies/privacy-policy",
    "/pages/privacy-policy",
)
PRIVACY_WORDS = re.compile(r"privacy|personal data", re.IGNORECASE)
# Query keys that name a different page (WordPress `?p=`/`?page_id=`, language versions for
# C13). Any other key (`?tab=`, `?sku_id=`, tracking tags) is the same page again (M9 B3).
PAGE_QUERY_KEYS = frozenset({"p", "page_id", "lang", "hl"})
# Script pages (and the home page, e.g. OpenCart's `/?route=`) use the query to pick a page.
WHOLE_QUERY_PAGES = re.compile(r"\.(php|aspx|jsp|cfm)$", re.IGNORECASE)
# Contact and legal pages may show a different form per query (outbox.vc's `/contact?tab=`).
QUERY_VARIANTS = 3
# At most this many captured pages share a "template bucket" (M9 B4), so 15 product pages
# can't crowd out the rest of the site.
PAGES_PER_BUCKET = 3
# Sections whose pages are near-identical and behind a login: ranked after every other page.
LAST_SECTIONS = frozenset({"account", "cart", "checkout", "login", "wishlist"})
LOCALE_SEGMENT = re.compile(r"^[a-z]{2}(?:[-_][a-z]{2})?$")


@dataclass(frozen=True, slots=True)
class CrawlPlan:
    """Pages to capture, how many unique crawlable URLs were found, and timeout state."""

    urls: tuple[str, ...]
    pages_found: int
    partial: bool = False
    # Set when robots.txt stopped us from visiting even the home page: "disallowed" when the
    # site asks crawlers to stay out, "unreachable" when robots.txt could not be read.
    robots_block: Literal["disallowed", "unreachable"] | None = None
    # Links we followed that answered with an error (4xx/5xx), as (url, status). They are
    # never captured, but a check needs to know, e.g. that the privacy notice link is broken.
    error_pages: tuple[tuple[str, int], ...] = ()
    # Pages that were too slow to answer within their own time limit while the scan still had
    # time left. They count as found but can't be checked; the report's note says so.
    slow_pages: tuple[str, ...] = ()
    # The pause robots.txt asked for between requests (0 when it asked for none). Page
    # capture uses it too, so the whole scan keeps the site's pace.
    crawl_delay_s: float = 0.0
    # True when the site's "slow down" (429) answers made discovery stop early.
    rate_limited: bool = False
    # True once the site has said "slow down" at all: capture then starts at the slower pace.
    slowed_down: bool = False
    # Sections (first path segments) skipped because they kept answering 429.
    skipped_sections: tuple[str, ...] = ()
    # True when the site's answers carry Shopify's headers. Shopify's own rate limit is not
    # something a merchant can change, so the report says so instead of giving WAF advice.
    shopify: bool = False
    # The robots.txt rules we followed, so links found later in the rendered pages are
    # filtered the same way (M9 B1).
    robots: tuple[RobotsRule, ...] = ()
    # Every URL discovery already met (pages, redirects, errors, files), so a link found
    # again in a rendered page isn't visited a second time.
    seen: frozenset[str] = frozenset()
    # How important each page in `urls` is (`_page_priority`, home = -1), in the same order.
    priorities: tuple[int, ...] = ()
    # True when a link, a sitemap or a probe named a privacy notice page.
    notice_found: bool = False


@dataclass(frozen=True, slots=True)
class RobotsRule:
    """One allow or disallow path pattern from the selected robots group."""

    allow: bool
    path: str


# Rule sets for "crawl nothing" (unreadable robots.txt) and "crawl anything" (no file).
DISALLOW_ALL = (RobotsRule(allow=False, path="/"),)
ALLOW_ALL: tuple[RobotsRule, ...] = ()


@dataclass(frozen=True, slots=True)
class _Document:
    """One discovery response, with at most a capped prefix of its body."""

    status: int
    content_type: str
    text: str
    location: str | None
    # The site's Retry-After header, read when it answers 429 ("slow down").
    retry_after: str | None = None
    # True when the answer carries Shopify's headers (x-shopid, powered-by: Shopify).
    shopify: bool = False
    # True when the body was cut off by the deadline or page clock, not by its natural end.
    timed_out: bool = False
    # The body as bytes, for files that aren't text (a `.gz` sitemap).
    raw: bytes = b""


class _LinkParser(HTMLParser):
    """Collect links and notice whether a discovered page contains a form."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self.has_forms = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Read only anchor destinations and a form-presence flag from the HTML."""
        attributes = dict(attrs)
        if tag.lower() == "form":
            self.has_forms = True
        if tag.lower() == "a" and attributes.get("href"):
            self.links.append((attributes["href"] or "", attributes.get("aria-label") or ""))


def crawl_site(
    origin: str,
    *,
    proxy_url: str,
    user_agent: str,
    max_pages: int,
    page_timeout_s: float,
    polite_delay_s: float = DEFAULT_POLITE_DELAY_SECONDS,
    deadline: float | None = None,
) -> CrawlPlan:
    """Find up to `max_pages` same-origin HTML pages without bypassing the proxy."""
    origin_root = origin.rstrip("/") + "/"
    client = httpx.Client(
        proxy=proxy_url,
        trust_env=False,
        follow_redirects=False,
        headers={"User-Agent": user_agent},
        timeout=httpx.Timeout(page_timeout_s),
    )
    with client:
        robots, robots_readable, crawl_delay_s, sitemap_sources = _fetch_robots(
            client, origin_root, user_agent, page_timeout_s, deadline
        )
        if not _robots_allows(robots, origin_root):
            reason = "disallowed" if robots_readable else "unreachable"
            timed_out = _deadline_passed(deadline)
            return CrawlPlan(urls=(), pages_found=0, partial=timed_out, robots_block=reason)
        pace_s = max(polite_delay_s, crawl_delay_s)
        # Legal pages listed only in a sitemap join the queue as starting points (M9 B2).
        seeds = _sitemap_seeds(
            client, origin_root, robots, sitemap_sources, page_timeout_s, pace_s, deadline
        )
        plan = _discover(
            client, origin_root, robots, max_pages, page_timeout_s, pace_s, deadline, seeds
        )
    # Still no privacy notice after links and sitemaps: try the usual addresses (M9 B5).
    if plan.urls and not plan.notice_found and not plan.rate_limited:
        with LinkChecker(
            origin_root,
            robots,
            proxy_url=proxy_url,
            user_agent=user_agent,
            page_timeout_s=page_timeout_s,
            deadline=deadline,
            body_must_match=PRIVACY_WORDS,
        ) as check_link:
            plan = _probe_notice(plan, origin_root, max_pages, check_link, pace_s, deadline)
    return replace(plan, crawl_delay_s=crawl_delay_s)


def _sitemap_seeds(
    client: httpx.Client,
    origin_root: str,
    robots: tuple[RobotsRule, ...],
    sources: list[str],
    timeout_s: float,
    pace_s: float,
    deadline: float | None,
) -> list[str]:
    """Legal, contact and grievance pages the site's sitemaps list (at most 8; M9 B2).

    Sitemaps come from robots.txt's `Sitemap:` lines, else `/sitemap.xml`. Each download
    goes through the checking proxy at the site's pace; a sitemap on another site, or one
    robots.txt disallows, is never fetched.
    """

    def fetch(url: str) -> bytes | None:
        # A fetch follows a few on-site redirects (Yoast: /sitemap.xml -> /sitemap_index.xml).
        for _hop in range(SITEMAP_MAX_REDIRECTS + 1):
            if (
                not _same_site(url, origin_root)
                or not _robots_allows(robots, url)
                or _deadline_passed(deadline)
            ):
                return None
            _pause(pace_s, deadline)
            try:
                document = _fetch_document(client, url, timeout_s, deadline, MAX_SITEMAP_BYTES)
            except httpx.HTTPError:
                return None
            if document.status not in REDIRECT_STATUSES:
                ok = 200 <= document.status < 300 and not document.timed_out
                return document.raw if ok else None
            url = _redirect_target(url, document.location) or ""
        return None

    def keep(url: str) -> bool:
        try:
            page = _without_fragment(url)
        except ValueError:
            return False
        return (
            _same_origin(page, origin_root)
            and _robots_allows(robots, page)
            and not NOT_A_PAGE.search(urlsplit(page).path)
            and _page_priority(page, "", False) <= 2
        )

    return find_legal_pages(sources or [urljoin(origin_root, "/sitemap.xml")], fetch, keep)


def _probe_notice(
    plan: CrawlPlan,
    origin_root: str,
    max_pages: int,
    check_link: Callable[[str], str | None],
    pace_s: float,
    deadline: float | None,
) -> CrawlPlan:
    """Try the usual privacy notice addresses when no link or sitemap named one (M9 B5).

    At most 4 addresses (each may redirect on the site). A "not found" is expected here, so
    it is never recorded as a broken link: C01 reports broken links only for links the site
    really has. A page found this way is captured right after the home page. It must
    mention privacy, so a single-page app answering every address with its home page
    doesn't pass for a notice.
    """
    for path in NOTICE_PROBE_PATHS:
        url = urljoin(origin_root, path.lstrip("/"))
        if url in plan.seen:
            continue
        _pause(pace_s, deadline)
        found = check_link(url)
        if found is None:
            continue
        if found in plan.urls:
            return plan
        index = 1 if plan.priorities[:1] == (-1,) else 0
        return replace(
            plan,
            urls=(*plan.urls[:index], found, *plan.urls[index:])[:max_pages],
            priorities=(*plan.priorities[:index], 0, *plan.priorities[index:])[:max_pages],
            pages_found=plan.pages_found + 1,
            seen=plan.seen | {url, found},
            notice_found=True,
        )
    return plan


def _pause(pace_s: float, deadline: float | None) -> None:
    """Wait the site's pace between requests, never past the scan deadline."""
    remaining_s = _remaining_timeout(pace_s, deadline)
    if remaining_s > 0:
        time.sleep(remaining_s)


def _discover(
    client: httpx.Client,
    origin_root: str,
    robots: tuple[RobotsRule, ...],
    max_pages: int,
    page_timeout_s: float,
    polite_delay_s: float,
    deadline: float | None,
    seeds: list[str] | tuple[str, ...] = (),
) -> CrawlPlan:
    """Walk same-origin links in priority order and keep only pages that answered with HTML."""
    # The home page is always checked first; later links are ordered by their likely use.
    queue: list[tuple[int, int, str]] = [(-1, 0, origin_root)]
    found = SeenPages()
    found.add(origin_root, -1)
    not_pages: set[str] = set()
    error_pages: list[tuple[str, int]] = []
    slow_pages: list[str] = []
    # Where each redirect came from, so an error at the end of a chain (/privacy -> /gone ->
    # 404) is also recorded against the links that pointed into it.
    redirected_from: dict[str, list[str]] = {}
    page_order = 0
    notice_found = False
    for seed in seeds:
        page_order += 1
        notice_found |= _enqueue(queue, found, origin_root, seed, "", False, page_order) == 0
    # Captured pages per template bucket (M9 B4).
    bucket_counts: dict[str, int] = {}
    html_pages: list[str] = []
    capture_priorities: dict[str, int] = {origin_root: 0}
    fetches_left = max_pages * FETCHES_PER_PAGE_SLOT
    partial = False
    rate_limited = False
    shopify = False
    slow_down = SlowDownTracker()
    while queue and len(html_pages) < max_pages and fetches_left > 0:
        if _deadline_passed(deadline):
            partial = True
            break
        _priority, _order, url = heapq.heappop(queue)
        if not _robots_allows(robots, url) or slow_down.is_skipped(url):
            continue
        # A full bucket: the page stays found, but isn't fetched or captured.
        bucket = _template_bucket(url) if _priority > 2 else None
        if bucket is not None and bucket_counts.get(bucket, 0) >= PAGES_PER_BUCKET:
            continue
        fetches_left -= 1
        try:
            document = _fetch_document(client, url, page_timeout_s, deadline, MAX_DISCOVERY_BYTES)
        except httpx.TimeoutException:
            # The page stopped answering part-way (e.g. headers, then nothing): slow, not
            # missing, unless the whole scan ran out of time.
            if _deadline_passed(deadline):
                partial = True
                not_pages.add(url)
            else:
                slow_pages.append(url)
            continue
        except httpx.HTTPError:
            not_pages.add(url)
            continue
        shopify = shopify or document.shopify

        # A slow page is cut off and not used. If the whole scan ran out of time, the plan is
        # incomplete; if only this page was slow, we note it and carry on with the others.
        if document.timed_out:
            if _deadline_passed(deadline):
                partial = True
                not_pages.add(url)
            else:
                slow_pages.append(url)
        elif document.status == 429:
            # The site said "slow down" (rule 9). The first time, wait as long as it asks,
            # put the page back and keep a slower pace; later, skip that section of the
            # site, or stop when an important page or a second section is refused.
            # Important = home, legal or contact page; a link's label can also mark it.
            important = is_important_page(url, origin_root) or _priority <= 2
            action = slow_down.on_rate_limited(url, important)
            if action == "stop":
                rate_limited = True
                break
            if action == "retry":
                polite_delay_s = max(polite_delay_s, SLOWED_DOWN_DELAY_SECONDS)
                _wait_before_retry(document.retry_after, deadline, polite_delay_s)
                heapq.heappush(queue, (_priority, _order, url))
                continue
            # Skipped for good: keep its status, so a check knows the page didn't open
            # (e.g. C01 must not pass a notice we never saw).
            not_pages.add(url)
            error_pages.append((url, 429))
        elif document.status in REDIRECT_STATUSES:
            # Follow on-site redirects as new candidates; `found` dedupes `/a` -> `/a/`.
            not_pages.add(url)
            destination = _redirect_target(url, document.location)
            if destination and _same_origin(destination, origin_root):
                redirected_from.setdefault(destination, []).append(url)
                page_order += 1
                _enqueue(queue, found, origin_root, destination, "", False, page_order, exact=True)
        elif 200 <= document.status < 300 and _is_html(document):
            html_pages.append(url)
            if bucket is not None:
                bucket_counts[bucket] = bucket_counts.get(bucket, 0) + 1
            parser = _LinkParser()
            parser.feed(document.text)
            capture_priorities[url] = _page_priority(url, "", parser.has_forms)
            for link, label in parser.links:
                page_order += 1
                notice_found |= (
                    _enqueue(
                        queue,
                        found,
                        origin_root,
                        urljoin(url, link),
                        f"{link} {label}",
                        parser.has_forms,
                        page_order,
                    )
                    == 0
                )
        else:
            # Errors and non-HTML files (PDFs, images) are never captured as pages. Errors
            # are remembered, so checks can report a broken link (e.g. to the notice).
            not_pages.add(url)
            if document.status >= 400:
                for broken in _redirect_sources(url, redirected_from):
                    error_pages.append((broken, document.status))
        if queue and polite_delay_s > 0:
            remaining_s = _remaining_timeout(polite_delay_s, deadline)
            if remaining_s > 0:
                time.sleep(remaining_s)
    partial = partial or (bool(queue) and _deadline_passed(deadline))

    # Legal and contact pages go first, but the home page always leads. The home page is
    # the starting address, or the page it redirected to (e.g. `licious.in` -> `www.`).
    capture_order = {url: index for index, url in enumerate(html_pages)}
    html_pages.sort(key=lambda url: (capture_priorities.get(url, 7), capture_order[url]))
    home = next(
        (url for url in html_pages if origin_root in _redirect_sources(url, redirected_from)),
        None,
    )
    if home is not None:
        html_pages.remove(home)
        html_pages.insert(0, home)
    crawlable_found = sum(_robots_allows(robots, url) for url in found.urls - not_pages)
    priorities = tuple(
        -1 if index == 0 and home is not None else capture_priorities.get(url, 7)
        for index, url in enumerate(html_pages)
    )
    return CrawlPlan(
        tuple(html_pages),
        crawlable_found,
        partial=partial,
        error_pages=tuple(error_pages),
        slow_pages=tuple(slow_pages),
        rate_limited=rate_limited,
        slowed_down=slow_down.waited,
        skipped_sections=tuple(sorted(slow_down.skipped_sections)),
        shopify=shopify,
        robots=robots,
        seen=frozenset(found.urls),
        priorities=priorities,
        notice_found=notice_found,
    )


# Links that are files, not pages: a browser would download them, not show them.
NOT_A_PAGE = re.compile(
    r"\.(pdf|jpe?g|png|gif|webp|svg|ico|zip|gz|mp4|mp3|webm|docx?|xlsx?|pptx?|csv|xml|json)$",
    re.IGNORECASE,
)


def page_key(url: str) -> tuple[str, str]:
    """(the page's identity, the rest of its query): one shared dedupe rule (M9 B3).

    The identity is the host without `www.`, the path without a trailing slash, and only
    the query keys that name a different page. `/contact?tab=a` and `/contact?tab=b` are
    one page; `/?page_id=2` and `/?page_id=3` are two; `/privacy?lang=hi` is its own page.
    """
    parts = urlsplit(url)
    host = parts.netloc.lower().removeprefix("www.")
    path = parts.path.rstrip("/") or "/"
    if path == "/" or WHOLE_QUERY_PAGES.search(path):
        return f"{host}{path}?{parts.query}", ""
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    kept = urlencode(sorted(pair for pair in pairs if pair[0].lower() in PAGE_QUERY_KEYS))
    rest = urlencode(sorted(pair for pair in pairs if pair[0].lower() not in PAGE_QUERY_KEYS))
    return f"{host}{path}?{kept}", rest


class SeenPages:
    """Every URL met in a scan, deduplicated by `page_key`; the first URL for a key wins."""

    def __init__(self) -> None:
        self.urls: set[str] = set()
        self._keys: set[tuple[str, str]] = set()
        self._variants: dict[str, set[str]] = {}

    def add(self, url: str, priority: int, *, exact: bool = False) -> bool:
        """Remember `url`; False when it (or the same page) was already met.

        `exact` only refuses the very same URL (redirect targets: `/a` -> `/a/`).
        """
        if url in self.urls:
            return False
        base, rest = page_key(url)
        variants = self._variants.setdefault(base, set())
        # A contact or legal page keeps up to 3 query versions, since each may hold its own
        # form; any other page is one page whatever its query says.
        key = (base, rest if rest and priority <= 2 else "")
        if key[1] and rest not in variants and len(variants) >= QUERY_VARIANTS:
            return False
        if key in self._keys and not exact:
            return False
        self._keys.add(key)
        if key[1]:
            variants.add(rest)
        self.urls.add(url)
        return True


def _path_segments(path: str) -> list[str]:
    """Lower-case path segments, without a leading locale (`/en/`, `/en-in/`)."""
    segments = [segment for segment in path.lower().split("/") if segment]
    if segments and LOCALE_SEGMENT.match(segments[0]):
        segments = segments[1:]
    return segments


def _template_bucket(url: str) -> str | None:
    """Pages likely built from one template: the first path segment (M9 B4).

    All single-segment `*.html` pages share one bucket. The home page has none.
    """
    segments = _path_segments(urlsplit(url).path)
    if not segments:
        return None
    if len(segments) == 1 and segments[0].endswith(".html"):
        return "*.html"
    return segments[0]


class CaptureQueue:
    """The pages capture visits, in order, growing with links found in rendered pages.

    Big picture (M9 B1): discovery reads raw HTML, so a site that builds its links with
    JavaScript (licious.in: 0 links in the HTML, 74 after render) looks like a one-page site.
    Capture sees the rendered page, so after each page it hands us that page's links. New
    same-site, robots-allowed links join the queue with the same importance ranking as in
    discovery, so a JS-only privacy link found on the home page is captured next. The total
    stays within `max_pages`.

    A new link is checked before the browser opens it (`check_link`, usually a
    `LinkChecker`): Chromium can't stop a redirect part-way, so a link that redirects to a
    page robots.txt disallows, or to an error or a file, is dropped here, never requested
    by the browser (rule 9). Discovery's own pages were already checked this way.

    Iterating yields the next URL to capture, most important first, home page first.
    """

    def __init__(
        self,
        plan: CrawlPlan,
        origin: str,
        max_pages: int,
        check_link: Callable[[str], str | None] | None = None,
    ) -> None:
        self._origin = origin.rstrip("/") + "/"
        self._robots = plan.robots
        self._max_pages = max_pages
        self._check_link = check_link
        self._seen = SeenPages()
        for url in sorted(plan.seen | set(plan.urls)):
            self._seen.add(url, _page_priority(url, "", False), exact=True)
        # Pages handed out per template bucket (M9 B4).
        self._buckets: dict[str, int] = {}
        self._heap: list[tuple[int, int, str]] = []
        self._order = 0
        self._handed_out = 0
        # How important each queued page is (`_page_priority`, link words included).
        self._priorities: dict[str, int] = {}
        # Links from rendered pages not yet checked by `check_link`.
        self._unchecked: set[str] = set()
        # Pages found so far: discovery's count plus new links from rendered pages.
        self.pages_found = plan.pages_found
        for index, url in enumerate(plan.urls):
            priority = plan.priorities[index] if index < len(plan.priorities) else 7
            self._push(priority, url)

    def __len__(self) -> int:
        """Pages still to visit (never more than the remaining page budget)."""
        return min(len(self._heap), self._max_pages - self._handed_out)

    def __iter__(self) -> CaptureQueue:
        return self

    def __next__(self) -> str:
        while self._heap and self._handed_out < self._max_pages:
            priority, _order, url = heapq.heappop(self._heap)
            # A full template bucket: the page stays found but isn't captured (M9 B4).
            bucket = _template_bucket(url) if priority > 2 else None
            if bucket is not None and self._buckets.get(bucket, 0) >= PAGES_PER_BUCKET:
                continue
            if url in self._unchecked and self._check_link is not None:
                self._unchecked.discard(url)
                checked = self._check_link(url)
                # Not a page we may visit (disallowed, error, file, another site): it no
                # longer counts as found. A redirect to a page we already know is a repeat.
                if checked is None or (checked != url and checked in self._seen.urls):
                    self.pages_found -= 1
                    continue
                if checked != url:
                    self._seen.add(checked, priority, exact=True)
                    self._priorities[checked] = self._priorities[url]
                    url = checked
            self._handed_out += 1
            if bucket is not None:
                self._buckets[bucket] = self._buckets.get(bucket, 0) + 1
            return url
        raise StopIteration

    def is_important(self, url: str) -> bool:
        """Home, legal, contact or grievance page, judged by its address or its link's words.

        Capture asks this when a site says "slow down": refusing an important page ends the
        scan (scanner/blocking.SlowDownTracker)."""
        return is_important_page(url, self._origin) or self._priorities.get(url, 7) <= 2

    def is_notice(self, url: str) -> bool:
        """True when the page was ranked as a privacy notice (priority 0), by address or link
        words. Capture then keeps more of its text, so late sections are read (M9 E4)."""
        return self._priorities.get(url) == 0

    def add_links(self, links: list[tuple[str, str]]) -> None:
        """Queue new same-site page links (href, link text) found in a rendered page."""
        for href, label in links:
            try:
                url = _without_fragment(href)
            except ValueError:
                continue  # A malformed link (e.g. `https://[`) can't be a page on this site.
            if (
                not _same_origin(url, self._origin)
                or not _robots_allows(self._robots, url)
                or NOT_A_PAGE.search(urlsplit(url).path)
            ):
                continue
            priority = _page_priority(url, label, False)
            if not self._seen.add(url, priority):
                continue
            self._unchecked.add(url)
            self.pages_found += 1
            self._push(priority, url)

    def _push(self, priority: int, url: str) -> None:
        self._order += 1
        self._priorities[url] = priority
        heapq.heappush(self._heap, (priority, self._order, url))


class LinkChecker:
    """Checks a link from a rendered page before the browser opens it.

    Asks the site for the page through the checking proxy and reads only the answer's
    headers (no body). On-site redirects are followed one hop at a time, each hop checked
    against robots.txt before it is requested, as discovery does. Returns the final URL
    when it is an HTML page that answered 2xx, else None.
    """

    def __init__(
        self,
        origin: str,
        robots: tuple[RobotsRule, ...],
        *,
        proxy_url: str,
        user_agent: str,
        page_timeout_s: float,
        deadline: float | None = None,
        body_must_match: re.Pattern[str] | None = None,
    ) -> None:
        self._origin = origin.rstrip("/") + "/"
        self._robots = robots
        # When set, the page's HTML is read too and must contain this (notice probes, B5).
        self._body_must_match = body_must_match
        self._page_timeout_s = page_timeout_s
        self._deadline = deadline
        self._client = httpx.Client(
            proxy=proxy_url,
            trust_env=False,
            follow_redirects=False,
            headers={"User-Agent": user_agent},
            timeout=httpx.Timeout(page_timeout_s),
        )

    def __enter__(self) -> LinkChecker:
        return self

    def __exit__(self, *_exc: object) -> None:
        self._client.close()

    def __call__(self, url: str) -> str | None:
        try:
            return self._check(url)
        except ValueError:
            return None  # A redirect to an address that can't be parsed.

    def _check(self, url: str) -> str | None:
        for _hop in range(ROBOTS_MAX_REDIRECTS + 1):
            if (
                not _same_origin(url, self._origin)
                or not _robots_allows(self._robots, url)
                or _deadline_passed(self._deadline)
            ):
                return None
            try:
                # 0 bytes: only the status line and headers are read.
                max_bytes = MAX_DISCOVERY_BYTES if self._body_must_match else 0
                document = _fetch_document(
                    self._client, url, self._page_timeout_s, self._deadline, max_bytes
                )
            except httpx.HTTPError:
                return None
            if document.status in REDIRECT_STATUSES:
                destination = _redirect_target(url, document.location)
                if destination is None:
                    return None
                url = _without_fragment(destination)
                continue
            if 200 <= document.status < 300 and _is_html(document):
                if self._body_must_match and not self._body_must_match.search(document.text):
                    return None
                return url
            return None
        return None


def _fetch_robots(
    client: httpx.Client,
    origin_root: str,
    user_agent: str,
    timeout_s: float,
    deadline: float | None,
) -> tuple[tuple[RobotsRule, ...], bool, float, list[str]]:
    """Read robots.txt before pages: (rules, readable, crawl delay in s, `Sitemap:` lines).

    Follows RFC 9309: up to five same-site redirects; a missing file, a 4xx, or too many
    redirects allow crawling; a server error or network failure disallows everything.
    """
    robots_url = urljoin(origin_root, "/robots.txt")
    for _redirect in range(ROBOTS_MAX_REDIRECTS + 1):
        try:
            document = _fetch_document(client, robots_url, timeout_s, deadline, ROBOTS_MAX_BYTES)
        except httpx.HTTPError:
            return DISALLOW_ALL, False, 0.0, []
        if document.timed_out:
            return DISALLOW_ALL, False, 0.0, []
        if document.status in REDIRECT_STATUSES:
            destination = _redirect_target(robots_url, document.location)
            # A redirect to another site is treated like a missing robots.txt.
            if not destination or not _same_site(destination, origin_root):
                return ALLOW_ALL, True, 0.0, []
            robots_url = destination
            continue
        if 400 <= document.status < 500:
            return ALLOW_ALL, True, 0.0, []
        if not 200 <= document.status < 300:
            return DISALLOW_ALL, False, 0.0, []
        rules = _parse_robots(document.text, user_agent)
        crawl_delay_s = _parse_crawl_delay(document.text, user_agent)
        return rules, True, crawl_delay_s, sitemaps_in_robots(document.text)
    # Too many redirects: RFC 9309 says to treat the file as unavailable, which allows all.
    return ALLOW_ALL, True, 0.0, []


def _parse_robots(text: str, user_agent: str) -> tuple[RobotsRule, ...]:
    """Select the most specific matching user-agent groups, or use the wildcard group."""
    groups: list[tuple[list[str], list[RobotsRule]]] = []
    agents: list[str] = []
    rules: list[RobotsRule] = []
    for raw_line in text.splitlines():
        line = raw_line.split("#", maxsplit=1)[0].strip()
        if not line or ":" not in line:
            continue
        name, value = (part.strip() for part in line.split(":", maxsplit=1))
        name = name.lower()
        if name == "user-agent":
            if rules:
                groups.append((agents, rules))
                agents, rules = [], []
            agents.append(value.lower())
        elif name in {"allow", "disallow"} and agents and value:
            rules.append(RobotsRule(allow=name == "allow", path=value))
    if agents:
        groups.append((agents, rules))

    agent_name = user_agent.split("/", maxsplit=1)[0].lower()
    specific = [group_rules for group_agents, group_rules in groups if agent_name in group_agents]
    wildcard = [group_rules for group_agents, group_rules in groups if "*" in group_agents]
    selected = specific or wildcard
    return tuple(rule for group_rules in selected for rule in group_rules)


def _parse_crawl_delay(text: str, user_agent: str) -> float:
    """The Crawl-delay for our user agent's group (else `*`), capped; 0 when none is set.

    Crawl-delay is not part of RFC 9309, but many sites use it to ask for a slower pace,
    and honouring it is part of being polite (CLAUDE.md rule 9).
    """
    agent_name = user_agent.split("/", maxsplit=1)[0].lower()
    delays: dict[str, float] = {}
    group_agents: list[str] = []
    last_was_agent = False
    for raw_line in text.splitlines():
        line = raw_line.split("#", maxsplit=1)[0].strip()
        if ":" not in line:
            continue
        name, value = (part.strip() for part in line.split(":", maxsplit=1))
        name = name.lower()
        # Consecutive User-agent lines share one group; any other line ends the list.
        if name == "user-agent":
            group_agents = [*group_agents, value.lower()] if last_was_agent else [value.lower()]
            last_was_agent = True
            continue
        last_was_agent = False
        if name == "crawl-delay":
            try:
                seconds = float(value)
            except ValueError:
                continue
            for agent in group_agents:
                delays[agent] = seconds
    chosen = delays.get(agent_name, delays.get("*", 0.0))
    return min(max(chosen, 0.0), MAX_CRAWL_DELAY_SECONDS)


def _robots_allows(rules: tuple[RobotsRule, ...], url: str) -> bool:
    """Apply the longest matching allow/disallow rule to the URL path and query."""
    parts = urlsplit(url)
    target = parts.path or "/"
    if parts.query:
        target = f"{target}?{parts.query}"
    matches = [rule for rule in rules if _robots_pattern_matches(rule.path, target)]
    if not matches:
        return True
    most_specific = max(matches, key=lambda rule: len(rule.path))
    return most_specific.allow


def _robots_pattern_matches(pattern: str, target: str) -> bool:
    """Match robots wildcards and optional end markers without treating text as regex."""
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    expression = re.escape(body).replace(r"\*", ".*")
    return re.match(f"^{expression}{'$' if anchored else ''}", target) is not None


def _fetch_document(
    client: httpx.Client,
    url: str,
    page_timeout_s: float,
    deadline: float | None,
    max_bytes: int,
) -> _Document:
    """Stream at most `max_bytes` through the proxy, stopping at the page or scan clock."""
    # httpx's timeout is per read, so a byte-a-second server would never trip it; we also
    # check our own wall clock after every chunk.
    stop_at = time.monotonic() + _remaining_timeout(page_timeout_s, deadline)
    if stop_at <= time.monotonic():
        return _Document(status=0, content_type="", text="", location=None, timed_out=True)
    client.timeout = httpx.Timeout(max(0.001, stop_at - time.monotonic()))
    with client.stream("GET", url) as response:
        body = bytearray()
        timed_out = False
        # max_bytes=0 reads only the status line and headers (LinkChecker).
        for chunk in response.iter_bytes() if max_bytes > 0 else ():
            body.extend(chunk)
            if len(body) >= max_bytes:
                del body[max_bytes:]
                break
            if time.monotonic() >= stop_at:
                timed_out = True
                break
        encoding = response.encoding or "utf-8"
        return _Document(
            status=response.status_code,
            content_type=response.headers.get("content-type", ""),
            text=body.decode(encoding, errors="replace"),
            raw=bytes(body),
            location=response.headers.get("location"),
            retry_after=response.headers.get("retry-after"),
            shopify="x-shopid" in response.headers
            or "shopify" in response.headers.get("powered-by", "").lower(),
            timed_out=timed_out,
        )


def _is_html(document: _Document) -> bool:
    """Trust the Content-Type when there is one; only sniff the body when it is missing."""
    content_type = document.content_type.lower()
    if content_type:
        return "text/html" in content_type or "application/xhtml+xml" in content_type
    return "<html" in document.text[:512].lower()


def _redirect_sources(url: str, redirected_from: dict[str, list[str]]) -> list[str]:
    """`url` plus every URL whose redirects led to it (a chain is at most a few hops)."""
    found, todo = [url], [url]
    while todo:
        for source in redirected_from.get(todo.pop(), []):
            if source not in found:
                found.append(source)
                todo.append(source)
    return found


def _redirect_target(url: str, location: str | None) -> str | None:
    """Resolve a redirect target; the caller rejects it if it leaves the starting origin.

    `Location: https://www.licious.in:443/` names the default port; we drop it so the page
    is stored and shown as `https://www.licious.in/` (QA B17).
    """
    return _without_default_port(urljoin(url, location)) if location else None


def _enqueue(
    queue: list[tuple[int, int, str]],
    found: SeenPages,
    origin: str,
    candidate: str,
    label: str,
    source_has_form: bool,
    order: int,
    *,
    exact: bool = False,
) -> int | None:
    """Add a new same-origin HTTP URL, privacy and contact pages ahead of others.

    Returns its priority (0 = privacy notice), or None when it was not added. `exact` is
    for redirect targets: `/a` -> `/a/` is the same page by `page_key` but must be followed.
    """
    cleaned = _without_fragment(candidate)
    if not _same_origin(cleaned, origin):
        return None
    priority = _page_priority(cleaned, label, source_has_form)
    if not found.add(cleaned, priority, exact=exact):
        return None
    heapq.heappush(queue, (priority, order, cleaned))
    return priority


def is_important_page(url: str, origin: str) -> bool:
    """The home page and legal, contact or grievance pages: a refusal there ends the scan."""
    return _without_fragment(url).rstrip("/") == origin.rstrip("/") or (
        _page_priority(url, "", False) <= 2
    )


def _page_priority(url: str, label: str, source_has_form: bool) -> int:
    """Rank likely legal and conversion pages before general product or content pages."""
    # Only the path, query and link text count: a host like legalkart.com or supportsmall.in
    # must not make every page look like a legal or contact page.
    parts = urlsplit(url)
    segments = _path_segments(parts.path)
    if segments and segments[0] in LAST_SECTIONS:
        return 7  # Account, cart and login pages: after everything else (M9 B4).
    text = f"{parts.path} {parts.query} {label}".lower()
    for priority, tokens in enumerate(
        (
            ("privacy", "data-protection", "notice"),
            ("terms", "conditions", "legal"),
            ("contact", "grievance", "support"),
            ("signup", "sign-up", "register", "join", "account"),
            ("checkout", "payment", "cart", "order"),
        )
    ):
        if any(token in text for token in tokens):
            return priority
    return 5 if source_has_form or "form" in text else 6


def _same_origin(candidate: str, origin: str) -> bool:
    """Compare scheme, hostname and effective port; paths do not affect origin.

    A leading `www.` is ignored on both sides. A site's identity drops it (ARCHITECTURE §5),
    so a scan of `licious.in` starts at `https://licious.in/` and must be allowed to follow
    the site's own redirect to `https://www.licious.in/`. Page capture already treats the
    two the same way (`page_capture._same_site`).
    """
    try:
        candidate_parts = urlsplit(candidate)
        origin_parts = urlsplit(origin)
        candidate_port = candidate_parts.port or (443 if candidate_parts.scheme == "https" else 80)
        origin_port = origin_parts.port or (443 if origin_parts.scheme == "https" else 80)
    except ValueError:
        return False
    if candidate_parts.scheme.lower() not in {"http", "https"}:
        return False
    if candidate_parts.hostname is None or origin_parts.hostname is None:
        return False
    return (
        candidate_parts.scheme.lower() == origin_parts.scheme.lower()
        and _without_www(candidate_parts.hostname) == _without_www(origin_parts.hostname)
        and candidate_port == origin_port
    )


def _without_www(hostname: str) -> str:
    """Lower-case host name with one leading `www.` removed."""
    return hostname.lower().removeprefix("www.")


def _without_fragment(url: str) -> str:
    """Fragments never reach the web server, so remove them for deduplication.

    A default port (`:443` for https, `:80` for http) is dropped too, so `/a` and `:443/a`
    are one page and stored URLs look like the ones a visitor sees.
    """
    parts = urlsplit(_without_default_port(url))
    return urlunsplit((parts.scheme, parts.netloc, parts.path or "/", parts.query, ""))


def _without_default_port(url: str) -> str:
    """`https://host:443/a` becomes `https://host/a`; any other port is kept."""
    parts = urlsplit(url)
    try:
        port = parts.port
    except ValueError:
        # Not a number: leave it alone, and the origin check refuses it later.
        return url
    default_port = {"https": 443, "http": 80}.get(parts.scheme.lower())
    if port is None or port != default_port:
        return url
    netloc = parts.netloc.rsplit(":", 1)[0]
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))


def _wait_before_retry(
    retry_after: str | None, deadline: float | None, floor_s: float = 0.0
) -> None:
    """Sleep for the site's Retry-After (or a default), capped, never past the deadline.

    Never shorter than our own pace (`floor_s`, which includes robots.txt's Crawl-delay):
    "Retry-After: 0" from a site that asked for 5 seconds between visits still gets 5.
    """
    wanted_s = parse_retry_after(retry_after)
    wanted_s = RETRY_AFTER_DEFAULT_SECONDS if wanted_s is None else max(wanted_s, floor_s)
    time.sleep(max(0.0, _remaining_timeout(min(wanted_s, RETRY_AFTER_MAX_SECONDS), deadline)))


def _remaining_timeout(maximum_s: float, deadline: float | None) -> float:
    """Never begin another network step with more time than the scan has left."""
    if deadline is None:
        return maximum_s
    return min(maximum_s, deadline - time.monotonic())


def _same_site(candidate: str, origin: str) -> bool:
    """Same host (ignoring one leading `www.`) over http or https; used for robots redirects."""
    try:
        candidate_host = (urlsplit(candidate).hostname or "").lower()
        origin_host = (urlsplit(origin).hostname or "").lower()
        scheme = urlsplit(candidate).scheme.lower()
    except ValueError:
        return False
    if scheme not in {"http", "https"} or not candidate_host:
        return False
    return candidate_host.removeprefix("www.") == origin_host.removeprefix("www.")


def _deadline_passed(deadline: float | None) -> bool:
    """True once the scan's hard deadline has passed."""
    return deadline is not None and time.monotonic() >= deadline

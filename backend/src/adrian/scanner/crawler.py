"""
Polite, same-origin page discovery.

Big picture: the worker asks the crawler for a bounded list of useful pages before Chromium
captures them. Robots rules and every discovery request use the checking proxy, and links
outside the submitted site's origin are never added to the crawl.
"""

from __future__ import annotations

import heapq
import re
import time
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx

MAX_DISCOVERY_BYTES = 2 * 1024 * 1024
DEFAULT_POLITE_DELAY_SECONDS = 0.5


@dataclass(frozen=True, slots=True)
class CrawlPlan:
    """Pages to capture, how many unique crawlable URLs were found, and timeout state."""

    urls: tuple[str, ...]
    pages_found: int
    partial: bool = False


@dataclass(frozen=True, slots=True)
class RobotsRule:
    """One allow or disallow path pattern from the selected robots group."""

    allow: bool
    path: str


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
        robots = _fetch_robots(client, origin_root, user_agent, page_timeout_s, deadline)
        if not _robots_allows(robots, origin_root):
            return CrawlPlan(urls=(), pages_found=0)

        # The home page is always checked first; later links are ordered by their likely use.
        queue: list[tuple[int, int, str]] = []
        found: set[str] = set()
        page_order = 0
        _enqueue(queue, found, origin_root, origin_root, "home", False, page_order)
        visited: list[str] = []
        capture_priorities: dict[str, int] = {origin_root: 0}
        while queue and len(visited) < max_pages:
            if deadline is not None and time.monotonic() >= deadline:
                return CrawlPlan(tuple(visited), len(found), partial=True)
            _priority, _order, url = heapq.heappop(queue)
            if not _robots_allows(robots, url):
                continue
            timeout_s = _remaining_timeout(page_timeout_s, deadline)
            if timeout_s <= 0:
                return CrawlPlan(tuple(visited), len(found), partial=True)
            visited.append(url)
            try:
                status, content_type, document, location = _fetch_document(client, url, timeout_s)
            except httpx.HTTPError:
                continue

            if status in {301, 302, 303, 307, 308}:
                destination = _redirect_target(url, location)
                if destination and _same_origin(destination, origin_root):
                    page_order += 1
                    _enqueue(queue, found, origin_root, destination, "", False, page_order)
            elif "html" in content_type.lower() or "<html" in document[:512].lower():
                parser = _LinkParser()
                parser.feed(document)
                capture_priorities[url] = _page_priority(url, "", parser.has_forms)
                for link, label in parser.links:
                    candidate = urljoin(url, link)
                    page_order += 1
                    _enqueue(
                        queue,
                        found,
                        origin_root,
                        candidate,
                        f"{link} {label}",
                        parser.has_forms,
                        page_order,
                    )
            if queue and polite_delay_s > 0:
                remaining_s = _remaining_timeout(polite_delay_s, deadline)
                if remaining_s > 0:
                    time.sleep(remaining_s)
        timed_out = bool(queue) and deadline is not None and time.monotonic() >= deadline
        capture_order = {url: index for index, url in enumerate(visited)}
        visited.sort(key=lambda url: (capture_priorities.get(url, 7), capture_order[url]))
        if origin_root in visited:
            visited.remove(origin_root)
            visited.insert(0, origin_root)
        crawlable_found = sum(_robots_allows(robots, url) for url in found)
        return CrawlPlan(tuple(visited), crawlable_found, partial=timed_out)


def _fetch_robots(
    client: httpx.Client,
    origin_root: str,
    user_agent: str,
    timeout_s: float,
    deadline: float | None,
) -> tuple[RobotsRule, ...]:
    """Read robots.txt before pages; a missing file allows crawling, server errors fail closed."""
    robots_url = urljoin(origin_root, "/robots.txt")
    timeout_s = _remaining_timeout(timeout_s, deadline)
    if timeout_s <= 0:
        return (RobotsRule(allow=False, path="/"),)
    client.timeout = httpx.Timeout(timeout_s)
    try:
        response = client.get(robots_url)
    except httpx.HTTPError:
        return (RobotsRule(allow=False, path="/"),)
    if response.status_code == 404 or 400 <= response.status_code < 500:
        return ()
    if not response.is_success:
        return (RobotsRule(allow=False, path="/"),)
    return _parse_robots(response.text, user_agent)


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
    client: httpx.Client, url: str, timeout_s: float
) -> tuple[int, str, str, str | None]:
    """Read at most a small HTML prefix through the proxy for links and form hints."""
    client.timeout = httpx.Timeout(timeout_s)
    with client.stream("GET", url) as response:
        body = bytearray()
        for chunk in response.iter_bytes():
            body.extend(chunk)
            if len(body) >= MAX_DISCOVERY_BYTES:
                break
        encoding = response.encoding or "utf-8"
        document = body.decode(encoding, errors="replace")
        return (
            response.status_code,
            response.headers.get("content-type", ""),
            document,
            response.headers.get("location"),
        )


def _redirect_target(url: str, location: str | None) -> str | None:
    """Resolve a redirect target; the caller rejects it if it leaves the starting origin."""
    return urljoin(url, location) if location else None


def _enqueue(
    queue: list[tuple[int, int, str]],
    found: set[str],
    origin: str,
    candidate: str,
    label: str,
    source_has_form: bool,
    order: int,
) -> None:
    """Add a unique same-origin HTTP URL with privacy and contact pages ahead of others."""
    cleaned = _without_fragment(candidate)
    if not _same_origin(cleaned, origin) or cleaned in found:
        return
    found.add(cleaned)
    heapq.heappush(queue, (_page_priority(cleaned, label, source_has_form), order, cleaned))


def _page_priority(url: str, label: str, source_has_form: bool) -> int:
    """Rank likely legal and conversion pages before general product or content pages."""
    text = f"{url} {label}".lower()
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
    """Compare scheme, hostname and effective port; paths do not affect origin."""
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
        and candidate_parts.hostname.lower() == origin_parts.hostname.lower()
        and candidate_port == origin_port
    )


def _without_fragment(url: str) -> str:
    """Fragments never reach the web server, so remove them for deduplication."""
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path or "/", parts.query, ""))


def _remaining_timeout(maximum_s: float, deadline: float | None) -> float:
    """Never begin another network step with more time than the scan has left."""
    if deadline is None:
        return maximum_s
    return min(maximum_s, deadline - time.monotonic())

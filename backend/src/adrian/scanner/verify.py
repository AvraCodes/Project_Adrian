"""
Site-ownership verification: does this person control the site they want monitored?

Big picture: anyone can run a one-off scan, but scheduled re-scans (monitoring) only run
for sites whose owner proved control (CLAUDE.md rule 9, ADR-0014). Each monitor gets a
random token. The owner proves control in one of two ways:
1. a meta tag on the home page: <meta name="adrian-verification" content="TOKEN">;
2. a DNS TXT record on the domain: adrian-verification=TOKEN.

The meta-tag check makes one GET of the home page through the network guard and the same
pinned, deadline-bound transport as the API's redirect check (ADR-0010, ADR-0019): no
redirects followed, 10 seconds in total, at most 1 MB read. The DNS check asks the system's
resolvers for TXT records (it contacts DNS servers, never the site).

Input:  the site's origin, the monitor's token
Output: Verification (how it was verified, or a plain reason it wasn't)
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Literal

import dns.exception
import dns.resolver
import httpx

from adrian.scanner.net_guard import InvalidUrlError
from adrian.scanner.pinned_transport import PinnedBackend, build_transport
from adrian.scanner.urls import _check_and_pin

META_NAME = "adrian-verification"
TXT_PREFIX = "adrian-verification="
TOTAL_TIMEOUT_SECONDS = 10.0
MAX_HTML_BYTES = 1_000_000
DNS_TIMEOUT_SECONDS = 5.0


@dataclass(frozen=True)
class Verification:
    method: Literal["meta_tag", "dns_txt"] | None  # None = not verified
    detail: str  # plain words for the owner


class _MetaFinder(HTMLParser):
    """Collects the content of every <meta name="adrian-verification"> tag."""

    def __init__(self) -> None:
        super().__init__()
        self.tokens: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "meta":
            return
        values = {name.lower(): (value or "") for name, value in attrs}
        if values.get("name", "").lower() == META_NAME:
            self.tokens.append(values.get("content", "").strip())


def has_meta_tag(html: str, token: str) -> bool:
    """True when the HTML carries our verification meta tag with exactly this token."""
    finder = _MetaFinder()
    finder.feed(html)
    return token in finder.tokens


def fetch_home_html(
    origin: str,
    allow_private: bool,
    user_agent: str,
    transport: httpx.BaseTransport | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> str | None:
    """The home page's HTML (first MAX_HTML_BYTES), or None if it didn't answer 200."""
    url = origin.rstrip("/") + "/"
    deadline = clock() + TOTAL_TIMEOUT_SECONDS
    backend = PinnedBackend(deadline=deadline, clock=clock)
    try:
        _check_and_pin(url, allow_private, backend)
    except (InvalidUrlError, ValueError):
        return None
    with httpx.Client(
        transport=transport or build_transport(backend),
        follow_redirects=False,  # the origin is already canonical; never follow unchecked
        headers={"User-Agent": user_agent},
        timeout=TOTAL_TIMEOUT_SECONDS,
        trust_env=False,
    ) as client:
        try:
            with client.stream("GET", url) as response:
                if response.status_code != 200:
                    return None
                body = b""
                for chunk in response.iter_bytes():
                    body += chunk
                    if len(body) >= MAX_HTML_BYTES:
                        break
                return body[:MAX_HTML_BYTES].decode(response.encoding or "utf-8", "replace")
        except httpx.HTTPError:
            return None


def has_dns_txt(host: str, token: str, resolver: dns.resolver.Resolver | None = None) -> bool:
    """True when the domain has a TXT record `adrian-verification=TOKEN`."""
    resolver = resolver or dns.resolver.Resolver()
    resolver.lifetime = DNS_TIMEOUT_SECONDS
    try:
        answer = resolver.resolve(host, "TXT")
    except (dns.exception.DNSException, ValueError):
        return False
    wanted = f"{TXT_PREFIX}{token}"
    for record in answer:
        text = b"".join(record.strings).decode("utf-8", "replace").strip()
        if text == wanted:
            return True
    return False


def verify_site(
    origin: str,
    token: str,
    allow_private: bool,
    user_agent: str,
    fetch: Callable[..., str | None] = fetch_home_html,
    txt: Callable[[str, str], bool] = has_dns_txt,
) -> Verification:
    """Check the meta tag first, then DNS; say plainly what was found."""
    html = fetch(origin, allow_private=allow_private, user_agent=user_agent)
    if html is not None and has_meta_tag(html, token):
        return Verification("meta_tag", "Found the verification tag on your home page.")
    host = httpx.URL(origin).host.removeprefix("www.")
    if txt(host, token):
        return Verification("dns_txt", "Found the verification record in your DNS.")
    page_note = (
        "We couldn't load your home page"
        if html is None
        else "Your home page doesn't have the tag yet"
    )
    return Verification(
        None,
        f"{page_note}, and there's no matching DNS record. Add one of them (DNS changes can "
        "take a while to show), then try again.",
    )

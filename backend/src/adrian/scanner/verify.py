"""
Site-ownership verification: does this person control the site they want monitored?

Big picture: anyone can run a one-off scan, but scheduled re-scans (monitoring) only run
for sites whose owner proved control (CLAUDE.md rule 9, ADR-0014). Each monitor gets a
random token. The owner proves control in one of two ways:
1. a meta tag on the home page: <meta name="adrian-verification" content="TOKEN">;
2. a DNS TXT record on the domain: adrian-verification=TOKEN.

The meta-tag check GETs the home page through the network guard and the same pinned,
deadline-bound transport as the API's redirect check (ADR-0010, ADR-0019): 10 seconds in
total, at most 1 MB read. We store a site without "www.", so a site that lives at www (or
moves http to https) answers with a redirect; we follow up to two redirects, but only within
the same site, and the guard checks every hop. A compressed page is unpacked with a hard
size cap, so a tiny "zip bomb" can't fill our memory. The DNS check asks the system's
resolvers for TXT records (it contacts DNS servers, never the site).

Input:  the site's origin, the monitor's token
Output: Verification (how it was verified, or a plain reason it wasn't)
"""

import time
import zlib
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
MAX_SAME_SITE_REDIRECTS = 2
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


def _same_site(origin: str, url: str) -> bool:
    """True when `url` is on the same site as `origin` (www. or not, http or https)."""
    target = httpx.URL(url)
    return target.scheme in ("http", "https") and target.host.removeprefix("www.") == httpx.URL(
        origin
    ).host.removeprefix("www.")


def _read_capped(response: httpx.Response) -> bytes | None:
    """The body, unpacked if gzip/deflate, never more than MAX_HTML_BYTES in memory.

    We read the raw bytes ourselves instead of letting httpx unpack them, because httpx
    unpacks a whole chunk before we could check its size. Other encodings (br, zstd) are
    rare for home pages when we ask for none; we give up on them (DNS still works).
    """
    encoding = response.headers.get("content-encoding", "identity").strip().lower()
    if encoding not in ("", "identity", "gzip", "x-gzip", "deflate"):
        return None
    # wbits=47 accepts both gzip and zlib headers.
    unpacker = None if encoding in ("", "identity") else zlib.decompressobj(wbits=47)
    body, raw_read = b"", 0
    try:
        for chunk in response.iter_raw():
            raw_read += len(chunk)
            if unpacker is not None:
                chunk = unpacker.decompress(chunk, MAX_HTML_BYTES - len(body))
            body += chunk
            if len(body) >= MAX_HTML_BYTES or raw_read >= MAX_HTML_BYTES:
                break
    except zlib.error:
        return None
    return body[:MAX_HTML_BYTES]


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
        follow_redirects=False,  # we follow same-site redirects ourselves, each one checked
        headers={"User-Agent": user_agent, "Accept-Encoding": "identity"},
        timeout=TOTAL_TIMEOUT_SECONDS,
        trust_env=False,
    ) as client:
        for _hop in range(MAX_SAME_SITE_REDIRECTS + 1):
            try:
                with client.stream("GET", url) as response:
                    location = response.headers.get("location")
                    if not (response.is_redirect and location):
                        if response.status_code != 200:
                            return None
                        body = _read_capped(response)
                        if body is None:
                            return None
                        return body.decode(response.encoding or "utf-8", "replace")
                next_url = str(httpx.URL(url).join(location))
            except (httpx.HTTPError, httpx.InvalidURL):
                return None
            # Only follow a redirect that stays on this site, and check it like any URL.
            if not _same_site(origin, next_url):
                return None
            try:
                _check_and_pin(next_url, allow_private, backend)
            except (InvalidUrlError, ValueError):
                return None
            url = next_url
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

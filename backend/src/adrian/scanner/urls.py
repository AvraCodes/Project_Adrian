"""
URL handling: tidy what the user typed and work out a site's canonical origin.

Big picture: step 1 of a scan (ARCHITECTURE §5). The user pastes something like
"Example.com" or "http://www.example.com/about". We turn it into a proper URL, check it with
the network guard, then follow the site's redirects ourselves (one hop at a time, checking
each new address BEFORE we contact it) to find the site's real home, e.g.
"https://example.com". That origin is what we store as the `site`.

Input:  the raw text the user typed, plus `allow_private` and our user agent (the scanner
        pillar never imports config; the caller passes these in).
Output: an origin string "scheme://host[:port]", or a friendly ValueError subclass
        (`InvalidUrlError`, `BlockedTargetError`, `UnreachableSiteError`).
"""

from urllib.parse import urlsplit

import httpx

from adrian.scanner.net_guard import InvalidUrlError, check_url

MAX_REDIRECTS = 5


class UnreachableSiteError(ValueError):
    """The site didn't answer, or redirected too often. `str(err)` is safe to show users."""

    def __init__(
        self,
        detail: str,
        user_message: str = "We couldn't reach this website. "
        "Check the address, or try again in a few minutes.",
    ) -> None:
        super().__init__(user_message)
        # Technical reason, for logs only; never shown to the user.
        self.detail = detail


def normalise_input(raw: str) -> str:
    """Turn what the user typed into a URL: trim, default to https, lower-case scheme/host."""
    text = raw.strip()
    if not text:
        raise InvalidUrlError("empty input", user_message="Please enter a website address.")

    # People usually type "example.com", not "https://example.com"; assume https then.
    if "://" not in text:
        text = f"https://{text}"

    # Scheme and host are case-insensitive, so we lower-case them for a stable form; the
    # path can be case-sensitive and is left alone.
    parts = urlsplit(text)
    return parts._replace(scheme=parts.scheme.lower(), netloc=parts.netloc.lower()).geturl()


def _fetch_headers(client: httpx.Client, url: str) -> httpx.Response:
    """Ask for `url` without downloading the page: HEAD, or GET if HEAD isn't supported."""
    response = client.head(url)
    if response.status_code in (405, 501):
        # Some servers refuse HEAD. We open a GET as a stream and close it straight away,
        # so only the status line and headers are read, never the page body.
        with client.stream("GET", url) as streamed:
            response = streamed
    return response


def _origin_of(url: str) -> str:
    """Return "scheme://host[:port]" for `url`, with a leading "www." removed."""
    parsed = httpx.URL(url)
    host = parsed.host
    # www.example.com and example.com are treated as the same site (ARCHITECTURE §5).
    # This is only the site's identity: the crawler later follows the site's own redirect
    # anyway, so pages are still fetched from wherever the site really lives.
    host = host.removeprefix("www.")
    if ":" in host:
        host = f"[{host}]"  # IPv6 literals need brackets in a URL
    # httpx reports the port as None when it is the scheme's default (80/443).
    port = f":{parsed.port}" if parsed.port is not None else ""
    return f"{parsed.scheme}://{host}{port}"


def canonical_origin(
    raw_url: str,
    allow_private: bool,
    user_agent: str,
    timeout_s: float = 10,
    transport: httpx.BaseTransport | None = None,
) -> str:
    """Follow redirects (each hop checked by the network guard) and return the final origin.

    `transport` lets tests plug in `httpx.MockTransport`; real callers leave it out.
    """
    url = raw_url
    check_url(url, allow_private)

    # Known v1 limitation: httpx looks the hostname up again when it connects, so a DNS
    # answer could change between our check and the connection (DNS rebinding). That window
    # only affects this single HEAD/GET per hop; in M2 the browser-level guard re-checks
    # every request the crawler makes, so we deliberately don't over-engineer this.
    with httpx.Client(
        transport=transport,
        follow_redirects=False,  # never let httpx follow a hop we haven't checked
        timeout=timeout_s,
        headers={"User-Agent": user_agent},
    ) as client:
        for hop in range(MAX_REDIRECTS + 1):
            try:
                response = _fetch_headers(client, url)
            except httpx.HTTPError as err:
                raise UnreachableSiteError(f"request to {url!r} failed: {err!r}") from err

            # Any non-redirect answer (even 403 or 500) means we've found where the site
            # lives; many sites refuse bots a HEAD request but still exist.
            location = response.headers.get("location")
            if not response.is_redirect or not location:
                return _origin_of(url)

            if hop == MAX_REDIRECTS:
                raise UnreachableSiteError(
                    f"more than {MAX_REDIRECTS} redirects, last at {url!r}",
                    user_message="This website redirects too many times, so Adrian couldn't "
                    "find its main address.",
                )

            # Work out the next address (Location may be relative) and check it with the
            # network guard BEFORE requesting it, so a redirect can't lead us inside.
            try:
                next_url = str(httpx.URL(url).join(location))
            except httpx.InvalidURL as err:
                raise UnreachableSiteError(f"bad redirect location {location!r}") from err
            check_url(next_url, allow_private)
            url = next_url

    # Unreachable: the loop always returns or raises. Kept for the type checker.
    raise UnreachableSiteError("redirect loop ended unexpectedly")

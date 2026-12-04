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

import time
from collections.abc import Callable
from urllib.parse import urlsplit

import httpx

from adrian.scanner.net_guard import InvalidUrlError, parse_url, resolve_and_check_host
from adrian.scanner.pinned_transport import PinnedBackend, build_transport

# This runs inside an API request and contacts a stranger's server, so it is tightly capped
# (ARCHITECTURE §5): at most 3 redirects, and 5 seconds in total across every hop. The 5
# seconds is a hard wall-clock limit, enforced on every socket operation
# (scanner/pinned_transport.py), so a server that sends its answer slowly can't stretch it.
MAX_REDIRECTS = 3
TOTAL_TIMEOUT_SECONDS = 5.0
# Shown when the site never answered within the time limit.
NO_ANSWER_MESSAGE = (
    f"We waited {TOTAL_TIMEOUT_SECONDS:g} seconds and the website didn't respond. It may be "
    "down or slow right now, or it may block visitors from outside its region. Check that it "
    "opens in your browser, then try again."
)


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


def _check_and_pin(url: str, allow_private: bool, backend: PinnedBackend) -> None:
    """Run the network guard on `url` and pin its host to the addresses that passed."""
    target = parse_url(url, allow_private)
    addresses = resolve_and_check_host(target.host, target.port, allow_private)
    # httpcore hands the backend the host as it appears in the URL (IDNA, no brackets).
    backend.pins[httpx.URL(url).raw_host.decode("ascii").lower()] = addresses


def canonical_origin(
    raw_url: str,
    allow_private: bool,
    user_agent: str,
    total_timeout_s: float = TOTAL_TIMEOUT_SECONDS,
    transport: httpx.BaseTransport | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> str:
    """Follow redirects (each hop checked by the network guard) and return the final origin.

    `transport` lets tests plug in `httpx.MockTransport` and `clock` a fake clock; real
    callers leave both out.
    """
    url = raw_url

    # One deadline for the whole redirect chain, not one per request: four slow hops must
    # not add up to 20 seconds of a visitor waiting on the API.
    deadline = clock() + total_timeout_s

    # Real connections go only to the addresses the network guard checked (no second DNS
    # lookup, so no DNS rebinding) and stop at the deadline. Tests pass a fake transport.
    backend = PinnedBackend(deadline=deadline, clock=clock)
    _check_and_pin(url, allow_private, backend)

    with httpx.Client(
        transport=transport or build_transport(backend),
        follow_redirects=False,  # never let httpx follow a hop we haven't checked
        headers={"User-Agent": user_agent},
        trust_env=False,  # ignore HTTP_PROXY etc. from the environment
    ) as client:
        for hop in range(MAX_REDIRECTS + 1):
            # Before each hop, see how much of the total budget is left. Out of time means
            # "slow site": same friendly "couldn't reach" answer as a failed connection.
            remaining_s = deadline - clock()
            if remaining_s <= 0:
                raise UnreachableSiteError(
                    f"gave up after {total_timeout_s}s in total, next hop was {url!r}"
                )
            # Each request may only use what is left of the budget (the pinned transport also
            # enforces the deadline on every read, so a slow-drip server can't stretch it).
            client.timeout = httpx.Timeout(remaining_s)
            try:
                response = _fetch_headers(client, url)
            except httpx.TimeoutException as err:
                # No answer at all (e.g. steeleye.com refuses connections from India): say
                # what we saw, so the owner knows it isn't a typo in the address.
                raise UnreachableSiteError(
                    f"request to {url!r} timed out: {err!r}",
                    user_message=NO_ANSWER_MESSAGE,
                ) from err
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
            _check_and_pin(next_url, allow_private, backend)
            url = next_url

    # Unreachable: the loop always returns or raises. Kept for the type checker.
    raise UnreachableSiteError("redirect loop ended unexpectedly")

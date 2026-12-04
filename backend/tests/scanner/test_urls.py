"""
Tests for URL handling (`scanner/urls.py`): tidying user input and finding a site's
canonical origin by following redirects.

Big picture: no real network. DNS is faked (as in test_net_guard.py) and HTTP answers come
from `httpx.MockTransport`, which also records every URL we actually requested so we can
prove a redirect to a private address is refused BEFORE it is contacted.
"""

import ipaddress

import httpx
import pytest

from adrian.scanner import net_guard
from adrian.scanner.net_guard import BlockedTargetError, InvalidUrlError
from adrian.scanner.urls import (
    UnreachableSiteError,
    canonical_origin,
    normalise_input,
)

USER_AGENT = "AdrianBot/0.1 (+https://adrian.example/bot)"

FAKE_DNS: dict[str, list[str]] = {
    "example.com": ["93.184.215.14"],
    "www.example.com": ["93.184.215.14"],
    "shop.example.com": ["93.184.215.15"],
    "evil.example": ["93.184.215.16"],
}


@pytest.fixture(autouse=True)
def fake_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    """Swap real DNS for FAKE_DNS so tests are offline and deterministic."""

    def fake_resolve(host: str) -> list[net_guard.IPAddress]:
        if host not in FAKE_DNS:
            raise OSError(f"fake DNS: no such host {host}")
        return [ipaddress.ip_address(ip) for ip in FAKE_DNS[host]]

    monkeypatch.setattr(net_guard, "resolve_host", fake_resolve)


def make_transport(routes: dict[str, httpx.Response], requested: list[str]) -> httpx.MockTransport:
    """A fake web: answers by exact URL, logs every request (method + URL) it receives."""

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(f"{request.method} {request.url}")
        assert request.headers["user-agent"] == USER_AGENT
        if str(request.url) not in routes:
            raise httpx.ConnectError("fake web: nothing here", request=request)
        return routes[str(request.url)]

    return httpx.MockTransport(handler)


def redirect(location: str, status: int = 301) -> httpx.Response:
    return httpx.Response(status, headers={"Location": location})


# --- normalise_input ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("example.com", "https://example.com"),
        ("  Example.COM/About  ", "https://example.com/About"),
        ("HTTP://WWW.Example.com", "http://www.example.com"),
        ("https://example.com/Path?Q=1", "https://example.com/Path?Q=1"),
        ("localhost:8080", "https://localhost:8080"),
    ],
)
def test_normalise_input(raw: str, expected: str) -> None:
    assert normalise_input(raw) == expected


@pytest.mark.parametrize("raw", ["", "   ", "\n\t"])
def test_normalise_input_rejects_empty(raw: str) -> None:
    with pytest.raises(InvalidUrlError):
        normalise_input(raw)


# --- canonical_origin ----------------------------------------------------------------------


def test_plain_https_origin() -> None:
    requested: list[str] = []
    transport = make_transport({"https://example.com/about": httpx.Response(200)}, requested)

    origin = canonical_origin("https://example.com/about", False, USER_AGENT, transport=transport)

    assert origin == "https://example.com"
    assert requested == ["HEAD https://example.com/about"]


def test_http_redirects_to_https() -> None:
    requested: list[str] = []
    transport = make_transport(
        {
            "http://example.com/": redirect("https://example.com/"),
            "https://example.com/": httpx.Response(200),
        },
        requested,
    )

    assert canonical_origin("http://example.com/", False, USER_AGENT, transport=transport) == (
        "https://example.com"
    )


def test_www_is_stripped_after_redirect() -> None:
    requested: list[str] = []
    transport = make_transport(
        {
            "https://example.com/": redirect("https://www.example.com/", status=308),
            "https://www.example.com/": httpx.Response(200),
        },
        requested,
    )

    origin = canonical_origin("https://example.com/", False, USER_AGENT, transport=transport)

    assert origin == "https://example.com"
    assert requested[-1] == "HEAD https://www.example.com/"


def test_relative_redirect_location() -> None:
    requested: list[str] = []
    transport = make_transport(
        {
            "https://example.com/": redirect("/home", status=302),
            "https://example.com/home": httpx.Response(200),
        },
        requested,
    )

    origin = canonical_origin("https://example.com/", False, USER_AGENT, transport=transport)

    assert origin == "https://example.com"
    assert requested == ["HEAD https://example.com/", "HEAD https://example.com/home"]


def test_redirect_to_other_host_uses_final_origin() -> None:
    requested: list[str] = []
    transport = make_transport(
        {
            "https://example.com/": redirect("https://shop.example.com/"),
            "https://shop.example.com/": httpx.Response(200),
        },
        requested,
    )

    assert canonical_origin("https://example.com/", False, USER_AGENT, transport=transport) == (
        "https://shop.example.com"
    )


def test_head_not_allowed_falls_back_to_get() -> None:
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(request.method)
        return httpx.Response(405 if request.method == "HEAD" else 200)

    origin = canonical_origin(
        "https://example.com/", False, USER_AGENT, transport=httpx.MockTransport(handler)
    )

    assert origin == "https://example.com"
    assert requested == ["HEAD", "GET"]


@pytest.mark.parametrize(
    "private_location",
    [
        "http://169.254.169.254/latest/meta-data/",
        "http://127.0.0.1/",
        "http://[::1]/",
        "http://10.0.0.1/admin",
        "http://2130706433/",
    ],
)
def test_redirect_to_private_ip_refused_before_request(private_location: str) -> None:
    requested: list[str] = []
    transport = make_transport(
        {
            "https://evil.example/": redirect(private_location),
            # If the guard failed, this would answer and the test would fail below.
            private_location: httpx.Response(200),
        },
        requested,
    )

    with pytest.raises(BlockedTargetError):
        canonical_origin("https://evil.example/", False, USER_AGENT, transport=transport)

    # Only the first, public URL was ever contacted.
    assert requested == ["HEAD https://evil.example/"]


def test_redirect_to_non_http_scheme_refused() -> None:
    requested: list[str] = []
    transport = make_transport({"https://evil.example/": redirect("file:///etc/passwd")}, requested)

    with pytest.raises(InvalidUrlError):
        canonical_origin("https://evil.example/", False, USER_AGENT, transport=transport)
    assert requested == ["HEAD https://evil.example/"]


def test_initial_private_url_refused_without_any_request() -> None:
    requested: list[str] = []
    transport = make_transport({}, requested)

    with pytest.raises(BlockedTargetError):
        canonical_origin("http://127.0.0.1/", False, USER_AGENT, transport=transport)
    assert requested == []


def test_redirect_loop_gives_up() -> None:
    requested: list[str] = []
    transport = make_transport(
        {
            "https://example.com/a": redirect("https://example.com/b"),
            "https://example.com/b": redirect("https://example.com/a"),
        },
        requested,
    )

    with pytest.raises(UnreachableSiteError) as excinfo:
        canonical_origin("https://example.com/a", False, USER_AGENT, transport=transport)
    assert "redirects too many times" in str(excinfo.value)
    # The first request plus at most three redirect hops (ARCHITECTURE §5).
    assert len(requested) == 4


def test_three_redirects_is_fine_four_is_too_many() -> None:
    chain = {f"https://example.com/{i}": redirect(f"https://example.com/{i + 1}") for i in range(4)}
    chain["https://example.com/3"] = httpx.Response(200)
    assert (
        canonical_origin(
            "https://example.com/0", False, USER_AGENT, transport=make_transport(chain, [])
        )
        == "https://example.com"
    )

    chain["https://example.com/3"] = redirect("https://example.com/4")
    chain["https://example.com/4"] = httpx.Response(200)
    with pytest.raises(UnreachableSiteError):
        canonical_origin(
            "https://example.com/0", False, USER_AGENT, transport=make_transport(chain, [])
        )


def test_total_deadline_covers_the_whole_redirect_chain() -> None:
    # A fake clock that jumps 2 seconds per request: hop 1 starts at 0 s, hop 2 at 2 s,
    # hop 3 at 4 s, and hop 4 would start at 6 s, past the 5-second total budget. Each
    # single request is "fast", but together they are too slow, so we give up.
    now = [0.0]
    requested: list[str] = []

    def slow_handler(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        now[0] += 2.0
        hop = int(str(request.url).rsplit("/", 1)[1])
        return redirect(f"https://example.com/{hop + 1}")

    with pytest.raises(UnreachableSiteError) as excinfo:
        canonical_origin(
            "https://example.com/0",
            False,
            USER_AGENT,
            transport=httpx.MockTransport(slow_handler),
            clock=lambda: now[0],
        )
    assert "in total" in excinfo.value.detail
    assert len(requested) == 3


def test_unreachable_site() -> None:
    transport = make_transport({}, [])  # every request fails to connect

    with pytest.raises(UnreachableSiteError) as excinfo:
        canonical_origin("https://example.com/", False, USER_AGENT, transport=transport)
    assert str(excinfo.value).startswith("We couldn't reach this website.")
    assert "ConnectError" in excinfo.value.detail


def test_timeout_is_unreachable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("too slow", request=request)

    with pytest.raises(UnreachableSiteError):
        canonical_origin(
            "https://example.com/", False, USER_AGENT, transport=httpx.MockTransport(handler)
        )


def test_a_site_that_never_answers_gets_a_plain_reason() -> None:
    """A connect timeout (e.g. a site refusing visitors from India) says what we saw."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("no answer", request=request)

    with pytest.raises(UnreachableSiteError) as excinfo:
        canonical_origin(
            "https://example.com/", False, USER_AGENT, transport=httpx.MockTransport(handler)
        )
    assert str(excinfo.value).startswith("This website didn't answer within 5 seconds.")
    assert "India" in str(excinfo.value)


def test_allow_private_keeps_local_port_in_origin() -> None:
    requested: list[str] = []
    transport = make_transport(
        {
            "http://127.0.0.1:54321/": redirect("http://127.0.0.1:54321/home"),
            "http://127.0.0.1:54321/home": httpx.Response(200),
        },
        requested,
    )

    origin = canonical_origin("http://127.0.0.1:54321/", True, USER_AGENT, transport=transport)

    assert origin == "http://127.0.0.1:54321"


def test_error_responses_still_identify_the_site() -> None:
    # Many sites refuse bots (403) but still exist; we keep their origin.
    transport = make_transport({"https://example.com/": httpx.Response(403)}, [])
    assert canonical_origin("https://example.com/", False, USER_AGENT, transport=transport) == (
        "https://example.com"
    )

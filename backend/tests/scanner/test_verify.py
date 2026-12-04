"""
Tests for site-ownership verification (scanner/verify.py).

Big picture: the meta tag is read from a real local web server through the real pinned
transport; DNS is faked with a tiny stand-in resolver, so no test contacts the internet.
"""

import gzip
from types import SimpleNamespace

import dns.exception

from adrian.scanner.verify import (
    MAX_HTML_BYTES,
    fetch_home_html,
    has_dns_txt,
    has_meta_tag,
    verify_site,
)

TOKEN = "tok_123"


def test_meta_tag_with_the_exact_token_is_found() -> None:
    html = f'<html><head><meta name="adrian-verification" content="{TOKEN}"></head></html>'
    assert has_meta_tag(html, TOKEN)
    assert not has_meta_tag(html.replace(TOKEN, "other"), TOKEN)
    assert not has_meta_tag(f"<p>adrian-verification {TOKEN}</p>", TOKEN)  # text isn't a tag


def test_home_page_is_fetched_through_the_guarded_transport(serve_routes) -> None:
    page = f'<html><head><meta name="adrian-verification" content="{TOKEN}"></head></html>'
    with serve_routes({"/": page}) as origin:
        html = fetch_home_html(origin, allow_private=True, user_agent="AdrianBot-Test")
    assert html is not None and has_meta_tag(html, TOKEN)


def test_a_private_address_is_refused_without_the_test_flag(serve_routes) -> None:
    with serve_routes({"/": "<html></html>"}) as origin:
        assert fetch_home_html(origin, allow_private=False, user_agent="AdrianBot-Test") is None


def test_a_same_site_redirect_is_followed(serve_routes) -> None:
    # E.g. example.com -> www.example.com/: the owner put the tag where the site really lives.
    page = f'<meta name="adrian-verification" content="{TOKEN}">'
    routes = {"/": (302, {"Location": "/home"}, b""), "/home": page}
    with serve_routes(routes) as origin:
        html = fetch_home_html(origin, allow_private=True, user_agent="AdrianBot-Test")
    assert html is not None and has_meta_tag(html, TOKEN)


def test_a_redirect_to_another_site_is_not_followed(serve_routes) -> None:
    with serve_routes({"/": "<html></html>"}) as other:
        elsewhere = other.replace("127.0.0.1", "localhost")
        with serve_routes({"/": (302, {"Location": elsewhere + "/"}, b"")}) as origin:
            assert fetch_home_html(origin, allow_private=True, user_agent="AdrianBot-Test") is None


def test_endless_same_site_redirects_give_up(serve_routes) -> None:
    routes = {"/": (302, {"Location": "/a"}, b""), "/a": (302, {"Location": "/"}, b"")}
    with serve_routes(routes) as origin:
        assert fetch_home_html(origin, allow_private=True, user_agent="AdrianBot-Test") is None


def test_a_gzip_page_is_unpacked_and_a_zip_bomb_is_capped(serve_routes) -> None:
    page = f'<meta name="adrian-verification" content="{TOKEN}">'.encode()
    bomb = gzip.compress(b"a" * 50_000_000)  # ~50 KB on the wire, 50 MB unpacked
    routes = {
        "/": (200, {"Content-Encoding": "gzip"}, gzip.compress(page)),
        "/bomb/": (200, {"Content-Encoding": "gzip"}, bomb),
    }
    with serve_routes(routes) as origin:
        html = fetch_home_html(origin, allow_private=True, user_agent="AdrianBot-Test")
        capped = fetch_home_html(origin + "/bomb", allow_private=True, user_agent="AdrianBot-Test")
    assert html is not None and has_meta_tag(html, TOKEN)
    assert capped is not None and len(capped) == MAX_HTML_BYTES


class FakeResolver:
    def __init__(self, records: list[str] | None) -> None:
        self.records = records
        self.lifetime = 0.0

    def resolve(self, host: str, kind: str):
        if self.records is None:
            raise dns.exception.Timeout()
        return [SimpleNamespace(strings=[r.encode()]) for r in self.records]


def test_dns_txt_record_is_found() -> None:
    assert has_dns_txt("shop.example.in", TOKEN, FakeResolver([f"adrian-verification={TOKEN}"]))
    assert not has_dns_txt("shop.example.in", TOKEN, FakeResolver(["v=spf1 -all"]))
    assert not has_dns_txt("shop.example.in", TOKEN, FakeResolver(None))  # DNS failure


def test_verify_tries_the_tag_then_dns_and_explains_a_miss() -> None:
    by_tag = verify_site(
        "https://shop.example.in",
        TOKEN,
        False,
        "ua",
        fetch=lambda *_, **__: f'<meta name="adrian-verification" content="{TOKEN}">',
        txt=lambda host, token: False,
    )
    assert by_tag.method == "meta_tag"
    by_dns = verify_site(
        "https://www.shop.example.in",
        TOKEN,
        False,
        "ua",
        fetch=lambda *_, **__: "<html></html>",
        txt=lambda host, token: host == "shop.example.in",
    )
    assert by_dns.method == "dns_txt"
    miss = verify_site(
        "https://shop.example.in",
        TOKEN,
        False,
        "ua",
        fetch=lambda *_, **__: None,
        txt=lambda host, token: False,
    )
    assert miss.method is None and "couldn't load your home page" in miss.detail

"""
Crawler tests.

Big picture: discovery must request robots.txt first, skip disallowed paths, prefer legal and
contact pages, cap the number of pages, and keep every discovered URL on the starting origin.
It must also respect the scan deadline during slow downloads, follow robots.txt redirects
(RFC 9309), and put only real HTML pages into the plan.
"""

import time
from dataclasses import replace
from pathlib import Path

import pytest

from adrian.scanner import crawler
from adrian.scanner.crawler import CrawlPlan, crawl_site
from adrian.scanner.egress_proxy import EgressProxy

REPO_ROOT = Path(__file__).resolve().parents[3]
USER_AGENT = "AdrianBot-Test/1.0"


def test_crawler_honours_robots_prioritizes_pages_and_stays_on_origin(
    serve_fixture_site,
) -> None:
    """The local bad-shop crawl uses its proxy and never requests a disallowed or outside URL."""
    fixture_folder = REPO_ROOT / "fixtures" / "sites" / "bad-shop"
    with serve_fixture_site(fixture_folder) as origin, EgressProxy(allow_private=True) as proxy:
        result = crawl_site(
            origin,
            proxy_url=proxy.url,
            user_agent=USER_AGENT,
            max_pages=6,
            page_timeout_s=3,
            polite_delay_s=0,
        )

    assert len(result.urls) == 6
    assert result.urls[0] == f"{origin}/"
    assert result.pages_found == 6
    assert all(url.startswith(origin) for url in result.urls)
    assert not any(url.endswith("/blocked.html") for url in result.urls)
    assert not any("outside.example" in url for url in result.urls)
    assert result.urls.index(f"{origin}/privacy.html") < result.urls.index(f"{origin}/product.html")


def test_crawler_respects_page_limit(serve_fixture_site) -> None:
    """A small page limit is honored even if the fixture links to more pages."""
    fixture_folder = REPO_ROOT / "fixtures" / "sites" / "good-shop"
    with serve_fixture_site(fixture_folder) as origin, EgressProxy(allow_private=True) as proxy:
        result = crawl_site(
            origin,
            proxy_url=proxy.url,
            user_agent=USER_AGENT,
            max_pages=2,
            page_timeout_s=3,
            polite_delay_s=0,
        )

    assert len(result.urls) == 2


def _crawl(origin: str, **overrides) -> CrawlPlan:
    """Crawl through a real checking proxy with test-friendly defaults."""
    options = {"max_pages": 30, "page_timeout_s": 5, "polite_delay_s": 0} | overrides
    with EgressProxy(allow_private=True) as proxy:
        return crawl_site(origin, proxy_url=proxy.url, user_agent=USER_AGENT, **options)


def _trickle(handler) -> None:
    """Send an HTML page one byte per second for 40 s; each read beats httpx's timeout."""
    handler.send_response(200)
    handler.send_header("Content-Type", "text/html")
    handler.end_headers()
    for _second in range(40):
        try:
            handler.wfile.write(b" ")
            handler.wfile.flush()
        except OSError:
            return
        time.sleep(1)


HOME_WITH_TRICKLE = '<html><body><a href="/trickle">t</a><a href="/privacy">p</a></body></html>'


def test_slow_drip_page_is_cut_off_at_the_scan_deadline(serve_routes) -> None:
    """A byte-a-second page cannot hold the crawl past the scan's hard deadline."""
    routes = {"/": HOME_WITH_TRICKLE, "/trickle": _trickle, "/privacy": "<html>notice</html>"}
    with serve_routes(routes) as origin:
        started = time.monotonic()
        plan = _crawl(origin, page_timeout_s=30, deadline=started + 4)
        elapsed = time.monotonic() - started

    assert elapsed < 7
    assert plan.partial is True
    assert f"{origin}/trickle" not in plan.urls


def test_a_page_that_stops_answering_counts_as_slow(serve_routes, monkeypatch) -> None:
    """A read timeout raised mid-page is a slow page, not a missing one."""
    import httpx

    real_fetch = crawler._fetch_document

    def fetch(client, url, *args, **kwargs):
        if url.endswith("/trickle"):
            raise httpx.ReadTimeout("no more bytes")
        return real_fetch(client, url, *args, **kwargs)

    monkeypatch.setattr(crawler, "_fetch_document", fetch)
    routes = {"/": HOME_WITH_TRICKLE, "/trickle": "<html>x</html>", "/privacy": "<html>p</html>"}
    with serve_routes(routes) as origin:
        plan = _crawl(origin)

    assert plan.partial is False
    assert plan.slow_pages == (f"{origin}/trickle",)
    assert plan.pages_found == 3


def test_slow_drip_page_is_cut_off_by_the_page_clock(serve_routes) -> None:
    """Without a scan deadline, the per-page wall clock still stops a slow drip."""
    routes = {"/": HOME_WITH_TRICKLE, "/trickle": _trickle, "/privacy": "<html>notice</html>"}
    with serve_routes(routes) as origin:
        started = time.monotonic()
        plan = _crawl(origin, page_timeout_s=2)
        elapsed = time.monotonic() - started

    assert elapsed < 6
    # Only one page was slow and the scan had time left, so the plan is not "partial".
    assert plan.partial is False
    assert plan.slow_pages == (f"{origin}/trickle",)
    assert plan.pages_found == 3
    assert set(plan.urls) == {f"{origin}/", f"{origin}/privacy"}


def test_robots_redirect_on_the_same_site_is_followed(serve_routes) -> None:
    """robots.txt -> 301 -> a same-site file that disallows /private (RFC 9309 redirects)."""
    routes = {
        "/": '<html><a href="/privacy">p</a><a href="/private">x</a></html>',
        "/privacy": "<html>notice</html>",
        "/private": "<html>secret</html>",
        "/robots-real.txt": (
            200,
            {"Content-Type": "text/plain"},
            b"User-agent: *\nDisallow: /private\n",
        ),
    }
    with serve_routes(routes) as origin:
        routes["/robots.txt"] = (301, {"Location": "/robots-step.txt"}, b"")
        routes["/robots-step.txt"] = (302, {"Location": f"{origin}/robots-real.txt"}, b"")
        plan = _crawl(origin)

    assert plan.robots_block is None
    assert set(plan.urls) == {f"{origin}/", f"{origin}/privacy"}


def test_endless_robots_redirects_allow_crawling(serve_routes) -> None:
    """More than five redirects means "no robots.txt", not "disallow everything"."""
    routes = {"/": "<html>home</html>", "/robots.txt": (302, {"Location": "/robots.txt"}, b"")}
    with serve_routes(routes) as origin:
        plan = _crawl(origin)

    assert plan.robots_block is None
    assert plan.urls == (f"{origin}/",)


def test_robots_body_is_capped_at_500_kib(serve_routes) -> None:
    """Rules after the first 500 KiB of robots.txt are ignored, as RFC 9309 allows."""
    padding = b"# filler line to make the file large\n" * 20_000
    robots = b"User-agent: *\n" + padding + b"Disallow: /\n"
    routes = {
        "/": "<html>home</html>",
        "/robots.txt": (200, {"Content-Type": "text/plain"}, robots),
    }
    with serve_routes(routes) as origin:
        plan = _crawl(origin)

    assert len(robots) > crawler.ROBOTS_MAX_BYTES
    assert plan.urls == (f"{origin}/",)


def test_robots_that_disallow_everything_are_reported(serve_routes) -> None:
    """A site that blocks all crawlers yields no pages and a reason the worker can show."""
    robots = (200, {"Content-Type": "text/plain"}, b"User-agent: *\nDisallow: /\n")
    with serve_routes({"/": "<html>home</html>", "/robots.txt": robots}) as origin:
        plan = _crawl(origin)

    assert plan.urls == ()
    assert plan.robots_block == "disallowed"


def test_robots_server_error_is_reported_as_unreachable(serve_routes) -> None:
    """A 5xx robots.txt means we stay out, and say robots.txt couldn't be read."""
    with serve_routes({"/": "<html>home</html>", "/robots.txt": (503, {}, b"down")}) as origin:
        plan = _crawl(origin)

    assert plan.urls == ()
    assert plan.robots_block == "unreachable"


def test_plan_holds_only_html_pages_and_dedupes_redirect_targets(serve_routes) -> None:
    """`/privacy` -> `/privacy/` takes one slot; PDFs, 404s and redirects take none."""
    routes = {
        "/": (
            '<html><a href="/privacy">p</a><a href="/privacy/">p2</a>'
            '<a href="/terms.pdf">t</a><a href="/missing">m</a></html>'
        ),
        "/privacy": (301, {"Location": "/privacy/"}, b""),
        "/privacy/": "<html>notice</html>",
        "/terms.pdf": (200, {"Content-Type": "application/pdf"}, b"%PDF-1.4 <html>"),
    }
    with serve_routes(routes) as origin:
        plan = _crawl(origin)

    assert plan.urls == (f"{origin}/", f"{origin}/privacy/")
    assert plan.pages_found == 2


def test_a_link_that_redirects_to_a_404_is_recorded_as_broken(serve_routes) -> None:
    """/privacy -> /gone -> 404: the error is recorded against /privacy too (C01 uses it)."""
    routes = {
        "/": '<html><a href="/privacy">Privacy</a></html>',
        "/privacy": (301, {"Location": "/gone"}, b""),
    }
    with serve_routes(routes) as origin:
        plan = _crawl(origin)

    broken = dict(plan.error_pages)
    assert broken[f"{origin}/gone"] == 404
    assert broken[f"{origin}/privacy"] == 404


def test_bare_domain_that_redirects_to_www_is_crawled(
    serve_routes, pinned_public_host, monkeypatch
) -> None:
    """`shop.test` -> `www.shop.test` (like licious.in): pages are found, home page first.

    Before this fix the crawler treated the `www.` redirect as leaving the site and found
    nothing, so most real sites scanned as "couldn't load any page".
    """
    from adrian.scanner import net_guard

    # Make www.shop.test resolve like shop.test, so both reach the same local server.
    resolve_pinned = net_guard.resolve_host
    monkeypatch.setattr(
        net_guard,
        "resolve_host",
        lambda host: resolve_pinned("shop.test" if host == "www.shop.test" else host),
    )

    def home(handler) -> None:
        # The bare domain only redirects; the real home page lives on www.
        if handler.headers.get("Host", "").startswith("www."):
            body = b'<html><a href="/privacy">Privacy</a></html>'
            handler.send_response(200)
            handler.send_header("Content-Type", "text/html")
        else:
            body = b""
            handler.send_response(301)
            handler.send_header("Location", "http://www.shop.test/")
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)

    routes = {"/": home, "/privacy": "<html>notice</html>"}
    with serve_routes(routes) as local_origin, EgressProxy(allow_private=False) as proxy:
        pinned_public_host.local_port = int(local_origin.rsplit(":", 1)[1])
        plan = crawl_site(
            pinned_public_host.origin,
            proxy_url=proxy.url,
            user_agent=USER_AGENT,
            max_pages=5,
            page_timeout_s=5,
            polite_delay_s=0,
        )

    assert plan.urls == ("http://www.shop.test/", "http://www.shop.test/privacy")
    assert plan.pages_found == 2


def test_crawl_delay_is_read_for_our_group_and_capped() -> None:
    robots = "User-agent: *\nCrawl-delay: 3\n\nUser-agent: AdrianBot-Test\nCrawl-delay: 60\n"
    # Our own group wins over `*`, and no site may slow us beyond the cap.
    assert crawler._parse_crawl_delay(robots, USER_AGENT) == crawler.MAX_CRAWL_DELAY_SECONDS
    assert crawler._parse_crawl_delay("User-agent: *\nCrawl-delay: 2\n", USER_AGENT) == 2.0
    assert crawler._parse_crawl_delay("User-agent: *\nDisallow: /x\n", USER_AGENT) == 0.0
    assert crawler._parse_crawl_delay("User-agent: *\nCrawl-delay: soon\n", USER_AGENT) == 0.0


def test_crawl_delay_reaches_the_plan(serve_routes) -> None:
    robots = (200, {"Content-Type": "text/plain"}, b"User-agent: *\nCrawl-delay: 0.2\n")
    with serve_routes({"/robots.txt": robots, "/": "<a href='/about'>About</a>"}) as origin:
        plan = _crawl(origin)
    assert plan.crawl_delay_s == 0.2


def test_a_slow_down_is_retried_once_then_its_section_is_skipped(serve_routes) -> None:
    """429 once: wait, retry, slow down. 429 again on /a: skip the /a section only, so
    /b (another section) is still found (Shopify throttles /collections for good)."""
    answers = iter([429, 200])
    hits: list[str] = []

    def home(handler) -> None:
        status = next(answers, 200)
        hits.append(f"home {status}")
        body = b"<a href='/a'>a</a><a href='/b'>b</a>" if status == 200 else b""
        handler.send_response(status)
        handler.send_header("Content-Type", "text/html")
        handler.send_header("Retry-After", "0")
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)

    asked_at: dict[str, float] = {}

    def limited(handler) -> None:
        asked_at["/a"] = time.monotonic()
        handler.send_response(429)
        handler.send_header("Retry-After", "0")
        handler.send_header("Content-Length", "0")
        handler.end_headers()

    with serve_routes({"/": home, "/a": limited, "/b": "<p>b</p>"}) as origin:
        started = time.monotonic()
        plan = _crawl(origin)

    assert hits == ["home 429", "home 200"]
    # After the first "slow down", the next request waited for the slower pace.
    assert asked_at["/a"] - started >= crawler.SLOWED_DOWN_DELAY_SECONDS
    assert plan.rate_limited is False
    assert plan.skipped_sections == ("a",)
    assert plan.slowed_down is True
    assert plan.urls == (f"{origin}/", f"{origin}/b")


def test_a_slow_down_on_a_legal_page_stops_discovery(serve_routes) -> None:
    """After one 429, a 429 on an important page (privacy) means the site wants us gone."""
    limited = (429, {"Content-Type": "text/html", "Retry-After": "0"}, b"")
    home = "<a href='/privacy'>Privacy</a><a href='/shop'>Shop</a>"
    with serve_routes({"/": home, "/privacy": limited, "/shop": "<p>shop</p>"}) as origin:
        plan = _crawl(origin, polite_delay_s=0)
    assert plan.rate_limited is True
    assert f"{origin}/shop" not in plan.urls


def test_shopify_headers_are_noticed(serve_routes) -> None:
    home = (200, {"Content-Type": "text/html", "x-shopid": "123"}, b"<p>shop</p>")
    with serve_routes({"/": home}) as origin:
        assert _crawl(origin).shopify is True


def test_redirect_to_a_default_port_is_stored_without_it() -> None:
    """QA B17: licious redirects to `https://www.licious.in:443/`; we store `.../` instead."""
    target = crawler._redirect_target("https://licious.in/", "https://www.licious.in:443/")
    assert target == "https://www.licious.in/"
    assert crawler._redirect_target("http://shop.test/", "http://shop.test:80/a") == (
        "http://shop.test/a"
    )
    # A port that isn't the default for the scheme is part of the address: keep it.
    assert crawler._redirect_target("https://shop.test/", "https://shop.test:8443/a") == (
        "https://shop.test:8443/a"
    )
    assert crawler._redirect_target("https://shop.test/", "http://shop.test:443/a") == (
        "http://shop.test:443/a"
    )


def test_links_with_a_default_port_are_the_same_page() -> None:
    assert crawler._without_fragment("https://shop.test:443/a#top") == "https://shop.test/a"


def test_the_host_name_never_makes_a_page_important() -> None:
    """legalkart.com and supportsmall.in: every URL holds 'legal'/'support' in its host."""
    assert crawler._page_priority("https://legalkart.com/products/pen", "", False) == 6
    assert not crawler.is_important_page(
        "https://supportsmall.in/shop/a", "https://supportsmall.in"
    )
    assert crawler._page_priority("https://legalkart.com/privacy", "", False) == 0


# --- CaptureQueue: pages found in rendered pages (M9 B1) ------------------------------


def _queue_plan(**changes) -> CrawlPlan:
    base = CrawlPlan(
        urls=("https://shop.example.in/", "https://shop.example.in/about"),
        pages_found=2,
        priorities=(-1, 6),
        seen=frozenset({"https://shop.example.in/", "https://shop.example.in/about"}),
    )
    return replace(base, **changes)


def test_capture_queue_puts_a_rendered_privacy_link_ahead_of_ordinary_pages() -> None:
    queue = crawler.CaptureQueue(_queue_plan(), "https://shop.example.in", max_pages=10)

    assert next(queue) == "https://shop.example.in/"
    queue.add_links([("https://shop.example.in/privacy-policy", "Privacy policy")])

    assert list(queue) == [
        "https://shop.example.in/privacy-policy",
        "https://shop.example.in/about",
    ]
    assert queue.pages_found == 3


def test_capture_queue_never_queues_a_link_robots_disallows() -> None:
    plan = _queue_plan(robots=(crawler.RobotsRule(allow=False, path="/private"),))
    queue = crawler.CaptureQueue(plan, "https://shop.example.in", max_pages=10)
    queue.add_links([("https://shop.example.in/private/privacy", "Privacy")])

    assert list(queue) == ["https://shop.example.in/", "https://shop.example.in/about"]
    assert queue.pages_found == 2


@pytest.mark.parametrize(
    "href",
    [
        "https://elsewhere.example.com/privacy",  # another site
        "https://shop.example.in/about#team",  # already known, once the fragment is gone
        "https://shop.example.in/catalogue.pdf",  # a file, not a page
    ],
)
def test_capture_queue_skips_other_sites_known_pages_and_files(href: str) -> None:
    queue = crawler.CaptureQueue(_queue_plan(), "https://shop.example.in", max_pages=10)
    queue.add_links([(href, "")])

    assert len(queue) == 2


def test_capture_queue_stays_within_the_page_budget() -> None:
    queue = crawler.CaptureQueue(_queue_plan(), "https://shop.example.in", max_pages=3)
    queue.add_links([(f"https://shop.example.in/p/{n}", "") for n in range(10)])

    assert len(list(queue)) == 3
    assert queue.pages_found == 12


def test_capture_queue_ignores_a_malformed_link() -> None:
    """CodeRabbit on #49: `https://[` must not raise out of capture and end the scan."""
    queue = crawler.CaptureQueue(_queue_plan(), "https://shop.example.in", max_pages=10)
    queue.add_links([("https://[", "broken"), ("https://shop.example.in/privacy", "")])

    assert len(queue) == 3


def test_capture_queue_treats_a_link_named_privacy_policy_as_important() -> None:
    """CodeRabbit on #49: `/p` labelled "Privacy policy" must count as important when the
    site says "slow down" (scanner/blocking.SlowDownTracker)."""
    queue = crawler.CaptureQueue(_queue_plan(), "https://shop.example.in", max_pages=10)
    queue.add_links([("https://shop.example.in/p", "Privacy policy")])

    assert queue.is_important("https://shop.example.in/p")
    assert queue.is_important("https://shop.example.in/")
    assert not queue.is_important("https://shop.example.in/about")


def test_capture_queue_drops_links_its_checker_refuses_and_follows_redirects() -> None:
    answers = {
        "https://shop.example.in/gone": None,
        "https://shop.example.in/go": "https://shop.example.in/terms",
        "https://shop.example.in/again": "https://shop.example.in/about",
    }
    queue = crawler.CaptureQueue(
        _queue_plan(), "https://shop.example.in", max_pages=10, check_link=answers.get
    )
    queue.add_links([(url, "") for url in answers])
    assert queue.pages_found == 5

    visited = list(queue)

    # /gone refused, /again is a repeat of /about, /go became /terms; plan pages unchecked.
    assert visited == [
        "https://shop.example.in/",
        "https://shop.example.in/about",
        "https://shop.example.in/terms",
    ]
    assert queue.pages_found == 3


def test_link_checker_never_requests_a_redirect_into_a_disallowed_page(serve_routes) -> None:
    """CodeRabbit on #49: a rendered `/go` that redirects to robots-disallowed `/blocked`
    is refused before `/blocked` is ever requested (rule 9)."""
    requested: list[str] = []

    def redirect_to(path: str):
        def answer(handler) -> None:
            requested.append(handler.path)
            handler.send_response(302)
            handler.send_header("Location", path)
            handler.send_header("Content-Length", "0")
            handler.end_headers()

        return answer

    def page(handler) -> None:
        requested.append(handler.path)
        body = b"<html><body>ok</body></html>"
        handler.send_response(200)
        handler.send_header("Content-Type", "text/html")
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)

    routes = {
        "/go": redirect_to("/blocked"),
        "/hop": redirect_to("/terms"),
        "/blocked": page,
        "/terms": page,
        "/file": (200, {"Content-Type": "application/pdf"}, b"%PDF"),
    }
    robots = (crawler.RobotsRule(allow=False, path="/blocked"),)
    with serve_routes(routes) as origin, EgressProxy(allow_private=True) as proxy:
        check = crawler.LinkChecker(
            origin, robots, proxy_url=proxy.url, user_agent="AdrianBot-Test", page_timeout_s=5
        )
        with check:
            assert check(f"{origin}/go") is None
            assert check(f"{origin}/hop") == f"{origin}/terms"
            assert check(f"{origin}/file") is None
            assert check(f"{origin}/missing") is None

    assert "/blocked" not in requested

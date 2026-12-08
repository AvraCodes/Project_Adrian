"""
Discovery coverage tests (M9 B2-B5).

Big picture: the page budget is small (20-30 pages), so discovery must spend it well. It
finds legal pages listed only in a sitemap (B2), treats query-string copies as one page
(B3), caps near-identical template pages (B4), and tries the usual privacy notice addresses
when nothing links to one (B5). Sitemap reading is capped so a hostile file can't hurt us.
"""

import gzip

from adrian.scanner import crawler, sitemaps
from adrian.scanner.crawler import CaptureQueue, CrawlPlan, SeenPages, crawl_site
from adrian.scanner.egress_proxy import EgressProxy

USER_AGENT = "AdrianBot-Test/1.0"
SITE = "https://shop.example.in"


def _crawl(origin: str, **overrides) -> CrawlPlan:
    options = {"max_pages": 30, "page_timeout_s": 5, "polite_delay_s": 0} | overrides
    with EgressProxy(allow_private=True) as proxy:
        return crawl_site(origin, proxy_url=proxy.url, user_agent=USER_AGENT, **options)


def _xml(body: str) -> tuple[int, dict[str, str], bytes]:
    return 200, {"Content-Type": "application/xml"}, body.encode()


# --- B3: query-string copies ----------------------------------------------------------


def _added(urls: list[str], priority: int = 6) -> list[str]:
    seen = SeenPages()
    return [url for url in urls if seen.add(url, priority)]


def test_query_string_copies_of_a_page_are_one_page() -> None:
    assert _added([f"{SITE}/shop?tab=a", f"{SITE}/shop?tab=b", f"{SITE}/shop/"]) == [
        f"{SITE}/shop?tab=a"
    ]


def test_wordpress_page_ids_and_language_versions_are_separate_pages() -> None:
    urls = [
        f"{SITE}/?page_id=2",
        f"{SITE}/?page_id=3",
        f"{SITE}/privacy",
        f"{SITE}/privacy?lang=hi",
    ]
    assert _added(urls) == urls


def test_script_pages_keep_their_whole_query() -> None:
    urls = [f"{SITE}/index.php?route=a", f"{SITE}/index.php?route=b"]
    assert _added(urls) == urls


def test_contact_pages_keep_up_to_three_query_versions() -> None:
    """outbox.vc shows a different form per `/contact?tab=`."""
    urls = [f"{SITE}/contact?tab={tab}" for tab in "abcde"]
    assert _added(urls, priority=2) == urls[:3]


def test_www_and_bare_host_are_one_page() -> None:
    assert _added([f"{SITE}/about", "https://www.shop.example.in/about"]) == [f"{SITE}/about"]


def test_a_redirect_to_the_slash_version_is_still_followed() -> None:
    seen = SeenPages()
    seen.add(f"{SITE}/a", 6)
    assert seen.add(f"{SITE}/a/", 6, exact=True)
    assert not seen.add(f"{SITE}/a/", 6, exact=True)


# --- B4: spread the budget ------------------------------------------------------------


def _queue(urls: list[str], max_pages: int = 30) -> list[str]:
    plan = CrawlPlan(urls=(f"{SITE}/",), pages_found=1, priorities=(-1,), seen=frozenset())
    queue = CaptureQueue(plan, SITE, max_pages=max_pages)
    queue.add_links([(url, "") for url in urls])
    return list(queue)


def test_ten_product_pages_only_three_are_captured() -> None:
    captured = _queue([f"{SITE}/products/p{n}" for n in range(10)])
    assert len([url for url in captured if "/products/" in url]) == 3


def test_legal_pages_are_exempt_from_the_bucket_cap() -> None:
    legal = [f"{SITE}/pages/{name}" for name in ("privacy", "terms", "contact", "grievance")]
    assert set(legal) <= set(_queue(legal))


def test_single_html_pages_share_one_bucket_and_locales_are_skipped() -> None:
    assert crawler._template_bucket(f"{SITE}/a.html") == crawler._template_bucket(f"{SITE}/b.html")
    assert crawler._template_bucket(f"{SITE}/en-in/products/x") == "products"
    assert crawler._template_bucket(f"{SITE}/") is None


def test_account_and_cart_pages_rank_last() -> None:
    captured = _queue([f"{SITE}/account/orders", f"{SITE}/cart", f"{SITE}/about"])
    assert captured[-2:] == [f"{SITE}/account/orders", f"{SITE}/cart"] or captured[-2:] == [
        f"{SITE}/cart",
        f"{SITE}/account/orders",
    ]
    assert captured.index(f"{SITE}/about") < captured.index(f"{SITE}/cart")


def test_discovery_stops_fetching_a_full_bucket(serve_routes) -> None:
    links = "".join(f'<a href="/products/p{n}">p</a>' for n in range(10))
    routes = {"/": f"<html>{links}<a href='/privacy'>Privacy</a></html>", "/privacy": "x"}
    routes |= {f"/products/p{n}": "<html>product</html>" for n in range(10)}
    with serve_routes(routes) as origin:
        plan = _crawl(origin)

    assert len([url for url in plan.urls if "/products/" in url]) == 3
    assert plan.pages_found == 12  # the other 7 product pages still count as found


# --- B2: sitemaps ---------------------------------------------------------------------


def test_a_privacy_notice_listed_only_in_a_gzipped_child_sitemap_is_found(serve_routes) -> None:
    """robots.txt -> Sitemap: -> an index -> a .gz child listing an unlinked notice."""
    routes: dict = {"/": "<html>home, no links</html>", "/legal/privacy-notice": "<html>n</html>"}
    with serve_routes(routes) as origin:
        child = f"<urlset><url><loc>{origin}/legal/privacy-notice</loc></url></urlset>"
        routes["/robots.txt"] = (
            200,
            {"Content-Type": "text/plain"},
            f"User-agent: *\nSitemap: {origin}/sitemap_index.xml\n".encode(),
        )
        routes["/sitemap_index.xml"] = _xml(
            "<sitemapindex>"
            f"<sitemap><loc>{origin}/sitemap_products_1.xml</loc></sitemap>"
            f"<sitemap><loc>{origin}/sitemap_pages_1.xml.gz</loc></sitemap>"
            "</sitemapindex>"
        )
        routes["/sitemap_pages_1.xml.gz"] = (200, {}, gzip.compress(child.encode()))
        plan = _crawl(origin)

    assert f"{origin}/legal/privacy-notice" in plan.urls
    assert plan.notice_found


def _read(documents: dict[str, str | bytes], keep=lambda url: True) -> tuple[list[str], list[str]]:
    fetched: list[str] = []

    def fetch(url: str) -> bytes | None:
        fetched.append(url)
        body = documents.get(url)
        return body.encode() if isinstance(body, str) else body

    return sitemaps.find_legal_pages(list(documents)[:1], fetch, keep), fetched


def test_a_gzip_bomb_stops_at_five_megabytes() -> None:
    bomb = gzip.compress(b"<urlset>" + b" " * (50 * 1024 * 1024))
    assert len(sitemaps.unpack(bomb)) == sitemaps.MAX_UNPACKED_BYTES


def test_loc_on_another_origin_is_ignored_and_cdata_entities_are_read() -> None:
    def keep(url: str) -> bool:
        return url.startswith(SITE)

    seeds, _ = _read(
        {
            f"{SITE}/sitemap.xml": "<urlset><loc>https://evil.example/privacy</loc>"
            f"<loc><![CDATA[{SITE}/privacy?a=1&amp;b=2]]></loc></urlset>"
        },
        keep,
    )
    assert seeds == [f"{SITE}/privacy?a=1&b=2"]


def test_an_index_inside_an_index_is_not_followed() -> None:
    documents = {
        f"{SITE}/sitemap.xml": f"<sitemapindex><loc>{SITE}/inner.xml</loc></sitemapindex>",
        f"{SITE}/inner.xml": f"<sitemapindex><loc>{SITE}/deep.xml</loc></sitemapindex>",
        f"{SITE}/deep.xml": f"<urlset><loc>{SITE}/privacy</loc></urlset>",
    }
    seeds, fetched = _read(documents)
    assert seeds == []
    assert fetched == [f"{SITE}/sitemap.xml", f"{SITE}/inner.xml"]


def test_never_more_than_four_sitemap_fetches() -> None:
    children = "".join(f"<loc>{SITE}/page-sitemap{n}.xml</loc>" for n in range(10))
    documents: dict[str, str | bytes] = {
        f"{SITE}/sitemap.xml": f"<sitemapindex>{children}</sitemapindex>"
    }
    _, fetched = _read(documents)
    assert len(fetched) == sitemaps.MAX_SITEMAP_FETCHES


# --- B5: probe the usual notice addresses ---------------------------------------------


def test_an_unlinked_notice_at_a_usual_address_is_found_and_a_probe_404_is_not_broken(
    serve_routes,
) -> None:
    routes = {"/": "<html>home</html>", "/privacy": "<html>Our privacy notice</html>"}
    with serve_routes(routes) as origin:
        plan = _crawl(origin)

    assert plan.urls == (f"{origin}/", f"{origin}/privacy")
    assert plan.error_pages == ()  # /privacy-policy answered 404: never a broken link


def test_a_single_page_app_answering_every_address_is_not_a_notice(serve_routes) -> None:
    shell = "<html><div id=app></div></html>"
    routes = {path: shell for path in ("/", *crawler.NOTICE_PROBE_PATHS)}
    with serve_routes(routes) as origin:
        plan = _crawl(origin)

    assert plan.urls == (f"{origin}/",)


def test_no_probing_when_the_site_links_its_notice(serve_routes) -> None:
    routes = {"/": '<html><a href="/data-protection">x</a></html>', "/data-protection": "n"}
    with serve_routes(routes) as origin:
        plan = _crawl(origin)

    assert plan.notice_found
    assert plan.urls == (f"{origin}/", f"{origin}/data-protection")

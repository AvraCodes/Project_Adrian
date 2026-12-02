"""
Crawler tests.

Big picture: discovery must request robots.txt first, skip disallowed paths, prefer legal and
contact pages, cap the number of pages, and keep every discovered URL on the starting origin.
"""

from pathlib import Path

from adrian.scanner.crawler import crawl_site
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

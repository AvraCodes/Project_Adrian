"""
Sitemaps: a short way to the legal pages (M9 B2).

Big picture: many sites list their privacy, terms and contact pages only in a sitemap, with
no link a visitor (or our discovery) would follow. Before discovery walks the links, the
crawler asks us for those pages. We read at most a few sitemap files and hand back only the
legal, contact and grievance pages they list; we never use a sitemap to crawl the whole site.

Safety: a regex over `<loc>` (no XML parser, so no entity tricks), a cap on every download,
and a cap on how far a `.gz` file may grow when unpacked (a "gzip bomb" stops at 5 MB).

Input:  sitemap addresses (from robots.txt, else /sitemap.xml), a `fetch` function that
        downloads one through the checking proxy, and a `keep` test for page URLs.
Output: up to 8 page URLs that discovery adds to its queue (scanner/crawler.py).
"""

from __future__ import annotations

import html
import re
import zlib
from collections.abc import Callable

MAX_SITEMAP_FETCHES = 4
MAX_SITEMAP_BYTES = 2 * 1024 * 1024
MAX_UNPACKED_BYTES = 5 * 1024 * 1024
MAX_SEEDS = 8

LOC = re.compile(r"<loc>\s*(?:<!\[CDATA\[)?\s*(.*?)\s*(?:\]\]>)?\s*</loc>", re.I | re.S)
SITEMAP_LINE = re.compile(r"^\s*sitemap\s*:\s*(\S+)", re.I | re.M)
# Child sitemaps that list pages (Shopify `sitemap_pages_1.xml`, Yoast `page-sitemap.xml`,
# WordPress `wp-sitemap-posts-page-1.xml`) go first; lists of products, posts, images and
# the like never hold a privacy notice, so they are skipped.
PAGE_SITEMAP = re.compile(r"page", re.I)
SKIPPED_SITEMAP = re.compile(
    r"product|collection|blog|post|image|video|categor|tag|taxonom|author|user", re.I
)


def sitemaps_in_robots(robots_text: str) -> list[str]:
    """The `Sitemap:` addresses robots.txt lists, in file order."""
    return SITEMAP_LINE.findall(robots_text)


def find_legal_pages(
    sources: list[str],
    fetch: Callable[[str], bytes | None],
    keep: Callable[[str], bool],
) -> list[str]:
    """Read at most 4 sitemaps (one index level deep) and return up to 8 kept page URLs."""
    todo = [(url, False) for url in _page_sitemaps_first(sources)]
    seeds: list[str] = []
    fetches = 0
    while todo and fetches < MAX_SITEMAP_FETCHES and len(seeds) < MAX_SEEDS:
        url, is_child = todo.pop(0)
        fetches += 1
        raw = fetch(url)
        if raw is None:
            continue
        text = unpack(raw).decode("utf-8", errors="replace")
        locs = [html.unescape(loc) for loc in LOC.findall(text)]
        if "<sitemapindex" in text[:2048].lower():
            # An index lists more sitemaps. We follow one level only: an index inside an
            # index is ignored, so a looping or very deep tree costs nothing.
            if not is_child:
                todo = [(child, True) for child in _page_sitemaps_first(locs)] + todo
            continue
        for loc in locs:
            if loc not in seeds and keep(loc):
                seeds.append(loc)
    return seeds[:MAX_SEEDS]


def unpack(raw: bytes) -> bytes:
    """Unzip a `.gz` sitemap, never growing past 5 MB; other files are returned as they are."""
    if not raw.startswith(b"\x1f\x8b"):
        return raw
    try:
        # wbits=47 reads gzip or zlib headers; max_length is a real cap on the output.
        return zlib.decompressobj(wbits=47).decompress(raw, MAX_UNPACKED_BYTES)
    except zlib.error:
        return b""


def _page_sitemaps_first(urls: list[str]) -> list[str]:
    """Drop product/post/image sitemaps and put page sitemaps ahead of the rest."""
    # The file name only (a host like `pages.example.com` must not count as a page list).
    named = [(url, url.split("?", 1)[0].rstrip("/").rsplit("/", 1)[-1]) for url in urls]
    pages = [url for url, name in named if PAGE_SITEMAP.search(name)]
    others = [url for url, name in named if url not in pages and not SKIPPED_SITEMAP.search(name)]
    return pages + others

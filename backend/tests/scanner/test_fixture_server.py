"""
Fixture server tests.

Big picture: scanner integration tests use these static shops as local websites. The shared
pytest fixture binds an unused port so tests can serve a site without opening a public port.
"""

import re
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_fixture_site_is_served_from_a_random_local_port(serve_fixture_site) -> None:
    """A fixture folder is reachable over HTTP while its server context is open."""
    site_directory = REPO_ROOT / "fixtures" / "sites" / "bad-shop"

    with serve_fixture_site(site_directory) as base_url:
        response = httpx.get(f"{base_url}/index.html")

    assert response.status_code == 200
    assert "Bad Shop" in response.text
    assert Path(site_directory / "index.html").is_file()


def test_fixture_sites_have_their_pages_and_one_marked_violation_per_check() -> None:
    """The bad fixture has exactly one planted example for every check ID."""
    fixtures = REPO_ROOT / "fixtures" / "sites"
    expected_check_ids = {f"C{number:02d}" for number in range(1, 14)}

    # good-shop also has privacy-hi.html, the Hindi notice that is its compliant C13 example.
    for site_name, page_count in (("bad-shop", 6), ("good-shop", 7)):
        html_pages = list((fixtures / site_name).glob("*.html"))
        assert len(html_pages) == page_count

    planted_ids = re.findall(
        r"PLANTED: (C\d{2})",
        "\n".join(path.read_text() for path in (fixtures / "bad-shop").glob("*.html")),
    )
    assert set(planted_ids) == expected_check_ids
    assert len(planted_ids) == len(expected_check_ids)

"""
Tracker catalogue tests.

Big picture: recorded request URLs are matched against known tracker hosts by exact domain
or a real subdomain boundary, so similar-looking unrelated hostnames do not match.
"""

import pytest

from adrian.scanner.trackers import match_tracker, tracker_catalogue


def test_catalogue_includes_reference_meta_pixel_domain() -> None:
    tracker = match_tracker("https://connect.facebook.net/en_US/fbevents.js")

    assert tracker is not None
    assert tracker.company == "Meta"
    assert tracker.category == "advertising"


def test_tracker_matching_is_case_insensitive_and_checks_domain_boundaries() -> None:
    assert match_tracker("https://SUB.CONNECT.FACEBOOK.NET/pixel") == match_tracker(
        "https://connect.facebook.net/pixel"
    )
    assert match_tracker("https://notfacebook.com/tr") is None
    assert match_tracker("https://facebook.com.attacker.test/tr") is None


def test_catalogue_uses_only_supported_categories() -> None:
    assert len(tracker_catalogue()) >= 15
    assert {tracker.category for tracker in tracker_catalogue()} <= {
        "advertising",
        "analytics",
        "session_replay",
        "tag_manager",
    }


# QA B14: pixels seen before consent on Indian D2C sites. Each host is matched exactly or as
# a real subdomain of a specific tracking host.
@pytest.mark.parametrize(
    ("url", "company"),
    [
        ("https://a.quora.com/qevents.js", "Quora Pixel"),
        ("https://static.ads-twitter.com/uwt.js", "X (Twitter) Ads"),
        ("https://analytics.twitter.com/i/adsct", "X (Twitter) Ads"),
        ("https://bat.bing.com/bat.js", "Microsoft Advertising (Bing UET)"),
        ("https://ct.pinterest.com/v3/", "Pinterest Tag"),
        ("https://eu1.clevertap-prod.com/a", "CleverTap"),
        ("https://api2.branch.io/v1/open", "Branch"),
        ("https://alb.reddit.com/rp.gif", "Reddit Pixel"),
        ("https://static-cdn.trackier.com/tracker.js", "Trackier"),
        ("https://cdn.easyinsights.in/ei.js", "EasyInsights"),
        ("https://analytics.ahrefs.com/analytics.js", "Ahrefs Web Analytics"),
        ("https://pixel.wp.com/g.gif", "WordPress.com / Jetpack Stats"),
    ],
)
def test_catalogue_matches_b14_tracker_hosts(url: str, company: str) -> None:
    tracker = match_tracker(url)
    assert tracker is not None
    assert tracker.company == company


@pytest.mark.parametrize(
    "url",
    [
        "https://www.reddit.com/r/india",
        "https://www.bing.com/search?q=x",
        "https://i0.wp.com/example.com/photo.jpg",
        "https://www.pinterest.com/pin/1",
        "https://twitter.com/someone",
    ],
)
def test_ordinary_pages_of_the_same_companies_are_not_trackers(url: str) -> None:
    assert match_tracker(url) is None

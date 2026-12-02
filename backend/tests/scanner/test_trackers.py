"""
Tracker catalogue tests.

Big picture: recorded request URLs are matched against known tracker hosts by exact domain
or a real subdomain boundary, so similar-looking unrelated hostnames do not match.
"""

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

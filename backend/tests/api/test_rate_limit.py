"""
Tests for the per-visitor scan limit (`api/rate_limit.py`, ADR-0015).

Big picture: we drive the limiter with a fake clock, so we can prove the window is one
minute without the test actually waiting.
"""

from adrian.api.rate_limit import WINDOW_SECONDS, RateLimiter


def test_window_is_one_minute() -> None:
    assert WINDOW_SECONDS == 60.0


def test_requests_are_allowed_again_once_the_minute_has_passed() -> None:
    now = {"t": 1000.0}
    limiter = RateLimiter(clock=lambda: now["t"])

    assert [limiter.allow("1.2.3.4", limit=2) for _ in range(3)] == [True, True, False]

    now["t"] += 59.0  # still inside the minute
    assert limiter.allow("1.2.3.4", limit=2) is False

    now["t"] += 1.0  # the first two requests are now a minute old
    assert limiter.allow("1.2.3.4", limit=2) is True


def test_each_ip_has_its_own_count() -> None:
    limiter = RateLimiter(clock=lambda: 0.0)

    assert limiter.allow("1.1.1.1", limit=1) is True
    assert limiter.allow("1.1.1.1", limit=1) is False
    assert limiter.allow("2.2.2.2", limit=1) is True

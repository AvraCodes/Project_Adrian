"""
Per-visitor limit on starting scans.

Big picture: anyone can start a scan without logging in (ADR-0008), so one person could make
our servers hammer a site, or burn our capacity. We allow each client IP a fixed number of
`POST /api/scans` calls per rolling minute (10 by default: generous while we test, to be
tightened before public launch). The counts live only in this process's memory
(ADR-0015): no IP address is ever written to the database, which matters for a company that
sells privacy compliance. A restart resets the counts; that's acceptable for v1.

Every POST counts, even one that ends up reusing an existing scan: the limit protects the
API and the sites we scan, and counting before any work is done is the simplest honest rule.

Deploy note: the IP comes from `request.client.host`. Behind a reverse proxy that is the
proxy's address, so the deploy (M8) must pass the real client IP through a trusted header.
"""

import threading
import time
from collections import deque
from collections.abc import Callable

WINDOW_SECONDS = 60.0


class RateLimiter:
    """Sliding one-minute window of request times per IP; thread-safe and memory-bounded."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()  # sync endpoints run in a thread pool
        self._hits: dict[str, deque[float]] = {}

    def allow(self, ip: str, limit: int) -> bool:
        """Record one request from `ip`; False if it already made `limit` in the last minute."""
        now = self._clock()
        with self._lock:
            hits = self._hits.setdefault(ip, deque())
            # Forget requests older than the window, so memory stays small.
            while hits and hits[0] <= now - WINDOW_SECONDS:
                hits.popleft()
            if len(hits) >= limit:
                return False
            hits.append(now)
            self._forget_idle_ips(now)
            return True

    def _forget_idle_ips(self, now: float) -> None:
        """Drop IPs whose last request is older than the window (keeps the dict from growing)."""
        cutoff = now - WINDOW_SECONDS
        idle = [ip for ip, hits in self._hits.items() if not hits or hits[-1] <= cutoff]
        for ip in idle:
            del self._hits[ip]

    def reset(self) -> None:
        """Forget everything (used by tests)."""
        with self._lock:
            self._hits.clear()


# One limiter for the whole API process.
scan_rate_limiter = RateLimiter()

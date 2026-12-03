"""
Shared fixtures for scanner tests.

Big picture: scanner tests run real HTTP servers on localhost and, for browser tests, a real
Chromium. Nothing may leave the test machine, so tests that need a "public" site stub DNS
and the proxy's socket connect instead of touching the internet.

Fixtures:
- `chromium_available` lives in tests/conftest.py (the checks' acceptance test uses it too).
- `serve_routes` lives in tests/conftest.py (API tests use it too): a scriptable local web
  server for crawl and capture tests.
- `pinned_public_host`: makes `shop.test` look like a public host (8.8.8.8) whose traffic
  is quietly delivered to a local server, and records every upstream connection the proxy
  attempts. This lets tests run with the private-address flag OFF, like production.
"""

import ipaddress
from dataclasses import dataclass, field

import pytest

from adrian.scanner import egress_proxy, net_guard

PUBLIC_TEST_HOST = "shop.test"
PUBLIC_TEST_ADDRESS = "8.8.8.8"


@dataclass
class PinnedHost:
    """Where the pinned host's traffic goes, plus every upstream connect the proxy attempted."""

    # Tests may switch to e.g. `shop.localhost`, which Chromium treats as a secure context.
    host: str = PUBLIC_TEST_HOST
    public_address: str = PUBLIC_TEST_ADDRESS
    local_port: int | None = None
    attempts: list[tuple[str, int]] = field(default_factory=list)

    @property
    def origin(self) -> str:
        """The site's address as the scanner sees it (port 80, no local port visible)."""
        return f"http://{self.host}"

    def attempted(self, address: str) -> bool:
        """Did the proxy try to open a socket to this IP at all?"""
        return any(host == address for host, _port in self.attempts)


@pytest.fixture
def pinned_public_host(monkeypatch: pytest.MonkeyPatch) -> PinnedHost:
    """Make shop.test public-looking (8.8.8.8) and route its sockets to `local_port`."""
    pinned = PinnedHost()
    real_resolve_host = net_guard.resolve_host
    real_create_connection = egress_proxy.socket.create_connection

    def resolve(host: str) -> list[net_guard.IPAddress]:
        # The fixture host looks public; loopback names keep their real answers; every
        # other name gets a public address that the connect stub below refuses.
        if host == pinned.host:
            return [ipaddress.ip_address(pinned.public_address)]
        if host in {"127.0.0.1", "localhost"}:
            return real_resolve_host(host)
        return [ipaddress.ip_address("9.9.9.9")]

    def connect(address, *args, **kwargs):
        host, port = str(address[0]), int(address[1])
        pinned.attempts.append((host, port))
        if host == pinned.public_address and pinned.local_port is not None:
            return real_create_connection(("127.0.0.1", pinned.local_port), *args, **kwargs)
        if host in {"127.0.0.1", "::1"}:
            return real_create_connection(address, *args, **kwargs)
        raise OSError("offline test stub: no internet from tests")

    monkeypatch.setattr(net_guard, "resolve_host", resolve)
    monkeypatch.setattr(egress_proxy.socket, "create_connection", connect)
    return pinned

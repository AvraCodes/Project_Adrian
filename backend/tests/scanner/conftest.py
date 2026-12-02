"""
Shared fixtures for scanner tests.

Big picture: scanner tests run real HTTP servers on localhost and, for browser tests, a real
Chromium. Nothing may leave the test machine, so tests that need a "public" site stub DNS
and the proxy's socket connect instead of touching the internet.

Fixtures:
- `chromium_available`: skips browser tests when Chromium isn't installed. When the
  environment variable ADRIAN_REQUIRE_BROWSER is "1" (CI sets it), a missing Chromium is a
  test failure instead of a skip, so browser tests can never silently stop running.
- `serve_routes`: a tiny scriptable web server; each path maps to a status, headers and body,
  or to a function that writes its own (slow or odd) response. A plain string is HTML.
- `pinned_public_host`: makes `shop.test` look like a public host (8.8.8.8) whose traffic
  is quietly delivered to a local server, and records every upstream connection the proxy
  attempts. This lets tests run with the private-address flag OFF, like production.
"""

import ipaddress
import os
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest
from playwright.sync_api import sync_playwright

from adrian.scanner import egress_proxy, net_guard

# A route is an HTML string (served as 200 text/html), a fixed (status, headers, body)
# answer, or a function that writes the response itself, e.g. one byte per second.
RouteAnswer = str | tuple[int, dict[str, str], bytes] | Callable[[BaseHTTPRequestHandler], None]

PUBLIC_TEST_HOST = "shop.test"
PUBLIC_TEST_ADDRESS = "8.8.8.8"


@pytest.fixture(scope="session")
def chromium_available() -> None:
    """Run browser integration tests only when Chromium was installed (required in CI)."""
    with sync_playwright() as playwright:
        executable = Path(playwright.chromium.executable_path)
    if not executable.is_file():
        message = "Chromium is not installed in this environment"
        if os.environ.get("ADRIAN_REQUIRE_BROWSER") == "1":
            pytest.fail(f"{message}, but ADRIAN_REQUIRE_BROWSER=1 requires it")
        pytest.skip(message)


@pytest.fixture
def serve_routes() -> Callable[[dict[str, RouteAnswer]], AbstractContextManager[str]]:
    """Serve a dict of path -> answer on a random localhost port until the context exits."""

    @contextmanager
    def serve(routes: dict[str, RouteAnswer]) -> Iterator[str]:
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args: object) -> None:
                """Keep test output quiet."""

            def do_GET(self) -> None:
                """Answer from the routes table; unknown paths are a plain 404."""
                answer = routes.get(self.path.split("?", maxsplit=1)[0])
                if callable(answer):
                    answer(self)
                    return
                if isinstance(answer, str):
                    answer = (200, {"Content-Type": "text/html; charset=utf-8"}, answer.encode())
                status, headers, body = answer or (404, {}, b"not found")
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.daemon_threads = True
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()

    return serve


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

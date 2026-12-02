"""
Tests for the pinned, deadline-bound transport (`scanner/pinned_transport.py`, Q9).

Big picture: we start tiny HTTP servers on 127.0.0.1 and talk to them through the real
transport, with real sockets. The host names we use ("pinned.test", "rebind.test") don't
exist in DNS, so a successful request proves the connection went to the pinned address
without asking DNS. A server that sends its answer one byte at a time proves the deadline
is a true wall-clock limit, not a per-read one.
"""

import contextlib
import ipaddress
import socket
import threading
import time
from collections.abc import Callable, Iterator

import httpx
import pytest

from adrian.scanner import net_guard
from adrian.scanner.pinned_transport import PinnedBackend, build_transport
from adrian.scanner.urls import UnreachableSiteError, canonical_origin

LOCALHOST = ipaddress.ip_address("127.0.0.1")
OK_RESPONSE = b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"


def serve(handle: Callable[[socket.socket], None]) -> Iterator[int]:
    """Run a one-thread TCP server on 127.0.0.1; yield its port; stop it afterwards."""
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    listener.settimeout(0.2)
    stop = threading.Event()

    def loop() -> None:
        while not stop.is_set():
            try:
                connection, _ = listener.accept()
            except TimeoutError:
                continue
            with connection:
                connection.recv(4096)  # the request; we don't need to parse it
                # The client may hang up early, which is what some tests want.
                with contextlib.suppress(OSError):
                    handle(connection)

    thread = threading.Thread(target=loop, daemon=True)
    thread.start()
    yield listener.getsockname()[1]
    stop.set()
    thread.join()
    listener.close()


@pytest.fixture
def ok_server() -> Iterator[int]:
    yield from serve(lambda connection: connection.sendall(OK_RESPONSE))


@pytest.fixture
def slow_drip_server() -> Iterator[int]:
    """Sends one byte, goes quiet for 3 s (inside a 5 s per-read timeout), then the rest.

    A per-read timeout alone would wait the full 3 s; only a deadline that caps each single
    wait stops at the 0.5 s budget the tests use.
    """

    def drip(connection: socket.socket) -> None:
        connection.sendall(OK_RESPONSE[:1])
        time.sleep(3)
        connection.sendall(OK_RESPONSE[1:])

    yield from serve(drip)


def test_connects_to_the_pinned_address_without_dns(ok_server: int) -> None:
    backend = PinnedBackend(deadline=time.monotonic() + 5)
    backend.pins["pinned.test"] = [LOCALHOST]

    with httpx.Client(transport=build_transport(backend)) as client:
        response = client.get(f"http://pinned.test:{ok_server}/")

    assert response.status_code == 200


def test_unpinned_host_is_refused(ok_server: int) -> None:
    backend = PinnedBackend(deadline=time.monotonic() + 5)

    with (
        httpx.Client(transport=build_transport(backend)) as client,
        pytest.raises(httpx.ConnectError, match="not checked"),
    ):
        client.get(f"http://127.0.0.1:{ok_server}/")


def test_deadline_cuts_a_slow_drip_response(slow_drip_server: int) -> None:
    backend = PinnedBackend(deadline=time.monotonic() + 0.5)
    backend.pins["pinned.test"] = [LOCALHOST]
    started = time.monotonic()

    with (
        httpx.Client(transport=build_transport(backend), timeout=5) as client,
        pytest.raises(httpx.TimeoutException),
    ):
        client.get(f"http://pinned.test:{slow_drip_server}/")

    # The 3 s silence is within the 5 s per-read timeout, yet we stop at the 0.5 s deadline.
    assert time.monotonic() - started < 1.5


def test_canonical_origin_ignores_a_second_dns_answer(
    ok_server: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DNS rebinding: the first lookup (the guard's check) says 127.0.0.1, every later one
    # says 10.0.0.5. We must connect to the checked address and never look again.
    answers = iter([[LOCALHOST]])
    lookups: list[str] = []

    def rebinding_dns(host: str) -> list[net_guard.IPAddress]:
        lookups.append(host)
        return next(answers, [ipaddress.ip_address("10.0.0.5")])

    monkeypatch.setattr(net_guard, "resolve_host", rebinding_dns)

    origin = canonical_origin(f"http://rebind.test:{ok_server}/", True, "AdrianBot/test")

    assert origin == f"http://rebind.test:{ok_server}"
    assert lookups == ["rebind.test"]  # exactly one lookup: the one the guard checked


def test_canonical_origin_gives_up_on_a_slow_drip_within_the_budget(
    slow_drip_server: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(net_guard, "resolve_host", lambda _host: [LOCALHOST])
    started = time.monotonic()

    with pytest.raises(UnreachableSiteError):
        canonical_origin(
            f"http://slow.test:{slow_drip_server}/", True, "AdrianBot/test", total_timeout_s=0.5
        )

    assert time.monotonic() - started < 1.5

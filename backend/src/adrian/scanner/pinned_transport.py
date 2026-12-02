"""
An HTTP transport that connects only to addresses the network guard has already checked,
and never runs past one fixed deadline.

Big picture: the API's canonical-origin step (`scanner/urls.py`) contacts a stranger's
server while a visitor waits. Two problems with a plain httpx client (found in the M1
review, Q9):

1. DNS rebinding. We check a hostname's addresses, then httpx would look the name up
   *again* when it connects, and a hostile DNS server could answer "10.0.0.5" the second
   time. Here the caller "pins" each hostname to the addresses it checked, and the
   connection goes straight to one of those, with no second lookup. TLS and the Host
   header still use the real hostname, so certificates are verified as normal.
2. Slow drip. httpx timeouts apply to each read, so a server sending one byte every few
   seconds could keep us waiting far past our budget. Here every connect, read, write and
   TLS handshake is given at most the time left until the deadline, so the whole exchange
   really ends by then.

This sits on httpcore's documented network-backend hook. httpx has no public way to pass
a backend in, so `build_transport` swaps the connection pool of an `httpx.HTTPTransport`.
`tests/scanner/test_pinned_transport.py` would fail if a future httpx changed that.

Used by: scanner/urls.py (canonical_origin). The browser has its own guard, the egress
proxy (ADR-0018).
"""

import ssl
import time
from collections.abc import Callable, Iterable

import httpcore
import httpx

from adrian.scanner.net_guard import IPAddress


class _DeadlineStream(httpcore.NetworkStream):
    """A socket wrapper that never waits past the shared deadline."""

    def __init__(
        self, inner: httpcore.NetworkStream, deadline: float, clock: Callable[[], float]
    ) -> None:
        self._inner = inner
        self._deadline = deadline
        self._clock = clock

    def _time_left(self, timeout: float | None, error: type[Exception]) -> float:
        """The smaller of the caller's timeout and the time until the deadline."""
        left = self._deadline - self._clock()
        if left <= 0:
            raise error("total deadline reached")
        return left if timeout is None else min(timeout, left)

    def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        return self._inner.read(max_bytes, self._time_left(timeout, httpcore.ReadTimeout))

    def write(self, buffer: bytes, timeout: float | None = None) -> None:
        self._inner.write(buffer, self._time_left(timeout, httpcore.WriteTimeout))

    def close(self) -> None:
        self._inner.close()

    def start_tls(
        self,
        ssl_context: ssl.SSLContext,
        server_hostname: str | None = None,
        timeout: float | None = None,
    ) -> httpcore.NetworkStream:
        tls = self._inner.start_tls(
            ssl_context, server_hostname, self._time_left(timeout, httpcore.ConnectTimeout)
        )
        return _DeadlineStream(tls, self._deadline, self._clock)

    def get_extra_info(self, info: str) -> object:
        return self._inner.get_extra_info(info)


class PinnedBackend(httpcore.NetworkBackend):
    """Opens connections only to pinned (already checked) addresses, within the deadline.

    `pins` maps a hostname (as it appears in the URL, lower-case) to its checked addresses.
    The caller fills it in before each request; an unpinned host is refused (fail closed).
    """

    def __init__(self, deadline: float, clock: Callable[[], float] = time.monotonic) -> None:
        self.pins: dict[str, list[IPAddress]] = {}
        self._deadline = deadline
        self._clock = clock
        self._sockets = httpcore.SyncBackend()

    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Iterable[httpcore.SOCKET_OPTION] | None = None,
    ) -> httpcore.NetworkStream:
        addresses = self.pins.get(host.lower())
        if not addresses:
            raise httpcore.ConnectError(f"{host!r} was not checked by the network guard")

        # A name can have several checked addresses (often IPv6 and IPv4). Try them in
        # order, the way a normal client would, but never one we didn't check.
        last_error: Exception = httpcore.ConnectError(f"no address for {host!r}")
        for address in addresses:
            left = self._deadline - self._clock()
            if left <= 0:
                raise httpcore.ConnectTimeout("total deadline reached")
            try:
                inner = self._sockets.connect_tcp(
                    str(address),
                    port,
                    timeout=left if timeout is None else min(timeout, left),
                    local_address=local_address,
                    socket_options=socket_options,
                )
            except (httpcore.ConnectError, httpcore.ConnectTimeout) as err:
                last_error = err
                continue
            return _DeadlineStream(inner, self._deadline, self._clock)
        raise last_error

    def connect_unix_socket(
        self,
        path: str,
        timeout: float | None = None,
        socket_options: Iterable[httpcore.SOCKET_OPTION] | None = None,
    ) -> httpcore.NetworkStream:
        raise httpcore.ConnectError("unix sockets are never allowed")

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)


def build_transport(backend: PinnedBackend) -> httpx.HTTPTransport:
    """An httpx transport whose every connection goes through `backend`."""
    # Start from httpx's normal transport (certificate checks on, no environment proxies)
    # and replace only its connection pool, so all of httpx's request handling still applies.
    transport = httpx.HTTPTransport(trust_env=False)
    transport._pool = httpcore.ConnectionPool(  # noqa: SLF001 (see header comment)
        ssl_context=httpx.create_ssl_context(trust_env=False),
        network_backend=backend,
    )
    return transport

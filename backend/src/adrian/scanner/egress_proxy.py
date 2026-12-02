"""
Checking HTTP/HTTPS forward proxy for scanner browser traffic.

Big picture: Chromium must not resolve site names itself because DNS can change after a
Python check. This local proxy resolves each destination once, checks every returned IP
with net_guard, and opens the socket to one of those exact checked IPs. HTTPS uses CONNECT.
Chromium also sends WebSockets (ws:// and wss://) through CONNECT, so they are tunnelled only
after the same resolve-and-check step; nothing reaches a blocked address.
"""

from __future__ import annotations

import select
import socket
import threading
from collections.abc import Sequence
from contextlib import suppress
from ipaddress import IPv4Address, IPv6Address
from urllib.parse import urlsplit

from adrian.scanner import net_guard
from adrian.scanner.net_guard import BlockedTargetError, InvalidUrlError, UrlTarget

IPAddress = IPv4Address | IPv6Address
HEADER_LIMIT_BYTES = 64 * 1024
BODY_CHUNK_BYTES = 64 * 1024
SOCKET_TIMEOUT_SECONDS = 30.0


class EgressProxy:
    """Small threaded forward proxy bound only to loopback on an ephemeral port."""

    def __init__(self, allow_private: bool, socket_timeout: float = SOCKET_TIMEOUT_SECONDS) -> None:
        self.allow_private = allow_private
        self.socket_timeout = socket_timeout
        self._listener: socket.socket | None = None
        self._accept_thread: threading.Thread | None = None
        self._stopped = threading.Event()
        self._lock = threading.Lock()
        self._active_sockets: set[socket.socket] = set()
        self._worker_threads: set[threading.Thread] = set()
        self.port: int | None = None

    @property
    def url(self) -> str:
        """The local URL Chromium uses as its HTTP and HTTPS proxy."""
        if self.port is None:
            raise RuntimeError("egress proxy is not running")
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> EgressProxy:
        """Bind the proxy and start its accept loop; safe to call once per scan."""
        if self._listener is not None:
            raise RuntimeError("egress proxy is already running")
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("127.0.0.1", 0))
        listener.listen(64)
        listener.settimeout(0.25)
        self._listener = listener
        self.port = int(listener.getsockname()[1])
        self._accept_thread = threading.Thread(target=self._accept_connections, daemon=True)
        self._accept_thread.start()
        return self

    def stop(self) -> None:
        """Close the listener and active sockets so the worker can shut down cleanly."""
        self._stopped.set()
        listener, self._listener = self._listener, None
        if listener is not None:
            listener.close()
        with self._lock:
            active_sockets = tuple(self._active_sockets)
            workers = tuple(self._worker_threads)
        for active_socket in active_sockets:
            self._close_socket(active_socket)
        if self._accept_thread is not None:
            self._accept_thread.join(timeout=2)
            self._accept_thread = None
        for worker in workers:
            worker.join(timeout=2)
        self.port = None

    def __enter__(self) -> EgressProxy:
        return self.start()

    def __exit__(self, *_: object) -> None:
        self.stop()

    def _accept_connections(self) -> None:
        """Give each browser connection its own short-lived worker thread."""
        while not self._stopped.is_set():
            listener = self._listener
            if listener is None:
                return
            try:
                client, _address = listener.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            client.settimeout(self.socket_timeout)
            worker = threading.Thread(target=self._handle_connection, args=(client,), daemon=True)
            with self._lock:
                self._active_sockets.add(client)
                self._worker_threads.add(worker)
            worker.start()

    def _handle_connection(self, client: socket.socket) -> None:
        """Handle one HTTP proxy request or establish a checked HTTPS tunnel."""
        upstream: socket.socket | None = None
        try:
            request_line, headers, buffered = self._read_headers(client)
            method, target, _version = self._parse_request_line(request_line)
            if method.upper() == "CONNECT":
                host, port = self._parse_connect_target(target)
                upstream = self._connect_checked(host, port)
                with self._lock:
                    self._active_sockets.add(upstream)
                client.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                self._tunnel(client, upstream, buffered)
            else:
                upstream = self._forward_http(client, method, target, headers, buffered)
        except BlockedTargetError:
            self._send_error(client, 403, "Forbidden")
        except (InvalidUrlError, ValueError, UnicodeError):
            self._send_error(client, 403, "Forbidden")
        except (OSError, TimeoutError):
            self._send_error(client, 502, "Bad Gateway")
        finally:
            if upstream is not None:
                self._forget_and_close(upstream)
            self._forget_and_close(client)
            current = threading.current_thread()
            with self._lock:
                self._worker_threads.discard(current)

    def _forward_http(
        self,
        client: socket.socket,
        method: str,
        request_target: str,
        headers: list[bytes],
        buffered: bytes,
    ) -> socket.socket:
        """Forward one absolute-form HTTP request and close both sides after its response."""
        target = net_guard.parse_url(request_target, self.allow_private)
        if target.scheme != "http":
            raise InvalidUrlError(f"proxy does not accept {target.scheme!r} request targets")
        upstream = self._connect_checked(target.host, target.port)
        with self._lock:
            self._active_sockets.add(upstream)

        content_length, chunked = self._request_body_length(headers)
        if content_length > 16 * 1024 * 1024:
            self._forget_and_close(upstream)
            raise InvalidUrlError("request body exceeds proxy limit")
        try:
            outgoing = self._origin_form(target, method, headers, request_target)
            upstream.sendall(outgoing)
            self._send_request_body(client, upstream, buffered, content_length, chunked)
            upstream.shutdown(socket.SHUT_WR)
            while True:
                response_bytes = upstream.recv(BODY_CHUNK_BYTES)
                if not response_bytes:
                    break
                client.sendall(response_bytes)
            return upstream
        except Exception:
            self._forget_and_close(upstream)
            raise

    def _connect_checked(self, host: str, port: int) -> socket.socket:
        """Connect to a checked numeric address without asking DNS to resolve it again."""
        addresses = net_guard.resolve_and_check_host(host, port, self.allow_private)
        last_error: OSError | None = None
        for address in addresses:
            try:
                return socket.create_connection((str(address), port), timeout=self.socket_timeout)
            except OSError as error:
                last_error = error
        if last_error is not None:
            raise last_error
        raise InvalidUrlError(f"host {host!r} resolved to no addresses")

    def _parse_connect_target(self, authority: str) -> tuple[str, int]:
        """Turn Chromium's `host:port` CONNECT target into checked HTTPS connection data."""
        target = net_guard.parse_url(f"https://{authority}/", self.allow_private)
        return target.host, target.port

    def _read_headers(self, client: socket.socket) -> tuple[bytes, list[bytes], bytes]:
        """Read a bounded header block and retain any bytes already read from its body."""
        request = bytearray()
        marker = b"\r\n\r\n"
        while marker not in request:
            if len(request) >= HEADER_LIMIT_BYTES:
                raise InvalidUrlError("proxy request headers are too large")
            chunk = client.recv(min(4096, HEADER_LIMIT_BYTES - len(request)))
            if not chunk:
                raise InvalidUrlError("incomplete proxy request headers")
            request.extend(chunk)
        header_bytes, buffered = bytes(request).split(marker, maxsplit=1)
        lines = header_bytes.split(b"\r\n")
        if not lines or not lines[0]:
            raise InvalidUrlError("missing proxy request line")
        return lines[0], lines[1:], buffered

    def _parse_request_line(self, request_line: bytes) -> tuple[str, str, str]:
        """Require the three normal HTTP request-line fields."""
        try:
            method, target, version = request_line.decode("ascii").split(" ", maxsplit=2)
        except (UnicodeDecodeError, ValueError) as error:
            raise InvalidUrlError("malformed proxy request line") from error
        if not method or not target or not version.startswith("HTTP/"):
            raise InvalidUrlError("malformed proxy request line")
        return method, target, version

    def _request_body_length(self, headers: Sequence[bytes]) -> tuple[int, bool]:
        """Read content length or chunked framing without retaining any form values."""
        lengths: set[int] = set()
        chunked = False
        for line in headers:
            name, separator, value = line.partition(b":")
            if not separator:
                raise InvalidUrlError("malformed proxy header")
            header_name = name.strip().lower()
            if header_name == b"content-length":
                try:
                    lengths.add(int(value.strip()))
                except ValueError as error:
                    raise InvalidUrlError("invalid content length") from error
            if header_name == b"transfer-encoding" and b"chunked" in value.lower():
                chunked = True
        if len(lengths) > 1 or any(length < 0 for length in lengths):
            raise InvalidUrlError("conflicting content lengths")
        if chunked and lengths:
            raise InvalidUrlError("both content length and chunked encoding were supplied")
        return next(iter(lengths), 0), chunked

    def _send_request_body(
        self,
        client: socket.socket,
        upstream: socket.socket,
        buffered: bytes,
        content_length: int,
        chunked: bool,
    ) -> None:
        """Stream the already-buffered body and the remaining bytes straight to the site."""
        if chunked:
            self._copy_chunked_body(client, upstream, buffered)
        elif content_length:
            self._copy_fixed_body(client, upstream, buffered, content_length)

    def _copy_fixed_body(
        self, client: socket.socket, upstream: socket.socket, buffered: bytes, length: int
    ) -> None:
        """Copy exactly a bounded content-length body without storing it on disk."""
        remaining = length
        if buffered:
            first = buffered[:remaining]
            upstream.sendall(first)
            remaining -= len(first)
        while remaining:
            chunk = client.recv(min(BODY_CHUNK_BYTES, remaining))
            if not chunk:
                raise InvalidUrlError("incomplete proxy request body")
            upstream.sendall(chunk)
            remaining -= len(chunk)

    def _copy_chunked_body(
        self, client: socket.socket, upstream: socket.socket, buffered: bytes
    ) -> None:
        """Copy chunk framing and bytes with a total size cap."""
        pending = bytearray(buffered)
        copied = 0
        while True:
            line = self._read_line(client, pending)
            upstream.sendall(line)
            try:
                chunk_size = int(line.split(b";", maxsplit=1)[0].strip(), 16)
            except ValueError as error:
                raise InvalidUrlError("invalid chunked request body") from error
            if chunk_size == 0:
                while True:
                    trailer = self._read_line(client, pending)
                    upstream.sendall(trailer)
                    if trailer == b"\r\n":
                        return
            copied += chunk_size
            if copied > 16 * 1024 * 1024:
                raise InvalidUrlError("request body exceeds proxy limit")
            self._copy_exact(client, upstream, pending, chunk_size + 2)

    def _read_line(self, client: socket.socket, pending: bytearray) -> bytes:
        """Read one bounded CRLF line, preserving bytes after it for the next read."""
        while b"\r\n" not in pending:
            if len(pending) > 8192:
                raise InvalidUrlError("proxy body line is too large")
            chunk = client.recv(BODY_CHUNK_BYTES)
            if not chunk:
                raise InvalidUrlError("incomplete chunked request body")
            pending.extend(chunk)
        end = pending.index(b"\r\n") + 2
        line = bytes(pending[:end])
        del pending[:end]
        return line

    def _copy_exact(
        self, client: socket.socket, upstream: socket.socket, pending: bytearray, length: int
    ) -> None:
        """Copy an exact number of bytes from the body buffer and then the client socket."""
        while len(pending) < length:
            chunk = client.recv(min(BODY_CHUNK_BYTES, length - len(pending)))
            if not chunk:
                raise InvalidUrlError("incomplete chunked request body")
            pending.extend(chunk)
        upstream.sendall(pending[:length])
        del pending[:length]

    def _tunnel(self, client: socket.socket, upstream: socket.socket, buffered: bytes) -> None:
        """Pass encrypted HTTPS bytes between Chromium and its checked IP connection."""
        if buffered:
            upstream.sendall(buffered)
        while True:
            readable, _, _ = select.select([client, upstream], [], [], self.socket_timeout)
            if not readable:
                return
            for source in readable:
                data = source.recv(BODY_CHUNK_BYTES)
                if not data:
                    return
                destination = upstream if source is client else client
                destination.sendall(data)

    def _send_error(self, client: socket.socket, status_code: int, reason: str) -> None:
        """Return a short proxy error without revealing the blocked host or address."""
        with suppress(OSError):
            body = f"{status_code} {reason}\n".encode("ascii")
            response = (
                f"HTTP/1.1 {status_code} {reason}\r\n"
                f"Content-Length: {len(body)}\r\n"
                "Connection: close\r\n\r\n"
            ).encode("ascii") + body
            client.sendall(response)

    def _forget_and_close(self, active_socket: socket.socket) -> None:
        """Remove an active socket from shutdown tracking and close it once."""
        with self._lock:
            self._active_sockets.discard(active_socket)
        self._close_socket(active_socket)

    @staticmethod
    def _close_socket(active_socket: socket.socket) -> None:
        """Close a socket without allowing cleanup errors to mask the request result."""
        with suppress(OSError):
            active_socket.shutdown(socket.SHUT_RDWR)
        with suppress(OSError):
            active_socket.close()

    def _origin_form(
        self, target: UrlTarget, method: str, headers: Sequence[bytes], request_target: str
    ) -> bytes:
        """Build an origin-form request and remove proxy-only or hop-by-hop headers."""
        original = urlsplit(request_target)
        path = original.path or "/"
        if original.query:
            path = f"{path}?{original.query}"
        kept_headers = [
            line
            for line in headers
            if line.partition(b":")[0].strip().lower()
            not in {b"connection", b"proxy-connection", b"proxy-authorization"}
        ]
        host_header = f"Host: {target.host}:{target.port}".encode("ascii")
        if not any(line.partition(b":")[0].strip().lower() == b"host" for line in kept_headers):
            kept_headers.append(host_header)
        lines = [f"{method} {path} HTTP/1.1".encode("ascii"), *kept_headers, b"Connection: close"]
        return b"\r\n".join(lines) + b"\r\n\r\n"

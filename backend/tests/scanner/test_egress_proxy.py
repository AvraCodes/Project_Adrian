"""
Checking proxy tests.

Big picture: browser traffic must connect only to an address that the proxy resolved and
checked once. These tests use a local fixture server and never contact public test hosts.
"""

import ipaddress
import socket
import threading
from pathlib import Path

import httpx
import pytest

from adrian.scanner import egress_proxy, net_guard
from adrian.scanner.egress_proxy import EgressProxy

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_dns_rebinding_cannot_change_the_connected_address(
    monkeypatch: pytest.MonkeyPatch, serve_fixture_site
) -> None:
    """A public answer is pinned; the resolver's later private answer is never consulted."""
    fixture_folder = REPO_ROOT / "fixtures" / "sites" / "good-shop"
    real_create_connection = socket.create_connection
    resolved_hosts: list[str] = []
    attempted_addresses: list[tuple[str, int]] = []

    def rebinding_resolver(host: str) -> list[net_guard.IPAddress]:
        resolved_hosts.append(host)
        answer = "8.8.8.8" if len(resolved_hosts) == 1 else "10.0.0.1"
        return [ipaddress.ip_address(answer)]

    monkeypatch.setattr(net_guard, "resolve_host", rebinding_resolver)

    with serve_fixture_site(fixture_folder) as fixture_origin:
        fixture_port = int(fixture_origin.rsplit(":", maxsplit=1)[1])

        def connect_to_fixture(address, *args, **kwargs):
            address_text = str(address[0])
            if address_text in {"8.8.8.8", "10.0.0.1"}:
                attempted_addresses.append((address_text, int(address[1])))
            if address_text == "8.8.8.8":
                return real_create_connection(("127.0.0.1", fixture_port), *args, **kwargs)
            return real_create_connection(address, *args, **kwargs)

        monkeypatch.setattr(egress_proxy.socket, "create_connection", connect_to_fixture)
        with (
            EgressProxy(allow_private=False) as proxy,
            httpx.Client(proxy=proxy.url, trust_env=False) as client,
        ):
            response = client.get("http://rebinding.example.test/index.html")

    assert response.status_code == 200
    assert "Good Shop" in response.text
    assert resolved_hosts == ["rebinding.example.test"]
    assert attempted_addresses == [("8.8.8.8", 80)]


def test_connect_tunnel_uses_one_checked_dns_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    """HTTPS CONNECT also opens its tunnel to the checked address without a second lookup."""
    real_create_connection = socket.create_connection
    resolved_hosts: list[str] = []
    attempted_addresses: list[tuple[str, int]] = []
    echo_listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    echo_listener.bind(("127.0.0.1", 0))
    echo_listener.listen(1)
    echo_port = int(echo_listener.getsockname()[1])

    def echo_once() -> None:
        with echo_listener.accept()[0] as connection:
            connection.sendall(connection.recv(5))

    echo_thread = threading.Thread(target=echo_once, daemon=True)
    echo_thread.start()

    def rebinding_resolver(host: str) -> list[net_guard.IPAddress]:
        resolved_hosts.append(host)
        answer = "8.8.8.8" if len(resolved_hosts) == 1 else "10.0.0.1"
        return [ipaddress.ip_address(answer)]

    monkeypatch.setattr(net_guard, "resolve_host", rebinding_resolver)

    def connect_to_echo(address, *args, **kwargs):
        attempted_addresses.append((str(address[0]), int(address[1])))
        if str(address[0]) == "8.8.8.8":
            return real_create_connection(("127.0.0.1", echo_port), *args, **kwargs)
        return real_create_connection(address, *args, **kwargs)

    monkeypatch.setattr(egress_proxy.socket, "create_connection", connect_to_echo)
    with EgressProxy(allow_private=False) as proxy:
        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client.connect(("127.0.0.1", proxy.port))
        client.sendall(b"CONNECT rebinding.example.test:443 HTTP/1.1\r\n\r\n")
        response = client.recv(1024)
        assert response.startswith(b"HTTP/1.1 200 Connection Established")
        client.sendall(b"hello")
        assert client.recv(5) == b"hello"
        client.close()
    echo_thread.join(timeout=2)
    echo_listener.close()

    assert resolved_hosts == ["rebinding.example.test"]
    assert attempted_addresses == [("8.8.8.8", 443)]


def test_proxy_checks_every_dns_answer_before_connecting(monkeypatch: pytest.MonkeyPatch) -> None:
    """A hostname with one private answer is refused before its public answer is used."""
    real_create_connection = socket.create_connection
    attempted_addresses: list[tuple[str, int]] = []

    def mixed_resolver(_host: str) -> list[net_guard.IPAddress]:
        return [ipaddress.ip_address("8.8.8.8"), ipaddress.ip_address("10.0.0.1")]

    def record_upstream(address, *args, **kwargs):
        address_text = str(address[0])
        if address_text == "127.0.0.1":
            return real_create_connection(address, *args, **kwargs)
        attempted_addresses.append((address_text, int(address[1])))
        raise AssertionError("a mixed public/private DNS answer must be refused")

    monkeypatch.setattr(net_guard, "resolve_host", mixed_resolver)
    monkeypatch.setattr(egress_proxy.socket, "create_connection", record_upstream)
    with (
        EgressProxy(allow_private=False) as proxy,
        httpx.Client(proxy=proxy.url, trust_env=False) as client,
    ):
        response = client.get("http://mixed.example.test/")

    assert response.status_code == 403
    assert attempted_addresses == []


@pytest.mark.parametrize(
    "proxy_request",
    [
        b"CONNECT 169.254.169.254:443 HTTP/1.1\r\nHost: 169.254.169.254:443\r\n\r\n",
        b"CONNECT 10.0.0.1:443 HTTP/1.1\r\nHost: 10.0.0.1:443\r\n\r\n",
    ],
)
def test_proxy_refuses_private_https_and_websocket_tunnels(
    proxy_request: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Metadata and private WSS targets are rejected before any upstream socket is opened."""
    attempted_addresses: list[tuple[str, int]] = []

    def record_upstream(address, *args, **kwargs):
        attempted_addresses.append((str(address[0]), int(address[1])))
        raise AssertionError("a private destination must never be connected")

    monkeypatch.setattr(egress_proxy.socket, "create_connection", record_upstream)
    with EgressProxy(allow_private=False) as proxy:
        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client.connect(("127.0.0.1", proxy.port))
        client.sendall(proxy_request)
        response = client.recv(1024)
        client.close()

    assert response.startswith(b"HTTP/1.1 403 Forbidden")
    assert attempted_addresses == []


def test_proxy_refuses_plain_websocket_scheme_to_private_host() -> None:
    """Unencrypted WebSocket proxy requests are refused rather than sent directly."""
    with EgressProxy(allow_private=False) as proxy:
        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client.connect(("127.0.0.1", proxy.port))
        client.sendall(
            b"GET ws://10.0.0.1/socket HTTP/1.1\r\n"
            b"Host: 10.0.0.1\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n\r\n"
        )
        response = client.recv(1024)
        client.close()

    assert response.startswith(b"HTTP/1.1 403 Forbidden")

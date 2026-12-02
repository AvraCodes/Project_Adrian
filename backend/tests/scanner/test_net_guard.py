"""
Tests for the network guard (`scanner/net_guard.py`, ADR-0010).

Big picture: this is Adrian's SSRF protection, so we try every trick we know for reaching a
private or internal address (loopback, cloud metadata, CGNAT, IPv6 forms, odd IPv4
spellings, DNS answers that mix public and private IPs) and check each one is refused.
No real DNS: an autouse fixture replaces `resolve_host` with a fake table.
"""

import ipaddress

import pytest

from adrian.scanner import net_guard
from adrian.scanner.net_guard import (
    BlockedTargetError,
    InvalidUrlError,
    check_host,
    check_url,
    is_ip_allowed,
)

PUBLIC_IP = "93.184.215.14"

# What our fake DNS answers for each hostname. Anything else "does not exist".
FAKE_DNS: dict[str, list[str]] = {
    "example.com": [PUBLIC_IP],
    "localhost": ["127.0.0.1", "::1"],
    "mixed.example": [PUBLIC_IP, "10.0.0.5"],
    "internal.example": ["192.168.1.10"],
    "v6only.example": ["2606:2800:21f:cb07:6820:80da:af6b:8b2c"],
}


@pytest.fixture(autouse=True)
def fake_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    """Swap real DNS for FAKE_DNS so tests are offline and deterministic."""

    def fake_resolve(host: str) -> list[net_guard.IPAddress]:
        if host not in FAKE_DNS:
            raise OSError(f"fake DNS: no such host {host}")
        return [ipaddress.ip_address(ip) for ip in FAKE_DNS[host]]

    monkeypatch.setattr(net_guard, "resolve_host", fake_resolve)


# --- is_ip_allowed -------------------------------------------------------------------


@pytest.mark.parametrize(
    "ip",
    [
        "127.0.0.1",  # loopback
        "127.255.0.1",
        "10.0.0.1",  # private
        "172.16.0.1",
        "172.31.255.255",
        "192.168.1.1",
        "169.254.169.254",  # cloud metadata endpoint (link-local)
        "100.64.0.1",  # carrier-grade NAT
        "100.127.255.254",
        "0.0.0.0",  # unspecified
        "0.1.2.3",
        "192.0.0.1",
        "198.18.0.1",  # benchmarking
        "224.0.0.1",  # multicast
        "233.252.0.1",  # "global" multicast is still multicast
        "240.0.0.1",  # reserved
        "255.255.255.255",  # broadcast
        "::1",  # IPv6 loopback
        "::",  # IPv6 unspecified
        "fe80::1",  # IPv6 link-local
        "fc00::1",  # IPv6 unique local
        "fd12:3456::1",
        "fec0::1",  # old site-local
        "ff02::1",  # IPv6 multicast
        "ff0e::1",
        "::ffff:127.0.0.1",  # IPv4-mapped loopback
        "::ffff:10.0.0.1",  # IPv4-mapped private
        "::ffff:169.254.169.254",
        "::127.0.0.1",  # deprecated IPv4-compatible form
        "64:ff9b::a00:1",  # NAT64 wrapping 10.0.0.1
        "64:ff9b::808:808",  # NAT64 wrapping a public IP: refused too (can't trust it)
        "2002:a00:1::",  # 6to4 wrapping 10.0.0.1
        "2002:7f00:1::",  # 6to4 wrapping 127.0.0.1
        "2001:0:4136:e378:8000:63bf:3fff:fdd2",  # Teredo
        "2001:db8::1",  # documentation range
    ],
)
def test_blocked_ips(ip: str) -> None:
    assert is_ip_allowed(ipaddress.ip_address(ip)) is False


@pytest.mark.parametrize(
    "ip", [PUBLIC_IP, "8.8.8.8", "1.1.1.1", "::ffff:8.8.8.8", "2606:4700:4700::1111"]
)
def test_public_ips_allowed(ip: str) -> None:
    assert is_ip_allowed(ipaddress.ip_address(ip)) is True


# --- check_url: addresses -------------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost/",
        "http://127.0.0.1/",
        "http://10.1.2.3/",
        "http://172.16.0.1/",
        "http://192.168.0.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://100.64.0.1/",
        "http://0.0.0.0/",
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",
        "http://[fe80::1]/",
        "http://[fc00::1]/",
        "http://internal.example/",
        # Odd IPv4 spellings that the OS still reads as 127.0.0.1 / 10.0.0.1.
        "http://2130706433/",  # decimal
        "http://0x7f.1/",  # hex + short form
        "http://0x7f000001/",  # one hex number
        "http://017700000001/",  # octal
        "http://0177.0.0.1/",  # octal first part
        "http://127.1/",  # short form
        "http://012.0.0.1/",  # octal 10.0.0.1
    ],
)
def test_private_targets_blocked(url: str) -> None:
    with pytest.raises(BlockedTargetError):
        check_url(url, allow_private=False)


def test_host_with_mixed_public_and_private_ips_is_blocked() -> None:
    # One private answer is enough: the HTTP client could connect to any of them.
    with pytest.raises(BlockedTargetError) as excinfo:
        check_url("https://mixed.example/", allow_private=False)
    assert "10.0.0.5" in excinfo.value.detail


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com",
        "http://example.com/some/page?q=1",
        "https://example.com:443/",
        "http://example.com:80/",
        f"https://{PUBLIC_IP}/",
        "https://v6only.example/",
        "https://[2606:4700:4700::1111]/",
    ],
)
def test_public_targets_allowed(url: str) -> None:
    check_url(url, allow_private=False)


def test_blocked_message_is_friendly_and_detail_is_technical() -> None:
    with pytest.raises(BlockedTargetError) as excinfo:
        check_url("http://169.254.169.254/", allow_private=False)
    assert str(excinfo.value) == (
        "This address points to a private or internal network, which Adrian can't scan."
    )
    assert "169.254.169.254" in excinfo.value.detail


# --- check_url: shape ------------------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://example.com/",
        "javascript:alert(1)",
        "data:text/html,hi",
        "gopher://example.com/",
        "example.com",  # no scheme (normalise_input adds one; check_url doesn't guess)
        "https://",  # no host
        "https://user:pass@example.com/",  # credentials
        "https://user@example.com/",
        "https://example.com@127.0.0.1/",  # credentials disguising the real host
        "https://example.com:99999/",  # impossible port
        "https://example.com:abc/",
        "https://exa mple.com/",  # whitespace
        "https://example.com\\@127.0.0.1/",  # backslash parser trick
        "https://example.com/\x00",  # control character
        "https://" + "a" * 2048 + ".com/",  # too long
    ],
)
def test_malformed_or_unsupported_urls_rejected(url: str) -> None:
    with pytest.raises(InvalidUrlError):
        check_url(url, allow_private=False)


def test_url_exactly_at_length_limit_is_allowed() -> None:
    prefix = "https://example.com/"
    check_url(prefix + "a" * (2048 - len(prefix)), allow_private=False)


def test_unknown_host_gets_friendly_message() -> None:
    with pytest.raises(InvalidUrlError) as excinfo:
        check_url("https://no-such-host.example/", allow_private=False)
    assert "couldn't find a website" in str(excinfo.value)


@pytest.mark.parametrize("port", [8080, 22, 6379, 5432, 1])
def test_non_standard_ports_blocked(port: int) -> None:
    with pytest.raises(InvalidUrlError) as excinfo:
        check_url(f"https://example.com:{port}/", allow_private=False)
    assert "standard web ports" in str(excinfo.value)


# --- allow_private (tests only) ----------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    ["http://127.0.0.1:8080/", "http://localhost:54321/page", "http://[::1]:9000/"],
)
def test_allow_private_lets_local_fixture_sites_through(url: str) -> None:
    check_url(url, allow_private=True)


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://127.0.0.1/",
        "http://user:pass@127.0.0.1:8080/",
        "http://127.0.0.1/" + "a" * 2048,
    ],
)
def test_allow_private_still_enforces_shape_rules(url: str) -> None:
    with pytest.raises(InvalidUrlError):
        check_url(url, allow_private=True)


# --- check_host directly ---------------------------------------------------------------


def test_check_host_literal_ip_skips_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    # If a literal IP ever reached DNS this fake would fail the test.
    def must_not_resolve(host: str) -> list[net_guard.IPAddress]:
        raise AssertionError(f"DNS lookup for literal IP {host}")

    monkeypatch.setattr(net_guard, "resolve_host", must_not_resolve)
    check_host(PUBLIC_IP, 443, allow_private=False)
    with pytest.raises(BlockedTargetError):
        check_host("2130706433", 80, allow_private=False)


def test_check_host_empty_dns_answer_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(net_guard, "resolve_host", lambda host: [])
    with pytest.raises(InvalidUrlError):
        check_host("empty.example", 443, allow_private=False)

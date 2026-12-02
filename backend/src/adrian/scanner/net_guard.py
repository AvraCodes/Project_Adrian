"""
Network guard: decides whether Adrian may contact an address (SSRF protection, ADR-0010).

Big picture: strangers give us URLs and our servers open them. Without this guard, a URL,
a redirect, or a DNS trick could make us call our own internal services or the cloud
metadata endpoint (169.254.169.254) and leak secrets. So before we contact anything we
check the URL's shape, resolve its hostname, and refuse if ANY resolved address is private,
loopback, link-local, multicast, reserved or otherwise not on the public internet.

Used at three points: when a scan is requested (API), on every redirect (`urls.py`), and on
every request the browser makes (Playwright route handler, milestone M2).

Input:  a URL or hostname, plus `allow_private` (callers pass `settings.allow_private_targets`;
        this pillar never imports config). `allow_private=True` is for tests only: it lets
        fixture sites on localhost with random ports through, nothing else.
Output: nothing on success; raises `InvalidUrlError` or `BlockedTargetError` otherwise.
"""

import ipaddress
import re
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit

type IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address

MAX_URL_LENGTH = 2048
ALLOWED_SCHEMES = frozenset({"http", "https"})
STANDARD_PORTS = frozenset({80, 443})

# Ranges we always refuse, listed explicitly as a second line of defence next to the
# `ipaddress` flags (some of these are not flagged by every Python version, and naming them
# makes the policy readable in one place).
EXTRA_BLOCKED_NETWORKS: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...] = tuple(
    ipaddress.ip_network(cidr)
    for cidr in (
        "0.0.0.0/8",  # "this network"; 0.0.0.0 reaches localhost on many systems
        "100.64.0.0/10",  # carrier-grade NAT (shared address space inside ISPs/clouds)
        "192.0.0.0/24",  # IETF protocol assignments
        "198.18.0.0/15",  # benchmarking networks
        "224.0.0.0/4",  # IPv4 multicast
        "240.0.0.0/4",  # reserved, incl. broadcast 255.255.255.255
        "64:ff9b::/96",  # NAT64: embeds an IPv4 address we can't trust
        "64:ff9b:1::/48",  # local-use NAT64
        "2001::/32",  # Teredo tunnelling: embeds an IPv4 address
        "2002::/16",  # 6to4 tunnelling: embeds an IPv4 address
        "fec0::/10",  # old IPv6 site-local (Python still calls it "global")
        "ff00::/8",  # IPv6 multicast
    )
)

# Old-style IPv4 spellings ("2130706433", "0x7f.1", "017700000001") are only digits, hex
# letters, "x" and dots. We spot them so they are decoded without any DNS lookup.
_LEGACY_IPV4_PATTERN = re.compile(r"^[0-9a-fx.]+$", re.IGNORECASE)

# A URL containing spaces, control characters or backslashes can be read differently by
# different URL parsers (ours vs the HTTP client's). We refuse those outright.
_UNSAFE_URL_CHARACTERS = re.compile(r"[\s\x00-\x1f\x7f\\]")


class InvalidUrlError(ValueError):
    """The URL is malformed or not something we scan. `str(err)` is safe to show users."""

    def __init__(
        self,
        detail: str,
        user_message: str = "This doesn't look like a website address Adrian can scan. "
        "Use a normal web address such as https://example.com.",
    ) -> None:
        super().__init__(user_message)
        # Technical reason, for logs only; never shown to the user.
        self.detail = detail


class BlockedTargetError(ValueError):
    """The address points at a private/internal network. `str(err)` is safe to show users."""

    def __init__(self, detail: str) -> None:
        super().__init__(
            "This address points to a private or internal network, which Adrian can't scan."
        )
        # Technical reason (which host/IP was refused), for logs only.
        self.detail = detail


@dataclass(frozen=True, slots=True)
class UrlTarget:
    """A URL's checked connection details, with the effective default port included."""

    scheme: str
    host: str
    port: int


def is_ip_allowed(ip: IPAddress) -> bool:
    """True only if `ip` is an ordinary public internet address."""
    # An IPv6 form of an IPv4 address (::ffff:10.0.0.1) is judged by the IPv4 inside it,
    # otherwise ::ffff:127.0.0.1 could sneak loopback past us.
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return is_ip_allowed(ip.ipv4_mapped)

    # Simplest correct rule: allow only addresses Python marks as globally reachable, and
    # then also refuse every special category by name, because `is_global` alone still says
    # True for e.g. global multicast and some reserved IPv6 ranges.
    if not ip.is_global:
        return False
    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    ):
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.is_site_local:
        return False

    # Finally our explicit list (CGNAT, tunnelling forms that embed IPv4, and so on).
    return not any(ip in network for network in EXTRA_BLOCKED_NETWORKS)


def resolve_host(host: str) -> list[IPAddress]:
    """Look up every IP address a hostname points to (real DNS; tests monkeypatch this)."""
    infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    # Each entry's sockaddr starts with the address text. IPv6 link-local answers can carry
    # a "%interface" suffix, which we drop before parsing.
    return [ipaddress.ip_address(str(info[4][0]).split("%")[0]) for info in infos]


def _parse_literal_ip(host: str) -> IPAddress | None:
    """If `host` is written as an IP address (in any spelling), return it; else None."""
    # Normal spellings: "127.0.0.1", "::1".
    try:
        return ipaddress.ip_address(host)
    except ValueError:
        pass

    # Old-style IPv4 spellings that browsers and the OS still accept ("2130706433",
    # "0x7f.1", "0177.0.0.1"). `inet_aton` decodes them exactly as the OS would.
    if _LEGACY_IPV4_PATTERN.match(host):
        try:
            return ipaddress.IPv4Address(socket.inet_aton(host))
        except OSError:
            return None
    return None


def check_host(host: str, port: int | None, allow_private: bool) -> None:
    """Refuse `host` if it is, or resolves to, any non-public address (unless allow_private)."""
    resolve_and_check_host(host, port, allow_private)


def resolve_and_check_host(host: str, port: int | None, allow_private: bool) -> list[IPAddress]:
    """Resolve once, enforce the host policy and return only those checked addresses."""
    if not host:
        raise InvalidUrlError("missing host")

    # Hosts written as an IP are checked directly, with no DNS lookup.
    literal_ip = _parse_literal_ip(host)
    if literal_ip is not None:
        addresses = [literal_ip]
    else:
        try:
            addresses = resolve_host(host)
        except (OSError, UnicodeError, ValueError) as err:
            raise InvalidUrlError(
                f"could not resolve host {host!r}: {err}",
                user_message="We couldn't find a website at this address. "
                "Check the spelling and try again.",
            ) from err
        # No answer at all: fail closed rather than let the HTTP client try on its own.
        if not addresses:
            raise InvalidUrlError(f"host {host!r} resolved to no addresses")

    # A hostname with several addresses is refused if even one is private: the HTTP
    # client might pick any of them when it connects.
    blocked = [str(ip) for ip in addresses if not is_ip_allowed(ip)]
    if blocked and not allow_private:
        raise BlockedTargetError(f"host {host!r} (port {port}) resolves to blocked {blocked}")
    return addresses


def parse_url(url: str, allow_private: bool) -> UrlTarget:
    """Validate URL shape without DNS so a caller can resolve once and pin its connection."""
    # Shape checks first: cheap, and they stop parser tricks before we parse.
    if len(url) > MAX_URL_LENGTH:
        raise InvalidUrlError(
            f"url is {len(url)} characters (max {MAX_URL_LENGTH})",
            user_message="This web address is too long. Use the site's main address instead.",
        )
    if _UNSAFE_URL_CHARACTERS.search(url):
        raise InvalidUrlError("url contains whitespace, control characters or backslashes")

    try:
        parts = urlsplit(url)
        port = parts.port  # raises ValueError for a non-numeric or out-of-range port
    except ValueError as err:
        raise InvalidUrlError(f"unparseable url: {err}") from err

    # Only web pages: no file:, ftp:, javascript:, data: and so on.
    if parts.scheme.lower() not in ALLOWED_SCHEMES:
        raise InvalidUrlError(f"scheme {parts.scheme!r} not allowed")

    # A username or password in the URL ("https://user:pass@host") is never needed for a
    # public page and is a classic way to disguise the real host.
    if parts.username is not None or parts.password is not None:
        raise InvalidUrlError("credentials in url")

    host = parts.hostname
    if not host:
        raise InvalidUrlError("missing host")

    # Only the normal web ports, so we can't be used to probe other services. Tests relax
    # this because fixture sites run on localhost with a random port.
    if port is not None and port not in STANDARD_PORTS and not allow_private:
        raise InvalidUrlError(
            f"port {port} not allowed",
            user_message="Adrian only scans websites on the standard web ports (80 and 443).",
        )

    effective_port = port if port is not None else (443 if parts.scheme.lower() == "https" else 80)
    return UrlTarget(scheme=parts.scheme.lower(), host=host, port=effective_port)


def check_url(url: str, allow_private: bool) -> None:
    """Refuse any URL that isn't a plain public http(s) web address."""
    target = parse_url(url, allow_private)
    check_host(target.host, target.port, allow_private)

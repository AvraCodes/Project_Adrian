# ADR-0010: Network guard against SSRF

- Date: 2026-12-02
- Status: Accepted
- Asked Avra? No — a security baseline, not a product choice.
- Source: architecture review F1

## Context
Adrian loads URLs supplied by anyone inside our servers. Without protection, a URL, a
redirect, a page's subresource or a DNS trick could make our browser call internal services
or the cloud metadata endpoint and leak credentials (Server-Side Request Forgery).

## Decision
`scanner/net_guard.py` decides whether an address may be contacted. It is applied at three
points: when a scan is requested, on every redirect, and on every request the browser makes
(Playwright request interception). It blocks private, loopback, link-local, multicast,
reserved and CGNAT ranges for IPv4 and IPv6, and non-http(s) schemes and non-standard ports.
Tests may bypass it only through `ALLOW_PRIVATE_TARGETS=true`.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| In-app guard at all three points (chosen) | Works on any host; testable; covers redirects and subresources | ~100 lines of careful code |
| Validate only the submitted URL | Trivial | Bypassed by redirects, subresources, DNS rebinding |
| Egress proxy / firewall only | Strong | Depends on hosting setup; hard to test locally |

## Consequences
Small per-request overhead (DNS lookup cached per scan). When we deploy, also add network
egress rules on the host if it supports them (defence in depth).

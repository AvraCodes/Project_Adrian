# ADR-0018: The browser reaches the internet only through a checking proxy

- Date: 2026-12-02
- Status: Accepted (refines ADR-0010)
- Asked Avra? No. It's a security fix to an existing decision, with no product or cost
  change. Found by the architect reviewer on PR #1.

## Context
ADR-0010 said a Playwright `route` handler that checks each request's IP "also defeats DNS
rebinding". It doesn't:
- **Two lookups, two answers.** Our Python code resolves the hostname and approves the IP,
  then Chromium resolves the same name again on its own. A hostile DNS server can answer
  with a public IP to us and with `169.254.169.254` to the browser a moment later.
- **`route` misses some traffic.** It doesn't see every kind of request: WebSockets,
  service-worker fetches, WebRTC/STUN and some preconnects can slip past it.

## Decision
- **A forward proxy inside the worker.** The scan's browser is launched with
  `--proxy-server` pointing at a small HTTP/HTTPS forward proxy running in the worker.
- **One lookup, then connect to that IP.** For every connection, the proxy resolves the
  host once, runs the result through `net_guard`, and connects to exactly that IP. It
  refuses anything blocked. There is one lookup and one decision, so there is no gap.
- **Block the side doors.**
  - Service workers are blocked (`service_workers="block"`).
  - WebSockets are allowed only through the proxy.
  - WebRTC is limited to proxied connections (no direct UDP).
- **Keep `route` as a second layer.** It still checks every request.
- **Firewall at deploy time.** Egress rules on the worker host that deny private ranges and
  the metadata address are **mandatory** when we deploy, not "if supported".
- **Built in M2 (task 2.4).** Tests include a rebinding host, plus a WebSocket and a
  service worker that point at a private IP.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Checking forward proxy (chosen) | Closes the rebinding gap; sees every connection; testable locally | ~150 lines in the scanner pillar; slight latency |
| `--host-resolver-rules` per checked host | No proxy | Must know every host in advance; pages load subresources from hosts we haven't seen |
| Only a firewall | Strong | Can't be tested locally; depends on hosting |
| Keep `route` only | Simplest | Known gaps (rebinding, WebSockets, service workers) |

## Consequences
The scanner pillar gains a proxy module (still no imports of other pillars). Capture is a
little slower per request, which is acceptable at 30 pages per scan. Firewall rules become
part of the deploy checklist (M8).

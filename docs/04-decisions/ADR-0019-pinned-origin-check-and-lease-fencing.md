# ADR-0019: Pinned, deadline-bound origin check and fenced job leases

- Date: 2026-12-02
- Status: Accepted
- Asked Avra? Yes. Q9 from the M1 review, answered "yes" on 2026-12-02.

## Context
The M1 zoom-out review found three gaps that matter before public pilot traffic:
1. `canonical_origin` (runs inside the API request) checked a hostname's addresses, then
   httpx looked the name up again to connect, which left a DNS-rebinding window.
2. Its "5 seconds in total" budget was per read, so a slow-drip server could stretch it.
3. A worker that froze past its lease could still renew, complete or fail a job that the
   reaper had already handed to another worker.

## Decision
- **Pinning and a hard deadline in one place:** `scanner/pinned_transport.py` is an httpcore
  network backend that connects only to addresses the network guard just checked (no
  second lookup; TLS and the Host header keep the real name) and caps every connect, read,
  write and TLS step at the time left until one deadline. `canonical_origin` uses it for
  every hop.
- **Lease fencing with the attempt number:** `claim_next` already increments
  `jobs.attempts`, so `(job id, attempts)` identifies one lease. `renew_lease`, `complete`
  and `fail` only act while the job is `running` under that attempt, else they raise
  `LeaseLostError`. The worker then stops quietly and doesn't touch the job or scan. The
  pipeline renews (and so re-checks) the lease right before marking a scan done.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Pinned httpcore backend (chosen) | Exact pinning at socket level; real wall-clock deadline; no threads | Swaps a private attribute on `httpx.HTTPTransport` (a test fails if httpx changes it) |
| Rewrite URLs to IPs + `sni_hostname` | Public httpx API only | Every hop rewrites URLs/Host headers; doesn't fix the deadline |
| Run the check through the worker's egress proxy | Reuses ADR-0018 code | Starts a proxy thread per API request; still no total deadline |
| Thread + `future.result(timeout)` for the deadline | Simple | Leaves threads blocked on hostile sockets |
| New `lease_token` column for fencing | Explicit | Migration for something `attempts` already gives us |

## Consequences
The API's only outbound request is now rebinding-safe and truly bounded at 5 s. Stale
workers can no longer overwrite another worker's result; a tiny window remains between the
last lease check and the final "done" write, which a 10-minute lease makes negligible.
Revisit the transport if httpx ever exposes a public network-backend option.

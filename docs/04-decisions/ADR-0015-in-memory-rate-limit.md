# ADR-0015: Per-IP scan rate limit kept in memory

- Date: 2026-12-02
- Status: Accepted
- Asked Avra? No. It's internal, easy to swap, and it reduces the data we hold.

## Context
`POST /api/scans` is public (no login, ADR-0008), so we limit scans per visitor IP
(`SCAN_RATE_LIMIT_PER_IP_PER_HOUR`, ARCHITECTURE §11). Counting requests per IP means
remembering IP addresses, and an IP address is personal data. Adrian sells DPDP compliance,
so it should store as little as possible (CLAUDE.md rule 13).

## Decision
Count recent scan requests per IP in the API process's memory, using a sliding one-hour
window. Nothing is written to the database. A restart resets the counts.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| In-memory counter (chosen) | No personal data stored; no new table; a few lines of code | Each API process counts separately; resets on restart |
| `requester_ip` column on `scans` | Exact across processes | Stores personal data next to every scan; needs a retention rule |
| Hashed IP in a table | Less sensitive | Still personal data (IP hashes are reversible by brute force); more code |
| Redis | Shared, fast | A new service, which v1 avoids (ADR-0003) |

## Consequences
Fine for v1's single API process. The other abuse guards (one active scan per site, reuse of
recent scans, AI budget cap) are in the database and don't depend on this. Revisit when we
run several API processes. Then use a shared store with a short expiry (e.g. Redis with a
1-hour TTL) rather than the database.

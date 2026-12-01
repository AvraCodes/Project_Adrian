# ADR-0001: Monorepo split into pillars

- Date: 2026-12-02
- Status: Accepted
- Asked Avra? Yes — he asked for pillar-based directories.

## Context
A small team (plus AI agents) will work across frontend, backend, scanning logic and tests.
Agents lose context easily; a predictable layout lets any agent find the right file fast.

## Decision
One repo. Top level: `apps/web`, `backend`, `fixtures`, `bruno`, `docs`. Inside the backend
package, one sub-package per pillar: `api`, `db`, `worker`, `scanner`, `checks`, `ai`,
`reporting`, with a one-way dependency direction (ARCHITECTURE §3).

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Monorepo with pillars (chosen) | One clone, one PR can change API + UI together, shared docs | Two toolchains (uv + pnpm) in one repo |
| Separate repos per service | Independent deploys | Cross-repo PRs, drift in contracts, overkill for v1 |
| Fine-grained microservices | Scales teams | Far too heavy for a 10-day v1 |

## Consequences
Easy navigation and atomic changes. If one pillar grows huge (e.g. scanner), it can become its
own package later without changing others, because dependencies already flow one way.

# ADR-0016: CI checks and a protected `main`

- Date: 2026-12-02
- Status: Accepted (amended by ADR-0017: more required checks, up-to-date rule, AI reviewers)
- Asked Avra? Yes. He asked for `main` to be protected and for checks and workflows before merging.

## Context
Until now, "tests pass" was only proven on whoever's laptop ran them. `main` must always be
runnable (CLAUDE.md §7), and with AI agents writing much of the code, nothing should reach
`main` without the same checks every time. The repo is public, so GitHub Actions minutes and
GitHub's security features are free.

## Decision
- **CI** (`.github/workflows/ci.yml`) runs on every PR and on pushes to `main`:
  - `backend`: ruff, Alembic migrations, pytest against a real Postgres service
  - `web`: eslint, tsc, `next build`
- **A ruleset on `main`:**
  - changes go through a pull request
  - `backend` and `web` must pass
  - review conversations must be resolved
  - no force pushes, no deleting `main`
  - zero required approvals, because Avra is the only human, opens PRs from the same account
    as the agents, and GitHub doesn't let an author approve their own PR
- **Free security features:**
  - CodeQL code scanning, default setup (Python, TypeScript, Actions)
  - Dependabot alerts and security updates
  - secret scanning with push protection, which was already on
  - grouped monthly Dependabot version updates
- **AI review** is optional and doesn't block merges. It gives advice; CI is the gate.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| CI + ruleset + free security features (chosen) | Same checks every PR; free on a public repo; nothing to host | A few minutes of waiting per PR |
| Ruleset without CI | No workflow files | "Must pass" would mean nothing |
| Require 1 approval | Classic two-person rule | Avra couldn't merge his own agent-opened PRs; needs a second account |
| Code-scanning results as a blocking rule | Stronger security gate | False positives could block merges; revisit after we see CodeQL's noise level |

## Consequences
Every PR waits for CI, about 2–4 minutes. CI steps skip themselves when a project folder
doesn't exist yet, so docs-only PRs still report green. Revisit required approvals when a
second human joins. Revisit making CodeQL blocking after M3.

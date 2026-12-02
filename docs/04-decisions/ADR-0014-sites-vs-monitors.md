# ADR-0014: Separate sites (targets) from monitors (owners)

- Date: 2026-12-02
- Status: Accepted
- Asked Avra? No — internal modelling; keeps the no-login decision (ADR-0008) intact.
- Source: architecture review F10

## Context
Verification and re-scan schedule were columns on `sites`, which are unique per origin. An
agency and its client (or two agencies) can't both monitor one site, and adding accounts
later would force a painful migration.

## Decision
`sites` describe the target only (canonical origin). `monitors` describe someone watching a
site: their verification token, verified date and schedule. v1 has no users, so a monitor is
reachable by its UUID link. v2 adds `workspace_id` to `monitors`.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Sites + monitors (chosen) | Correct ownership model; v2 accounts are additive | One extra table and two endpoints |
| Keep settings on sites | Fewer tables | Wrong model; migration pain later |
| Full users/workspaces now | Complete | Days of auth work v1 doesn't need |

## Consequences
One-off scans have `monitor_id = null`. Scheduled scans carry their `monitor_id`.

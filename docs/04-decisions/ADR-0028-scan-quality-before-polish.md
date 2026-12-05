# ADR-0028: Scan quality before more polish; cap and watch the worker

- Date: 2026-12-05
- Status: Accepted
- Asked Avra? yes ([Q22](../OPEN_QUESTIONS.md))

## Context
The M9 zoom-out review ([review-m9-2026-12-05](../05-reviews/review-m9-2026-12-05.md)) found
that the design work shipped ahead of M9 discovery (B1/B2) and scroll (C1). As a result, real
sites whose links are built in JavaScript still get one-page scans. In production the worker
also had no memory limit and no liveness check. On the 1 GB VM, a heavy site could push the
whole box into swap, and a hung worker would stop the queue silently.

## Decision
Pause frontend polish. Build in this order:
1. A fix PR: a failed browser relaunch gives a partial result, and `recent_pages` masking is
   wider.
2. The worker gets a memory limit and a heartbeat healthcheck in the production compose file.
3. `feat/m9-discovery`.
4. C1 (scroll).
5. The §6 real-site proof on the VM.

After that: answers to needs-review questions that rescore the scan, and a white-label PDF
cover.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| A: scan quality first (chosen) | Reports become trustworthy on real sites | No visible UI change for a few PRs |
| B: keep mixing UI and scanner work | Visible progress | Polished reports built on partial scans |

## Consequences
For several PRs the UI barely changes. The worker can be killed by its own memory limit
instead of freezing the VM, and Docker restarts it when the heartbeat goes stale. Revisit the
limit after the §6 proof measures real memory use.

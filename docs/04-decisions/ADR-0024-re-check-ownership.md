# ADR-0024: Re-check ownership before every scheduled scan

- Date: 2026-12-04
- Status: Accepted
- Asked Avra? Yes. Q14, option A, approved 2026-12-04.

## Context
Ownership of a monitored site was checked once. If the owner later removed the meta tag or
DNS record, or the domain changed hands, Adrian kept re-scanning the site and keeping its
screenshots past 30 days. CLAUDE.md rule 9 allows scheduled scans only of sites whose owner
has verified ownership, which should mean *still* verified.

## Decision
- Before the scheduler queues a **scheduled** re-scan, it re-runs the same ownership check
  the owner ran (meta tag or DNS TXT, `scanner/verify.py`). Doing it in the scheduler, not
  when the worker runs the job, means a job retry never counts the same failure twice.
- If the check passes, the monitor's failure count resets to 0 and the scan goes ahead.
- If it fails once, we count the failure and still scan. A single failure is often a slow
  or briefly broken site, and the owner verified recently.
- If it fails **twice in a row**, the monitor is paused: `verified_at` is cleared and
  `verification_lost_at` is set. No scan is queued, now or later. Because `verified_at` is cleared, the screenshot exemption in
  retention ends too.
- The monitor page shows "Verification lost" with the usual steps. Verifying again
  resumes the monitor.
- Each result is saved with one conditional database update, so a check can't undo a pause
  by another worker, or a re-verification by the owner, that happened while it ran.
- A site that already has a scan queued or running is skipped before checking, so a failure
  is only counted when a re-scan follows. Each scheduler round checks at most 20 monitors.
- Scans that people start themselves are not affected. Anyone may run a one-off scan of
  any public site.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| A: before each scheduled scan, pause after 2 failures (chosen) | Matches rule 9; one extra request per scan | A site that is down twice in a row gets paused and must be re-verified |
| B: once every 30 days | Fewer requests | Up to 30 days of scans after the owner leaves |
| C: never | Simplest | Breaks rule 9 in spirit |

## Consequences
- Two new monitor columns: `verification_failures` and `verification_lost_at`.
- A paused monitor stays paused until the owner verifies again. Nothing un-pauses it on its own.

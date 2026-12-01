# Status board

*Update in every PR. Newest information at the top of each section.*

**Current milestone:** M0 — Bootstrap (not started)
**Last review:** [Architecture review, 2026-12-02](05-reviews/review-architecture-2026-12-02.md)

## Milestones

| Milestone | Status | PR |
| --- | --- | --- |
| M0 Bootstrap | Not started | |
| M1 Data model, scan API, queue | Not started | |
| M2 Scanner | Not started | |
| M3 Checks engine | Not started | |
| M4 AI assist | Not started | |
| M5 Report UI | Not started | |
| M6 Monitoring + diff | Not started | |
| M7 Hardening | Not started | |
| M8 Demo + launch prep | Not started | |

## Done
- Kickoff (2026-12-02): repo set up on GitHub (root commit on `main`); planning pack committed
  on `docs/planning-pack`; doc contradictions found at kickoff fixed (API may use
  `scanner.urls`/`net_guard` for URL validation; findings may override a check's default
  severity; review file names are dated; web env vars live in `apps/web/.env.local`).
- Architecture review (18 findings weighted; 16 fixed in the plan, 2 designed for later); ADRs 0010–0014 added.
- Planning pack: CLAUDE.md, PRD, architecture, plan, DPDP checks draft, ADRs 0001–0009, agents, skills.

## In progress
- Planning-pack PR (waiting for Avra's merge)

## Next
- M0 tasks 0.1–0.7

## Blockers / waiting on Avra
- Q1–Q4 in OPEN_QUESTIONS.md

## Noticed, not fixed
- Working rule while PRs wait for merge: the next branch is cut from the unmerged one
  (stacked) so work doesn't stall; each PR's base is set to the branch below it.

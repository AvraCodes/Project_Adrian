# Status board

*Update in every PR. Newest information at the top of each section.*

**Current milestone:** M1 — Data model, scan API, queue (done, PR open) → next: M2 Scanner
**Last review:** [M1 review, 2026-12-02](05-reviews/review-m1-2026-12-02.md)

## Milestones

| Milestone | Status | PR |
| --- | --- | --- |
| M0 Bootstrap | Done — PR open | #2 |
| M1 Data model, scan API, queue | Done — PR open | #5 |
| M2 Scanner | Not started | |
| M3 Checks engine | Not started | |
| M4 AI assist | Not started | |
| M5 Report UI | Not started | |
| M6 Monitoring + diff | Not started | |
| M7 Hardening | Not started | |
| M8 Demo + launch prep | Not started | |

## Done
- M1 zoom-out review: [review-m1-2026-12-02.md](05-reviews/review-m1-2026-12-02.md); proposed pre-pilot SSRF, timeout and queue-lease hardening was approved by Avra (Q9 → A) and is built in PR #9.
- CodeRabbit findings on #3 evaluated: two label fixes landed (whole-name match for
  generated files, one labelling run per PR at a time); one was already handled; one declined (see below).
- Scan rate limit loosened for testing (Avra, 2026-12-02): 10 scan requests per IP per
  **minute** (was per hour, which blocked repeat Bruno runs). Setting renamed to
  `SCAN_RATE_LIMIT_PER_IP_PER_MINUTE`; ADR-0015 amended. Choose the production value before launch (M8).
- M1 1.5–1.7: `POST /api/scans` (rate limit → validate + canonical origin capped at 3
  redirects / 5 s → reuse recent or active scan → queue scan + job in one transaction),
  `GET /api/scans/{id}`, `GET /api/sites/{id}`, `GET /api/sites/{id}/scans`; in-memory per-IP
  limit (ADR-0015); tests no longer read the developer's `.env`; Bruno requests for every
  endpoint (7/7 pass against API + worker); TS types regenerated. 175 backend tests.
- GitHub: `main` protected by a ruleset; required checks backend, web, contract, e2e,
  conventions, dependency-review; PRs must be up to date with `main`; architect + QA AI
  reviewers (in CI, need Q8 token) and CodeRabbit on every PR and commit; **only Avra merges**
  (ADR-0016, ADR-0017); area/size labels, CodeQL, Dependabot; actions pinned to SHAs.
  Merge queue is unavailable on personal-account repos.
- Reviews of #1–#3 by the architect and QA agents: fixes landed (reviewer hardening,
  conventions false failures, ADR-0018 browser egress proxy, C06 interpretive, testable plan
  criteria, M0 hygiene).
- M1 1.1–1.4: data model + initial migration (partial unique index), job queue with leases
  and retries, worker loop with stub pipeline, network guard + canonical origin (152 tests).
- Review fixes on the M0 PR (architect + QA reviewers): Postgres bound to 127.0.0.1;
  pnpm/Node pinned (`packageManager`, `engines`); `openapi.json` git-ignored; health test
  always disposes its dead engine; postcss forced to a patched version (dependency-review).
- M0 bootstrap: Makefile, Postgres in Docker, FastAPI `/api/health` (200 ok / 503 degraded),
  Alembic skeleton, Next.js 15 + Tailwind v4 skeleton with `tokens.css`, home page shows
  "API: healthy", Bruno collection + health request (3/3 assertions pass), `make types`
  generates `api-types.ts`. `make lint` and `make test` green.
- Kickoff (2026-12-02): repo set up on GitHub (root commit on `main`); planning pack committed
  on `docs/planning-pack`; doc contradictions found at kickoff fixed (API may use
  `scanner.urls`/`net_guard` for URL validation; findings may override a check's default
  severity; review file names are dated; web env vars live in `apps/web/.env.local`).
- Architecture review (18 findings weighted; 16 fixed in the plan, 2 designed for later); ADRs 0010–0014 added.
- Planning pack: CLAUDE.md, PRD, architecture, plan, DPDP checks draft, ADRs 0001–0009, agents, skills.

## In progress
- Open PRs, in merge order: #3 CI → #1 planning pack → #2 M0 (stacked); Avra merges

## Next
- M1 zoom-out review (CLAUDE.md §8), then M2 Scanner: fixture sites, evidence models,
  crawler, page capture behind the checking egress proxy (ADR-0018), media store.

## Blockers / waiting on Avra
- **Q9:** approve or defer the proposed pre-pilot DNS pinning, absolute timeout and worker lease-fencing tasks from the M1 review.
- Q7, Q8 answered: Avra merges by hand; no API keys for now (AI budget $25 total); in-CI AI reviewers parked.
- Q1–Q4 answered 2026-12-02 (ADR-0007, ADR-0008 accepted).
- **End of M3: remind Avra to add the Anthropic API key** (Q3).
- **M7: hosting comparison of options B and C** with measured scan time, memory and monthly cost; worker must be in Mumbai (Q4).
- Q5 (real-site list) needed by M7.

## Noticed, not fixed
- `scanner/urls.py` checks DNS before httpx resolves again, so canonical-origin HEAD/GET retains a DNS-rebinding window; its 5 s total budget is also not a hard wall-clock cap. Fixed in PR #9 (ADR-0019).
- Queue renew/complete operations have no lease-owner token; an expired worker may still update a job after it is reclaimed. Fixed in PR #9 (ADR-0019).
- CI doesn't re-run when the `skip-status` label is added or removed (CodeRabbit on #3). Adding
  `labeled`/`unlabeled` triggers would re-run every job on each bot label, so instead re-run
  the conventions job by hand after changing that label.
- Rate limiter uses `request.client.host`; behind a reverse proxy (deploy, M8) it needs the
  real client IP from a trusted header.
- The API answers 409 "try again" in the near-impossible case where it loses a race and the
  winning scan already failed.
- **AI reviewer workflow is a no-op** (parked by Avra): `review-architect` / `review-qa`
  pass without reviewing because GitHub Models answers "OK" to everything. They are not
  required checks. Fix or remove later (Q8).
- `actions/checkout` v4 warns about Node 20 deprecation; Dependabot will offer v5+.
- CodeQL default setup found no languages (main had no code); re-run its setup after #2 merges.
- Between retries (during backoff) a scan stays `running`; fine for the UI, revisit in M7.
- `SCAN_HARD_TIMEOUT_SECONDS` not enforced yet (M2 pipeline).
- `scans.site_id` / `scans.monitor_id` have no ON DELETE rule; decide with retention (M7) / monitors (M6).
- `make setup` does not install the Playwright browser yet (CLAUDE.md §9 says it should); add it in M2 when Playwright becomes a dependency.
- Starlette warns that `TestClient` with `httpx` is deprecated (wants `httpx2`). Tests pass; revisit when it breaks or when we next touch test deps.
- `MEDIA_DIR=./data/media` is relative to wherever the process starts (`backend/` under `make dev`). Resolve against the repo root in M2 (storage).
- `LOG_FORMAT` is read but no logging setup exists yet; add with the worker (M1/M7).
- `make test` needs Postgres running (`make db` first) — the health test uses the real DB on purpose.
- Web uses ESLint 9 / TypeScript 5.9 because Next 15 and openapi-typescript require them; upgrading means moving to Next 16 later.

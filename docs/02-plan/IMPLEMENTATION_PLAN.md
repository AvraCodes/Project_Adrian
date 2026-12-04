# Implementation plan — Adrian v1

Work top to bottom. Each milestone ends with a **gate**: acceptance criteria pass, a PR is
merged, and a zoom-out review is written. Don't start the next milestone's code until the
gate is passed (planning ahead is fine).

Timebox guide: ~10 working days for M0–M7. If a milestone runs over by more than half its
budget, stop and tell Avra (with options), don't silently keep going.

Legend: **Agent** = who does the work (see CLAUDE.md §5). **Branch** = suggested name.

---

## M0 — Bootstrap (day 1)

**Goal:** an empty but runnable skeleton. Anyone can clone, run `make setup && make dev`,
and see a home page that talks to a healthy API.

| # | Task | Agent | Notes |
| --- | --- | --- | --- |
| 0.1 | Inspect the repo as it is; report what exists before changing anything | lead | If not empty, ask before restructuring |
| 0.2 | Ask Avra the M0 questions in `docs/OPEN_QUESTIONS.md` (Q1–Q4) | lead | Continue with defaults while waiting |
| 0.3 | Root files: README, Makefile, `.gitignore`, `.env.example`, `docker-compose.yml` (Postgres 16), `.editorconfig` | lead | |
| 0.4 | `backend/`: uv project, ruff config, `config.py`, `api/main.py` with `/api/health` (checks DB), pytest with one health test | backend-engineer | |
| 0.5 | `apps/web/`: Next.js + TS + Tailwind v4, `tokens.css`, layout, placeholder home calling `/api/health` | frontend-engineer | Basic, clean, per ARCHITECTURE §9 |
| 0.6 | `bruno/`: collection, `local` environment, health request | integration-engineer | |
| 0.7 | `make types` wired (openapi-typescript) | integration-engineer | |

**Branch:** `chore/m0-bootstrap`
**Acceptance:** `make setup`, `make db`, `make dev` work on a clean machine; home page shows
"API: healthy"; `make test` and `make lint` green; Bruno health request returns 200.

---

## M1 — Data model, scan API, job queue (day 2)

| # | Task | Agent |
| --- | --- | --- |
| 1.1 | SQLAlchemy models (Site, Monitor, Scan, Page, Finding, Job, AiCache) per ARCHITECTURE §4, incl. the one-active-scan-per-site partial unique index + first Alembic migration | backend-engineer |
| 1.2 | `worker/queue.py`: `enqueue`, `claim_next` (FOR UPDATE SKIP LOCKED + lease), `renew_lease`, `complete`, `fail` (max 3 attempts, backoff), `reap_expired_leases` | backend-engineer |
| 1.3 | `worker/main.py` loop (every 2 s: reap → claim → run), graceful shutdown; `worker/pipeline.py` with a stub `run_scan` that first clears old rows for the scan (idempotent retry), sleeps, marks done | backend-engineer |
| 1.4 | `scanner/net_guard.py` + `scanner/urls.py`: URL validation, private-IP blocking (IPv4 + IPv6), canonical origin with redirect following (ADR-0010) | backend-engineer |
| 1.5 | Routes: `POST /api/scans` (validate → canonical origin → reuse recent/active scan → per-IP rate limit → enqueue), `GET /api/scans/{id}`, `GET /api/sites/{id}`, `GET /api/sites/{id}/scans` | backend-engineer |
| 1.6 | Bruno requests for each route; regenerate TS types | integration-engineer |
| 1.7 | Tests (against a throwaway `adrian_test` database created and migrated by `conftest.py`, never the dev DB): two workers never claim one job; expired lease is re-queued; retry leaves no duplicates; net-guard cases (localhost, 10.x, 169.254.169.254, `::1`, redirect to private IP, non-http schemes); API happy path, bad URL, reuse of a recent scan, return of the active scan, per-IP rate limit; canonical origin gives up after 3 redirects / 5 s | qa-engineer |

**Branch:** `feat/m1-scan-api`
**Acceptance:** creating a scan via Bruno returns `queued`; with the worker running it turns
`done` within seconds; all queue and net-guard tests pass; submitting
`http://169.254.169.254/` is refused with a clear message.

---

## M2 — Scanner: crawl + capture evidence (days 3–4)

| # | Task | Agent |
| --- | --- | --- |
| 2.1 | Fixture sites `fixtures/sites/bad-shop` and `good-shop`: 5–6 pages each (home, product, signup, contact, privacy, kids-club); bad-shop plants one violation per check | qa-engineer |
| 2.2 | `scanner/evidence.py`: `PageEvidence`, `FormEvidence`, `FieldEvidence`, `RequestRecord`, `CookieRecord`, `BannerEvidence`, `SiteEvidence` | backend-engineer |
| 2.3 | `scanner/crawler.py`: robots.txt, same-origin link discovery, priority ordering (privacy/terms/contact/forms first), max pages, per-page timeout, polite delay | backend-engineer |
| 2.4 | `scanner/page_capture.py`: new browser per scan; fresh context per page; **every browser connection goes through the checking forward proxy** (ADR-0018: resolve once, check, connect to that IP; service workers blocked, WebRTC proxied only; Playwright `route` as a second layer); record requests + cookies before interaction; wait for network idle (with cap); extract forms/fields/checkbox defaults/footer links/banner buttons/visible text; `consent_state="none"`; full-page screenshot via the media store | backend-engineer |
| 2.5 | `scanner/trackers.py` + data file of tracker domains | backend-engineer |
| 2.6 | `storage/media.py`: `MediaStore` interface + `LocalMediaStore`; API serves `/media/{key}` (ADR-0012) | backend-engineer |
| 2.7 | Wire capture into `pipeline.run_scan`: save pages + evidence, renew lease per page, update progress, enforce `SCAN_HARD_TIMEOUT_SECONDS`, record `stage_timings.capture` | backend-engineer |
| 2.8 | Tests against fixture sites served on localhost (`ALLOW_PRIVATE_TARGETS=true` in the test env only); a fixture page that loads an image from a private IP must have that request blocked when the flag is off; DNS-rebinding host (public then private answer), a WebSocket and a service worker aimed at a private IP are all blocked | qa-engineer |

**Branch:** `feat/m2-scanner`
**Acceptance:** scanning bad-shop records the planted Meta Pixel request as before-consent,
the pre-ticked checkbox, the HTTP form action, all forms and fields; screenshots exist;
crawler never leaves the origin and respects a robots.txt disallow in the fixture.

---

## M3 — Checks engine (days 4–5)

| # | Task | Agent |
| --- | --- | --- |
| 3.1 | compliance-analyst verifies legal references for C01–C13 against official text; updates DPDP_CHECKS.md; flags anything uncertain to Avra | compliance-analyst |
| 3.2 | `checks/base.py`: `CheckMeta`, `Check` protocol (pure, takes `EnrichedSiteEvidence`), `Finding`, `Severity`, `Result`, `REGISTRY`; `EnrichedSiteEvidence` type with all AI annotations optional (ADR-0011) | backend-engineer |
| 3.3 | Implement deterministic checks first: C01, C03, C04, C06 (presence), C08, C11 | backend-engineer |
| 3.4 | Implement interpretive checks with keyword fallbacks (annotations are `None` until M4): C02, C05, C07, C09, C10, C12, C13 | backend-engineer |
| 3.5 | `reporting/fingerprint.py` + `reporting/score.py` (ADR-0006, ADR-0013); pipeline writes findings + score in one transaction; `RULESET_VERSION` stored on the scan | backend-engineer |
| 3.6 | `GET /api/scans/{id}/report` and `GET /api/checks`; Bruno + types | integration-engineer |
| 3.7 | Unit test per check (fail + pass) + full fixture-site test (bad-shop finds all planted issues, good-shop zero `fail`) + `test_catalog_in_sync.py` (code IDs = DPDP_CHECKS.md IDs) + fingerprint stability test | qa-engineer |
| 3.8 | Actionable findings (M3 review, Q12): each finding carries `review_question` (needs-review items), `legal_basis`, `screenshot_url` and `fix_group`; a `tip` result for best practice that costs no points | backend-engineer |

**Branch:** `feat/m3-checks`
**Acceptance:** bad-shop produces **exactly** the planted findings listed in
`fixtures/sites/README.md` (none missing, no extras); good-shop produces zero `fail`; each
finding has plain-language summary, fix steps and evidence.

---

## M4 — AI assist (day 6)

| # | Task | Agent |
| --- | --- | --- |
| 4.1 | `ai/client.py`: returns `None` when no key; timeouts; one retry; logs token usage and cost; stops calling once `AI_DAILY_BUDGET_USD` is spent | backend-engineer |
| 4.2 | `ai/cache.py`: look up / store results in `ai_cache` by hash of purpose + model + prompt version + input | backend-engineer |
| 4.3 | `ai/classify_fields.py`: batch unclassified fields → JSON labels (fast model) | backend-engineer |
| 4.4 | `ai/notice.py`: grade notice against C02/C07/C12 requirements (JSON with reasoning + quotes); draft a notice from evidence (Markdown) | backend-engineer |
| 4.5 | `ai/enrich.py` + pipeline enrich stage: `SiteEvidence` → `EnrichedSiteEvidence`; C02, C07, C10, C12 read the annotations; keyword fallback stays when annotations are `None` | backend-engineer |
| 4.6 | Prompts live in `ai/prompts/*.md` with comments on why each instruction exists; each has a version number used in the cache key | backend-engineer |
| 4.7 | Tests with a mocked client (incl. cache hit = no second call, budget exhausted = enrich skipped); one `live_ai` test | qa-engineer |

**Branch:** `feat/m4-ai`
**Acceptance:** with no key, scans complete exactly as in M3; with a key, notice grading
returns quotes from the real notice and a draft notice is stored; re-scanning an unchanged
site makes zero new AI calls. **Ask Avra for the API key
— never invent or commit one.**

---

## M5 — Report UI (days 6–7)

| # | Task | Agent |
| --- | --- | --- |
| 5.1 | Components: Button, Input, Card, Badge (severity), ScoreRing, ProgressBar, FindingCard, EmptyState, Disclaimer | frontend-engineer |
| 5.2 | Home: URL form, validation, "what we check" list (from `GET /api/checks`), disclaimer, link to Adrian's own privacy notice page | frontend-engineer |
| 5.3 | Scan page: progress (pages scanned / found) via polling every 2 s; then report: score, counts by severity, findings grouped by severity, each with summary, why it matters, fix steps, evidence (screenshot thumbnail, tracker URL, field names), page link | frontend-engineer |
| 5.4 | Notice draft section with copy button | frontend-engineer |
| 5.5 | Print stylesheet so "Print → Save as PDF" gives a clean report | frontend-engineer |
| 5.6 | user-advocate reviews the report as an agency owner and as a non-technical founder | user-advocate |

**Branch:** `feat/m5-report-ui`
**Acceptance:** full flow works on desktop and a 375px phone (screenshots of both in the PR);
the user-advocate walkthrough (task 5.6) records each persona naming the first thing to fix,
and it matches the top finding; no AI-slop tells (ARCHITECTURE §9 checklist, ticked in the PR).

---

## M6 — Verification, monitoring, "what changed" (day 8)

| # | Task | Agent |
| --- | --- | --- |
| 6.1 | Monitors (ADR-0014): `POST /api/sites/{id}/monitors`, `GET /api/monitors/{id}`, `POST /api/monitors/{id}/verify`; token per monitor; check `<meta name="adrian-verification" content="…">` on the home page or DNS TXT `adrian-verification=…` | backend-engineer |
| 6.2 | `worker/scheduler.py`: every 10 min, enqueue re-scans for verified monitors whose last scan is older than `rescan_every_hours`; duplicates prevented by the unique index | backend-engineer |
| 6.3 | `reporting/diff.py` + `GET /api/monitors/{id}/diff`: new / fixed / unchanged by fingerprint; `ruleset_changed` flag when versions differ (ADR-0013) | backend-engineer |
| 6.4 | Monitor page (`/monitors/[id]`): verification steps, scan history, what changed, "our checks were updated" note | frontend-engineer |
| 6.5 | Tests: diff logic incl. ruleset change; scheduler only picks verified, due monitors; two scheduler runs create one scan | qa-engineer |

**Branch:** `feat/m6-monitoring`
**Acceptance:** after verifying a fixture site and changing it (add a tracker), a re-scan
shows the tracker under "new issues".

---

## M7 — Hardening and real-world run (day 9)

| # | Task | Agent |
| --- | --- | --- |
| 7.1 | Scan 30 real Indian sites (mix of Shopify, WordPress, Next.js; include BrewWeb clients only with permission). Record results in `docs/05-reviews/real-world-run.md` | qa-engineer |
| 7.2 | Measure false positives per check; fix the worst 3 | backend-engineer |
| 7.3 | Error states: unreachable site, bot-blocked, timeout, robots-disallowed — each with a friendly message | backend + frontend |
| 7.4 | Daily cleanup job for retention (ARCHITECTURE §11); structured JSON logs with scan_id/job_id/stage | backend-engineer |
| 7.5 | Adrian's own privacy notice page (what we store, how long, contact) | frontend-engineer + compliance-analyst |
| 7.6 | README: setup, architecture link, demo script | lead |

**Acceptance:** false-positive rate ≤ 10%, where FP rate = findings QA judged wrong ÷ all
findings, judged per finding in a labelled table in `real-world-run.md`, on sites approved in
OPEN_QUESTIONS Q5 only; false negatives are measured on bad-shop's planted table (target 0);
no scan crashes the worker; killing a worker
mid-scan results in the scan finishing on another worker after the lease expires; average
scan time and peak worker memory recorded in the review (input for hosting, Q4).

---

## M8 — Demo and launch prep (day 10)

- Demo script: scan bad-shop live → show tracker before consent → show fix → show notice
  draft → show "what changed" after a fix.
- **Ask Avra** about hosting, domain, and any GitHub Actions before creating them.
- Final CTO + user zoom-out review; v2 backlog written in `docs/STATUS.md`.

---

## v2 backlog (don't build now)

Second capture pass after clicking "Reject" (`consent_state="rejected"`) to prove rejecting
stops trackers — v1.1, evidence model already supports it · S3/R2 media store · per-page
scan jobs · accounts and teams · billing · agency white-label reports · email/Slack alerts · GitHub
Action/CI integration · scanning behind login · multi-language UI (Hindi, Bengali) ·
richer design system · consent-banner recommendations per platform (Shopify, WordPress).

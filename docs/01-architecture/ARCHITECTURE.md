# Architecture — Adrian v1

*Keep this file true. If the code and this file disagree, fix one of them in the same PR.*

## 1. The picture in one breath

The **web app** sends a URL to the **API**. The API saves a `scan` row and a `job` row in
**Postgres** and returns immediately. A separate **worker** process picks up the job and runs a
four-stage pipeline: **capture** (open the site in **Playwright/Chromium** behind a network
guard and collect evidence page by page) → **enrich** (optionally ask **Claude** for fuzzy
judgements, cached) → **check** (pure rules turn evidence into findings) → **score**.
Findings go back to Postgres; screenshots go to a **media store**. The web app polls the API
and shows the report when the scan is done.

```
 Browser ──► Next.js web ──HTTP/JSON──► FastAPI api ──► Postgres ◄──────── worker
                                            │                                │
                                            └──► media store ◄── screenshots ┤
                                                                             ├─ capture ─► net guard ─► Playwright ─► target site
                                                                             ├─ enrich ──► Claude API (optional, cached)
                                                                             ├─ check (pure)
                                                                             └─ score
```

## 2. Stack (and why)

| Layer | Choice | Why this, not something else |
| --- | --- | --- |
| Frontend | **Next.js 15 (App Router) + TypeScript + Tailwind CSS v4** | Avra's daily stack; file-based routing keeps pages easy to find; Tailwind + CSS-variable tokens make a v2 restyle a one-file job |
| UI components | **Hand-written, ~10 small components** | No component library in v1 = no generic look, nothing to fight later |
| Backend language | **Python 3.12** | Best ecosystem for crawling, parsing and AI; Avra knows FastAPI |
| API | **FastAPI + Pydantic v2** | Typed request/response models, free OpenAPI → TS types for the frontend |
| DB | **PostgreSQL 16** | Reliable, JSONB for flexible evidence, doubles as our job queue |
| ORM / migrations | **SQLAlchemy 2.0 (sync) + Alembic** | Standard, explicit, readable; sync code is easier to follow than async here |
| Job queue | **A `jobs` table in Postgres** (`SELECT … FOR UPDATE SKIP LOCKED`) | One less service than Redis/Celery; durable; enough for hundreds of scans/day (ADR-0003) |
| Browser automation | **Playwright for Python (Chromium)** | Captures network requests, cookies, screenshots; handles JS-heavy sites |
| AI | **Anthropic Python SDK** | Field classification + notice grading/drafting; fully optional (ADR-0005) |
| Python tooling | **uv** (deps + venv), **ruff** (lint + format), **pytest** | Fast, one tool each |
| JS tooling | **pnpm**, ESLint, Prettier | Standard |
| API testing by hand | **Bruno** collection in `bruno/` | Plain-text files in git, no cloud account (ADR-0007) |
| Local infra | **Docker Compose** for Postgres only | API/worker/web run natively for fast reloads |

## 3. Folder structure (pillars)

Each pillar is one folder with one job. A pillar only talks to the next pillar through the
interface named here.

```
backend/
├── pyproject.toml
├── alembic.ini
├── migrations/                     # Alembic migration files
├── src/adrian/
│   ├── config.py                   # reads env vars into one Settings object
│   ├── db/                         # PILLAR db: how data is stored
│   │   ├── session.py              # engine + session factory
│   │   └── models.py               # Site, Scan, Page, Finding, Job tables
│   ├── api/                        # PILLAR api: HTTP in, JSON out. No scanning here.
│   │   ├── main.py                 # FastAPI app, CORS, routers, /media static
│   │   ├── schemas.py              # Pydantic request/response shapes (the contract)
│   │   └── routes/
│   │       ├── scans.py
│   │       ├── sites.py
│   │       └── health.py
│   ├── worker/                     # PILLAR worker: picks jobs, runs the pipeline, records results
│   │   ├── main.py                 # loop: reap expired leases → claim job → run → done/failed
│   │   ├── queue.py                # enqueue / claim (SKIP LOCKED + lease) / complete / reap
│   │   ├── pipeline.py             # run_scan: capture → enrich → check → score (the only orchestrator)
│   │   └── scheduler.py            # creates re-scan jobs for verified monitors
│   ├── scanner/                    # PILLAR scanner: visits pages, collects raw evidence
│   │   ├── net_guard.py            # blocks private/internal addresses (SSRF protection)
│   │   ├── urls.py                 # URL validation + canonical origin
│   │   ├── crawler.py              # page discovery, robots.txt, limits
│   │   ├── sitemaps.py             # legal pages listed in sitemaps (M9 B2)
│   │   ├── page_capture.py         # forms, cookies, requests-before-consent, screenshot
│   │   ├── evidence.py             # Pydantic models for evidence (PageEvidence etc.)
│   │   └── trackers.py             # known tracker domains list + matcher
│   ├── ai/                         # PILLAR ai: everything that talks to Claude
│   │   ├── client.py               # thin wrapper; None when no key; budget cap
│   │   ├── cache.py                # reuse answers for identical inputs (content hash)
│   │   ├── enrich.py               # SiteEvidence → EnrichedSiteEvidence (calls the two below)
│   │   ├── classify_fields.py
│   │   ├── notice.py               # grade notice + draft notice
│   │   └── prompts/                # prompt files, commented
│   ├── checks/                     # PILLAR checks: enriched evidence in → findings out. Pure.
│   │   ├── base.py                 # Check interface, CheckMeta, Finding, severity, registry
│   │   ├── c01_privacy_notice_linked.py
│   │   ├── c02_notice_contents.py
│   │   └── …                       # one file per check, numbered like DPDP_CHECKS.md
│   ├── storage/                    # PILLAR storage: where screenshots/files live
│   │   └── media.py                # MediaStore interface + LocalMediaStore (S3/R2 later)
│   └── reporting/                  # PILLAR reporting: score, fingerprints, diff
│       ├── score.py
│       ├── fingerprint.py          # stable identity of a finding across scans
│       └── diff.py
└── tests/
    ├── conftest.py                 # test DB, fixture-site server
    ├── checks/                     # one test file per check
    ├── scanner/
    └── api/

apps/web/
├── package.json
├── src/
│   ├── app/
│   │   ├── layout.tsx
│   │   ├── page.tsx                # home: URL form + what we check
│   │   ├── scans/[id]/page.tsx     # progress → report
│   │   ├── monitors/[id]/page.tsx  # verification, scan history, what changed (M6)
│   │   └── privacy/page.tsx        # Adrian's own privacy notice
│   ├── components/                 # Button, Input, Card, Badge, ScoreRing, FindingCard, …
│   ├── lib/
│   │   ├── api.ts                  # typed fetch helpers
│   │   └── api-types.ts            # GENERATED from OpenAPI — never edit by hand
│   └── styles/
│       ├── tokens.css              # colours, spacing, radius, fonts — the restyle knob
│       └── globals.css
└── public/

fixtures/sites/
├── bad-shop/                       # planted violations, one per check
└── good-shop/                      # compliant version of the same site

bruno/                              # Bruno API collection
├── bruno.json
├── environments/local.bru
└── scans/, sites/, monitors/, checks/, health/   # one .bru file per request
```

**Dependency direction (enforced by review):**
`api → db, worker.queue, storage, checks.base (metadata only), scanner.urls + scanner.net_guard (URL validation and canonical origin only — the API never crawls)` ·
`worker → scanner, ai, checks, reporting, storage, db` ·
`ai → scanner.evidence` · `checks → scanner.evidence` ·
`scanner → (nothing internal)`.
`checks` never touches the database, the network or the AI client. That keeps every check
a pure, fast, easily tested function (ADR-0011). `EnrichedSiteEvidence` and its AI
annotation types are plain data models that live in `scanner/evidence.py`: `ai` fills them
in, `checks` reads them, and neither imports the other.

## 4. Data model

```
sites      id (uuid) · origin (unique, canonical, e.g. https://shop.example.in) · created_at
           — the TARGET being scanned. Public, shared, owns no settings.

monitors   id (uuid) · site_id → sites · verification_token · verified_at (null until verified)
           rescan_every_hours (default 168) · verification_failures · verification_lost_at
           · created_at
           — ownership is re-checked before each scheduled re-scan; 2 failures in a row pause
           the monitor (verified_at cleared, verification_lost_at set; ADR-0024).
           — an OWNER watching a site. v1 has one implicit owner; v2 adds workspace_id.
           Several monitors may watch the same site (ADR-0014).

scans      id (uuid) · site_id → sites · monitor_id → monitors (null for one-off scans)
           status: queued|running|done|failed · trigger: manual|scheduled
           ruleset_version (e.g. "2026.12.1" — bump when checks or tracker list change)
           region (where the scan ran, e.g. "ap-south-1")
           started_at · finished_at · stage_timings (JSONB: capture/enrich/check/score seconds)
           pages_found · pages_scanned · score (0–100, null until done)
           ai_used (bool) · notice_draft (text, null) · error (text, null)
           · checks_not_run (JSONB list of check ids with no result, saved at scan time) · created_at
           UNIQUE partial index: one row per site_id WHERE status IN ('queued','running')

pages      id · scan_id → scans · url · http_status · title
           screenshot_key (media-store key, not a file path) · evidence (JSONB = PageEvidence)
           glance (JSONB, null on old rows: small "what we saw" counts for the live scan
           view, computed once by the worker in reporting/glance.py) · created_at

findings   id · scan_id → scans · check_id (e.g. "C05") · result: fail|needs_review|tip|pass
           severity: critical|high|medium|low · title · summary (plain language)
           fix (plain language steps) · page_url (null = site-wide) · evidence (JSONB)
           fingerprint (hash of check_id + page path + the evidence that identifies the problem,
           e.g. tracker domain or form field name — stable across scans) · created_at

jobs       id · kind: scan · payload (JSONB, e.g. {"scan_id": …}) · status: queued|running|done|failed
           priority (0 = a person is waiting, 1 = background, e.g. scheduled re-scans)
           run_after · attempts · max_attempts (3) · lease_expires_at · last_error · created_at

ai_cache   key (hash of purpose + model + prompt version + input text) · purpose · result (JSONB)
           · cost_usd · created_at — a successful answer is reused for identical inputs (an
           unchanged privacy notice); each paid call is one row, so today's spend is one sum;
           refused or cut-off answers aren't reused and may be retried (ADR-0022)
```

Why JSONB for evidence: evidence shapes will change often while we tune checks; a column
per field would mean a migration per tweak. Pydantic models in `scanner/evidence.py` are the
real schema.

## 5. Scan flow (step by step)

1. `POST /api/scans {url}` → validate the URL (§11) → work out the **canonical origin**:
   follow redirects (each hop checked by the network guard), keep the final `https` origin,
   treat `www.` and the apex domain as the same site → upsert `site`. Because this runs
   inside an API request and contacts a stranger's server, it is tightly capped: HEAD
   requests only, **at most 3 redirects and 5 seconds in total** (a hard wall-clock limit;
   connections go only to the addresses the guard checked, ADR-0019); if the site is slower, we
   answer with a friendly "couldn't reach this site" error. (The crawler follows the site's
   own redirects again later, so nothing is lost.)
2. **Abuse and duplicate guards** (§11): if this site has a scan that finished in the last
   15 minutes, return it; if it has a scan queued or running, return that one (the partial
   unique index makes this race-safe); apply the per-IP rate limit.
3. Insert `scan` (queued, current `ruleset_version`) + `job` → return `scan`.
4. Worker claims the due job with the lowest `priority`, oldest first (`SKIP LOCKED`), so a
   person's own scan goes ahead of scheduled re-scans, and takes a **lease** (`lease_expires_at`
   = now + 10 min). It **first deletes any pages/findings left by an earlier failed attempt**
   of this scan, so retries never duplicate data. Scan → `running`.
5. **Stage 1 — capture.** Launch a **new browser for this scan** (closed at the end, so
   memory can't leak between scans). Every request the browser makes passes through the
   network guard. Crawler: robots.txt; start at home; same-origin links; prefer privacy,
   terms, contact, signup, checkout and form pages; stop at `SCAN_MAX_PAGES`. For each page,
   in a fresh context (no cookies, `consent_state="none"`): record every request and cookie
   *before any interaction*, wait for the network to settle (capped), extract forms, fields,
   checkbox defaults, footer links, consent-banner buttons, trimmed visible text; screenshot
   → media store. Never record values typed into forms (we don't type any). Save each
   `page`; bump `pages_scanned` for the progress bar.
6. **Stage 2 — enrich** (only if an AI key is set and the daily AI budget isn't spent):
   classify unclear form fields, grade the privacy notice, draft a notice. Each call checks
   `ai_cache` first. Output: `EnrichedSiteEvidence` = the evidence + AI annotations (or
   `None` annotations when AI is off or failed). AI failure never fails the scan.
7. **Stage 3 — check.** Run every registered check on `EnrichedSiteEvidence`. Checks are
   pure: same input, same output. Where an AI annotation is missing, interpretive checks use
   their keyword fallback and say `needs_review`.
8. **Stage 4 — score.** Compute fingerprints and the score (ADR-0006). Write all findings,
   the score and `stage_timings` **in one transaction**, then mark the scan `done`.
9. Any error → job retried (max 3 attempts, backoff 30 s, 2 min); on the last failure the
   scan becomes `failed` with a friendly `error`. Hard limit: when capture reaches
   `SCAN_HARD_TIMEOUT_SECONDS`, it **stops and keeps the pages already captured**; enrich,
   check and score still run on those pages, and the report says the scan is partial
   ("scanned 18 of 30 pages before the time limit"), using `pages_found` / `pages_scanned`.

Evidence is designed for later consent passes: `PageEvidence.consent_state` is `"none"` in
v1; v1.1 adds a second pass after clicking "Reject" (`"rejected"`) to prove that rejecting
actually stops trackers.

## 6. API contract

| Method | Path | Body / query | Returns |
| --- | --- | --- | --- |
| GET | `/api/health` | – | `{status, db}` |
| POST | `/api/scans` | `{url}` | `ScanOut` |
| GET | `/api/scans/{id}` | – | `ScanOut` (status, progress, score, `recent_pages`: the last 5 paths a running scan read, emails, phone numbers and tokens masked; `page_notes`: one `PageNote` per page read so far, oldest first, max 30: masked path and title, forms/fields asked for, tracker companies and cookies seen before any click, cookie banner, privacy-notice link, blocked; read from `pages.glance`, never the evidence. Both empty outside a run) |
| GET | `/api/scans/{id}/report` | – | `ReportOut` (scan + findings, problems first, each with `review_question`, `legal_basis`, `fix_group`, `screenshot_url` (ADR-0021) + pages with screenshot URLs + score deductions + notice draft + `duties_apply_from` + disclaimer); 409 until the scan is `done` |
| GET | `/api/checks` | – | list of `CheckMetaOut` (id, title, what it checks, certainty, default severity) — feeds the home page |
| GET | `/api/sites/{id}` | – | `SiteOut` |
| GET | `/api/sites/{id}/scans` | – | list of `ScanOut` |
| POST | `/api/sites/{id}/monitors` | – | `MonitorOut` (new token + verification instructions) |
| GET | `/api/monitors/{id}` | – | `MonitorOut` |
| POST | `/api/monitors/{id}/verify` | – | `MonitorOut` (checks meta tag / DNS TXT now; one guarded GET of the home page, no redirects, 10 s, 1 MB; DNS via `dnspython`; shares the per-IP limit) |
| POST | `/api/monitors/{id}/scan` | – | `ScanOut` ("Scan now" for a verified owner: 201 fresh scan, skipping the recent-result reuse; 200 `reused=true` if one is queued/running; 409 if not verified; shares the per-IP limit) |
| GET | `/api/monitors/{id}/diff` | `?from=&to=` (default: last two scans) | `DiffOut` (new / fixed / unchanged; `ruleset_changed` flag) |
| GET | `/media/{key}` | – | screenshots (v1: served by the API from local disk; later: signed URL from object storage) |

Contract rules:
- `api/schemas.py` is the source of truth. `make types` regenerates
  `apps/web/src/lib/api-types.ts` with `openapi-typescript`. Commit the generated file.
- Every endpoint has a matching request in `bruno/`.
- Errors: `{"detail": "human readable message"}` with a proper HTTP status. One exception:
  `/api/health` returns 503 with its normal `{status: "degraded", db: "unreachable"}` body,
  so monitors and the home page read one shape.

## 7. The check interface

```python
class CheckMeta(BaseModel):
    id: str              # "C05" — must match a row in DPDP_CHECKS.md
    title: str           # "Trackers load before consent" (user-facing)
    what_we_check: str   # one plain sentence, shown on the home page
    certainty: Literal["deterministic", "interpretive"]
    severity: Severity   # default severity; a Finding may override it (e.g. C05: high for
                         # advertising trackers, medium for analytics)

class Check(Protocol):
    meta: CheckMeta
    def run(self, site: EnrichedSiteEvidence) -> list[Finding]: ...   # pure: no DB, network or AI
```

Checks register themselves in `checks/base.py`'s `REGISTRY`. The code's `CheckMeta` is the
single source for titles and severity in the product (`GET /api/checks`). DPDP_CHECKS.md is
the legal reasoning; a test (`test_catalog_in_sync.py`) fails if the IDs in code and in the
doc's table differ. Adding a check = one new file + one test file + one row in
DPDP_CHECKS.md (see the `add-check` skill).

## 8. Configuration (`.env`)

```
DATABASE_URL=postgresql+psycopg://adrian:adrian@localhost:5432/adrian
ANTHROPIC_API_KEY=                 # empty = AI features off
ADRIAN_AI_MODEL=claude-sonnet-5-5  # notice grading + drafting
ADRIAN_AI_FAST_MODEL=claude-haiku-5-5  # field classification
AI_DAILY_BUDGET_USD=5              # enrich stage is skipped once today's spend reaches this
SCAN_MAX_PAGES=30
SCAN_PAGE_TIMEOUT_SECONDS=20
SCAN_HARD_TIMEOUT_SECONDS=360      # whole scan is stopped after this
SCAN_REUSE_MINUTES=15              # return a recent scan of the same site instead of re-scanning
SCAN_RATE_LIMIT_PER_IP_PER_MINUTE=10     # scan requests per visitor IP per rolling minute (ADR-0015)
ALLOW_PRIVATE_TARGETS=false        # true ONLY in tests/dev, so fixture sites on localhost can be scanned
SCAN_REGION=local                  # recorded on each scan, e.g. ap-south-1 in production
MEDIA_BACKEND=local                # local now; s3 later (Cloudflare R2 / AWS S3)
RETENTION_SCREENSHOT_DAYS=30       # for scans not attached to a monitor
RETENTION_SCAN_DAYS=90
RULESET_VERSION=2026.12.1          # bump when checks or the tracker list change (ADR-0013)
LOG_FORMAT=json                    # json in production, pretty in dev
SCAN_USER_AGENT="AdrianBot/0.1 (+https://<site>/bot)"
MEDIA_DIR=./data/media             # folder used by LocalMediaStore (MEDIA_BACKEND=local)
WEB_ORIGIN=http://localhost:3000   # CORS
NEXT_PUBLIC_API_URL=http://localhost:8000   # read by the web app: lives in apps/web/.env.local
```

The backend reads the root `.env`; Next.js reads `apps/web/.env.local`. Each has its own
`.env.example`.

## 9. Frontend design rules ("Clarity", ADR-0027)

- All colours, type roles, spacing, widths, radii, the one shadow and motion timings live in
  `styles/tokens.css` as CSS variables; Tailwind reads them (`bg-surface`, `text-title-2`,
  `rounded-card`, `max-w-wide`). Tailwind's own palette and text sizes are wiped, so a
  colour or size that isn't a token doesn't exist. Changing the brand = editing one file.
- **Dark mode** is a second set of values for the same tokens, applied on screens whose
  system setting is dark. Components never use `dark:` classes. Print always uses light.
- **Colour:** white / true-black pages, ink text, one accent (iris) for actions, links, focus
  and the current place. Severity and results own red, orange, amber, slate, green and blue,
  each with a pale tint; severity is always shape + word + colour, never colour alone.
  Hairlines (`line`) are decoration; anything you type in or press is outlined with
  `line-control` (3:1).
- **Type:** system font (San Francisco) with Inter self-hosted by `next/font` elsewhere; type
  roles `display`, `title-1…3`, `body`, `body-sm`, `label`, `score` (nothing below 13 px);
  monospace only for literal URLs and code.
- **Layout:** 8-point grid (even Tailwind steps only); widths `prose` 42 rem, `content`
  48 rem, `wide` 100 rem; radius by tier (`control`, `card`, `object`, `stage`); a single soft
  shadow, `shadow-object`, only on the page's hero object.
- **Motion:** short and calm, only behind `prefers-reduced-motion: no-preference`.
- **Brand assets** are Next.js metadata files in `src/app/` (`icon.svg`, `apple-icon.tsx`
  and `opengraph-image.tsx` drawn with `next/og`, `manifest.ts`; no `.ico`); the logo is
  `components/Logo.tsx`.
- **No AI-slop tells:** no gradients, glassmorphism, glowing blobs, emoji in UI, stock
  illustrations, "✨ Powered by AI" badges, or fake testimonials.
- Every page works on a 375px-wide phone.
- Components stay dumb (props in, markup out); data fetching lives in pages.

## 10. Testing strategy

| Layer | How |
| --- | --- |
| Checks | Unit tests with hand-built `SiteEvidence` objects. No browser, no DB. Fast. |
| Scanner | Integration tests against `fixtures/sites/*` served on localhost. Tracker requests are recorded even if they fail offline, so tests need no internet. |
| API | FastAPI `TestClient` + a throwaway test database. |
| Contract | CI regenerates `api-types.ts` from the API and fails if it differs (`contract` job). |
| End to end | CI starts Postgres, API and worker and runs the whole Bruno collection (`e2e` job). QA also runs a real scan of the fixture sites through the UI before each milestone review. |
| AI | Mock the AI client in tests; one opt-in test (`-m live_ai`) hits the real API. |
| Safety | Net-guard tests: localhost, 10.x, 169.254.169.254, IPv6 loopback, a redirect to a private IP, a page whose subresource points at a private IP, a hostname that answers public then private (DNS rebinding), a WebSocket and a service worker reaching a private IP — all blocked. |
| Queue | Two workers never run one job; an expired lease is re-queued; a retried scan has no duplicate rows. |

## 11. Security and safety

**SSRF protection (ADR-0010).** We open URLs that strangers give us inside our own servers,
so a URL must never reach our private network.
- Only `http`/`https`, ports 80/443, no usernames in URLs, max length 2,048.
- Resolve the hostname; refuse if *any* resolved IP is private, loopback, link-local
  (incl. `169.254.169.254`), multicast, reserved or a carrier-grade NAT range (IPv4 and IPv6).
- Re-check on **every redirect** and on **every request the browser makes**.
- **The browser never resolves names itself (ADR-0018).** Checking an address in Python
  and then letting Chromium look it up again leaves a gap: a hostile DNS server can answer
  "public" to us and "private" to the browser a moment later (DNS rebinding). So all browser
  traffic goes through a small forward proxy inside the worker (`--proxy-server`): the
  proxy resolves each host once, checks the IP with the network guard, and connects to
  exactly that IP. Service workers are blocked, WebSockets go through the same proxy or are
  refused, and WebRTC is limited to the proxy (no direct UDP). A Playwright `route` handler
  stays as a second layer.
- **At deploy time, egress firewall rules are mandatory** (deny private ranges and the
  cloud metadata address from the worker host): defence in depth if the code ever has a bug.
- `ALLOW_PRIVATE_TARGETS=true` exists only so tests can scan fixture sites on localhost.

**Being a good citizen.** Robots.txt respected; max pages per scan; 1 active scan per site;
recent scans reused; rate limit per IP; honest user agent; polite delay between pages.

**Cost control.** AI daily budget cap; `ai_cache`; enrich stage sends only page text we
collected — never cookies or headers.

**What we send to Anthropic.** Only what an AI judgement needs: the privacy-notice text and
form-field labels/placeholders, not the full visible text of every page (which can contain
names, e.g. testimonials). Adrian's own privacy notice says that this text is processed by
an AI provider.

**Our own data duties (we sell DPDP compliance, so we comply first).** We store public page
content and screenshots, not personal data — but screenshots can contain names (e.g.
testimonials), so: delete screenshots of unmonitored scans after 30 days and scan data after
90 days (daily cleanup job); never fill in or submit forms; publish Adrian's own privacy
notice; secrets only in env vars.

## 12. Operations

- **Where scans run:** production workers run in an **India region** (e.g. AWS ap-south-1
  / Mumbai), because many sites show different consent banners by visitor country. Each scan
  records its `region`.
- **Leases:** a claimed job's lease lasts 10 minutes and the worker renews it after each
  page. Every loop, the worker first re-queues jobs whose lease expired (a crashed worker's
  job comes back automatically). Leases are fenced by the attempt number (ADR-0019): a
  worker that lost its lease can't renew, complete or fail the job any more.
- **Idempotent retries:** a new attempt starts by deleting that scan's old pages/findings;
  findings + score are written in one transaction.
- **Scheduler:** runs inside the worker loop every 10 minutes; it can't create duplicates
  because of the one-active-scan-per-site unique index (insert conflicts are ignored).
- **Logs:** structured (JSON in production) with `scan_id`, `job_id`, `stage`, `url`;
  `stage_timings` saved on every scan. An error tracker (e.g. Sentry) comes when we deploy —
  ask Avra first.
- **Cleanup:** once a day the worker (`worker/retention.py`) applies the retention rules in
  §11: finished scans older than 90 days are deleted with their files; screenshots of scans
  older than 30 days are deleted unless the site has a *verified* monitor; done or failed
  jobs older than 7 days are deleted; saved AI answers older than 90 days are deleted.
  Queued and running scans are never touched. A failed run is retried after an hour.

## 13. Scaling path (when → what)

v1 is built for one API process, 1–2 workers and hundreds of scans a day. Each step below is
local to one pillar, because the interfaces already exist.

| Signal | Change | Touches |
| --- | --- | --- |
| Scans wait in the queue | Run more worker processes/containers (stateless, leases make it safe) | deployment only |
| Screenshots on many machines | `MEDIA_BACKEND=s3` (Cloudflare R2/S3) | `storage/media.py` |
| One scan too slow | Split a scan into per-page jobs, then a final "check + score" job | `worker/pipeline.py` |
| > ~10k jobs/day or need fan-out | Move the queue to Redis/SQS | `worker/queue.py` |
| Many teams / paying customers | `workspaces` + `users`; `monitors.workspace_id`; hosted auth | `db`, `api`, new `auth` pillar |
| Heavy report reads | Cache report JSON per finished scan (it never changes) | `api/routes/scans.py` |

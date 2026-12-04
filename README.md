# Project_Adrian

**Adrian** finds where a website falls short of India's Digital Personal Data Protection
(DPDP) Act 2023 and DPDP Rules 2025, shows the evidence, explains the fix in plain language,
and keeps watching after every change.

> Adrian finds compliance gaps. It is not legal advice.

## Status
v1 is feature-complete for a demo (scan, report, AI assist, monitoring); hardening and the
real-world run are in progress. See [docs/STATUS.md](docs/STATUS.md).

## How it works (one minute)

1. Someone pastes a URL. The **API** (FastAPI) checks it is a public website, finds its real
   address and puts a scan job in a Postgres queue.
2. A **worker** takes the job, opens up to 30 public pages in a real Chromium browser (every
   request goes through a network guard), and records forms, trackers fired before consent,
   the consent banner, the privacy notice and screenshots.
3. Optional **AI** (Claude) grades the privacy notice and drafts a better one.
4. Thirteen pure **checks** turn the evidence into findings with legal basis and fix steps,
   and a score.
5. The **web app** (Next.js) shows progress, then the report. Verified owners can turn on
   monitoring: scheduled re-scans and a "what changed" view.

Details: [Architecture](docs/01-architecture/ARCHITECTURE.md).

## Docs
- [What and why — PRD](docs/00-vision/PRD.md)
- [How it's built — Architecture](docs/01-architecture/ARCHITECTURE.md)
- [Build order — Implementation plan](docs/02-plan/IMPLEMENTATION_PLAN.md)
- [What we check — DPDP checks](docs/03-compliance/DPDP_CHECKS.md)
- [Why we chose things — Decisions](docs/04-decisions/README.md)
- [How we work — Workflow](docs/06-process/WORKFLOW.md)
- For AI agents: [CLAUDE.md](CLAUDE.md)

## Run it locally

You need: Docker Desktop, [uv](https://docs.astral.sh/uv/), Node 24+ and pnpm 11.

```bash
make setup     # install dependencies; creates .env and apps/web/.env.local from the examples
make db        # start Postgres in Docker
make migrate   # create tables
make dev       # API on http://localhost:8000, web on http://localhost:3000
```

Open http://localhost:3000. The page should say **API: healthy**.

Deploying the pilot (one Azure VM, Docker Compose, HTTPS): see [deploy/README.md](deploy/README.md).

Other commands: `make test`, `make lint`, `make types` (regenerate the web app's API types),
`make help` (list everything). API requests for manual testing live in `bruno/`: open the
folder in the [Bruno](https://www.usebruno.com/) app and pick the `local` environment.

### Optional: AI assist

Scans work fully without AI. To let Claude grade the privacy notice, classify unclear form
fields and draft a notice, put `ANTHROPIC_API_KEY=` in `.env` (never commit it). Spending
stops for the day once `AI_DAILY_BUDGET_USD` (default $5) is reached (checked before each call,
so the last call may end slightly over), and successful answers are cached, so an unchanged
site isn't paid for twice. A refused or cut-off answer isn't cached and may be retried (and
billed) on the next scan. To run the one real-API test (a fraction of a cent):
`cd backend && RUN_LIVE_AI=1 uv run pytest tests/ai/test_live_ai.py`.

## Demo script (10 minutes, all local)

Shows the full flow on `bad-shop`, a fixture site with planted problems.

1. **Allow scanning localhost.** In `.env`, set `ALLOW_PRIVATE_TARGETS=true` (demos and tests
   only: never on a server) and `SCAN_REUSE_MINUTES=0`, so step 5's re-scan isn't answered
   with the previous scan.
2. **Start everything.**
   ```bash
   make db && make migrate
   python3 -m http.server 8765 --directory fixtures/sites/bad-shop &   # the demo site
   make dev
   ```
3. **Scan.** Open http://localhost:3000, enter `http://127.0.0.1:8765` and start. The scan page
   counts pages as they are checked (about a minute).
4. **Walk through the report.**
   - The score and the strip under it: each block is one problem's deduction.
   - "Fix these first": the Meta Pixel fires before any consent, the newsletter form has no
     notice, and the cookie banner has no way to say no.
   - Open a finding: what we saw (with a screenshot), the legal basis, the fix steps, and the
     yes/no question for checks that need a person to confirm.
   - The drafted privacy notice (with AI on), ready to copy.
   - Print the page (Ctrl/Cmd+P): the report has a print layout for clients.
5. **Monitoring.** Click "Watch this site for changes". The monitor page shows how to prove
   ownership (a meta tag or a DNS record). To try it, add the shown
   `<meta name="adrian-verification" ...>` tag to `fixtures/sites/bad-shop/index.html`, click
   "Check now", then undo the change. Fix something (for example remove the Meta Pixel
   script), click "Scan now", and the monitor page lists it under "Fixed".
6. **Stop.** `Ctrl+C` stops `make dev`; `kill %1` stops the demo site. Put
   `ALLOW_PRIVATE_TARGETS=false` and `SCAN_REUSE_MINUTES=15` back.

## Running it for real: data and logs

- **Retention.** Once a day the worker deletes scans older than `RETENTION_SCAN_DAYS` (90) with
  their screenshots, removes screenshots older than `RETENTION_SCREENSHOT_DAYS` (30) unless the
  site has a verified monitor, and deletes finished queue jobs after 7 days.
- **Logs.** `LOG_FORMAT=json` writes one JSON object per line; every line written during a
  scan carries `job_id`, `scan_id` and `stage` (capture, enrich, checks).
- **Measured cost of a scan** (local, 21 pages): about a minute, and 0.5 GB of memory at peak
  for the worker and its browser. See
  [the measurements](docs/05-reviews/m7-measurements-2026-12-04.md).

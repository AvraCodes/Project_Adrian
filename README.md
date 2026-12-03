# Project_Adrian

**Adrian** finds where a website falls short of India's Digital Personal Data Protection
(DPDP) Act 2023 and DPDP Rules 2025, shows the evidence, explains the fix in plain language,
and keeps watching after every change.

> Adrian finds compliance gaps. It is not legal advice.

## Status
Planning complete; building v1. See [docs/STATUS.md](docs/STATUS.md).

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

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
*(Filled in during milestone M0.)*

```bash
make setup     # install dependencies
make db        # start Postgres
make migrate   # create tables
make dev       # API on :8000, worker, web on :3000
```

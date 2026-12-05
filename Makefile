# One-word commands for Adrian. Run `make help` to list them.
#
# Big picture: the backend (Python, managed by uv) lives in backend/, the web app
# (Next.js, managed by pnpm) in apps/web/, and Postgres runs in Docker. Each target
# below just calls the right tool in the right folder, so nobody has to remember paths.

.PHONY: help setup db db-stop migrate dev dev-api dev-worker dev-web test lint types web-check

help:  ## list commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-9s %s\n", $$1, $$2}'

setup:  ## install backend + frontend dependencies and the Chromium browser
	@test -f .env || cp .env.example .env
	@test -f apps/web/.env.local || cp apps/web/.env.example apps/web/.env.local
	cd backend && uv sync
	cd backend && uv run playwright install chromium
	cd apps/web && pnpm install

db:  ## start Postgres in Docker and wait until it accepts connections
	docker compose up -d --wait db

db-stop:  ## stop Postgres (data is kept)
	docker compose stop db

migrate:  ## apply database migrations
	cd backend && uv run alembic upgrade head

# `make dev` runs the API, the worker (which picks up scan jobs) and the web app side by
# side; Ctrl-C stops all three.
dev:  ## run API (:8000), worker and web (:3000) together
	$(MAKE) -j3 dev-api dev-worker dev-web

dev-api:
	cd backend && uv run uvicorn adrian.api.main:app --reload --port 8000

dev-worker:
	cd backend && uv run python -m adrian.worker.main

dev-web:
	cd apps/web && pnpm dev

test:  ## backend tests + frontend type check + frontend component tests
	cd backend && uv run pytest
	cd apps/web && pnpm typecheck
	cd apps/web && pnpm test

lint:  ## ruff (lint + format check) + eslint
	cd backend && uv run ruff check . && uv run ruff format --check .
	cd apps/web && pnpm lint

types:  ## regenerate apps/web/src/lib/api-types.ts from the API's OpenAPI schema
	cd backend && uv run python -m adrian.api.export_openapi > ../apps/web/openapi.json
	cd apps/web && pnpm exec openapi-typescript openapi.json -o src/lib/api-types.ts && rm openapi.json

# Opens the running web app in Chromium (the scanner's Playwright, so nothing new to
# install) and asserts the layout rules from the round-2 plan §7: reduced motion, no
# sideways scroll at 390 px, the hero above the fold, the wide container, paragraph width
# and the report's print layout. Exits non-zero if any fail. SHOTS=dir also saves
# screenshots at 390/1024/1440/1920 px in light and dark.
web-check:  ## assert web layout rules in a real browser (URL=..., SHOTS=dir)
	cd backend && uv run python ../scripts/web_check.py "$(or $(URL),http://localhost:3000)" $(if $(SHOTS),--shots "$(SHOTS)")

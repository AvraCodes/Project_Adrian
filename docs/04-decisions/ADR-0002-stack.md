# ADR-0002: Python backend, Next.js frontend

- Date: 2026-12-02
- Status: Accepted
- Asked Avra? He asked for "the best possible choices"; this matches his existing skills.

## Context
The core of Adrian is crawling pages, parsing HTML and calling an AI model. The UI is a few
pages: a form, a progress view, a report, a site page.

## Decision
Backend in Python 3.12 (FastAPI, SQLAlchemy, Alembic, Playwright for Python, Anthropic SDK).
Frontend in Next.js 15 + TypeScript + Tailwind v4. Contract via OpenAPI → generated TS types.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Python backend + Next.js (chosen) | Strong crawling/parsing/AI libraries; Avra knows FastAPI + Next.js; typed contract both sides | Two languages |
| All TypeScript (Next.js API routes + Node worker) | One language | Long-running scans don't fit serverless API routes; Python parsing/AI tooling is richer |
| Django full-stack | Batteries included | Heavier, server-rendered UI is harder to make feel modern; less familiar |

## Consequences
Two toolchains, mitigated by the Makefile. Generated types keep the frontend honest when the
API changes.

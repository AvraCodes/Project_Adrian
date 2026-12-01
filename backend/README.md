# Adrian backend

Python 3.12 backend for Adrian, managed with [uv](https://docs.astral.sh/uv/). Settings come
from the repo-root `.env` (copy `.env.example`); see `docs/01-architecture/ARCHITECTURE.md`.

What's here now (M0): a FastAPI app with `GET /api/health`, settings, the database
connection, and an empty Alembic setup. Code lives in `src/adrian/`, one folder per pillar:

- `api/` HTTP in, JSON out (`main.py`, `schemas.py`, `routes/`)
- `db/` database engine and sessions (models arrive in M1)
- `config.py` every setting in one `Settings` object
- Coming later: `worker/`, `scanner/`, `ai/`, `checks/`, `storage/`, `reporting/`

Run from the repo root with `make` (`make db`, `make migrate`, `make dev-api`), or here:

```
uv sync                                   # install deps into .venv
uv run pytest                             # tests (needs Postgres: `make db`)
uv run ruff check . && uv run ruff format --check .
uv run alembic upgrade head               # apply migrations
```

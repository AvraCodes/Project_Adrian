# ADR-0007: Bruno for the API collection

- Date: 2026-12-02
- Status: Proposed — waiting for Avra's confirmation (OPEN_QUESTIONS Q1)
- Asked Avra? Yes — he asked to "create a new db as required in bruno". Bruno is an API
  client, not a database, so we read this as: Postgres is the database, and a Bruno collection
  documents and tests every API endpoint.

## Context
We need a quick way for humans to call the API by hand and see real responses.

## Decision
A Bruno collection in `bruno/`, committed to git, with a `local` environment. Every endpoint
has a request with example body and a short doc block. The database is PostgreSQL 16 in Docker.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Bruno (chosen) | Plain-text `.bru` files in git; offline; free | Team needs the Bruno app |
| Postman | Popular | Cloud account, collections not naturally in git |
| Only FastAPI `/docs` | Zero setup | No saved requests or environments |

## Consequences
The integration-engineer keeps `bruno/` in sync with every API change.

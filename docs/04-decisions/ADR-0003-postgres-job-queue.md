# ADR-0003: Postgres table as the job queue

- Date: 2026-12-02
- Status: Accepted
- Asked Avra? No — internal and easy to replace.

## Context
Scans take 1–3 minutes, so the API must hand them to a background worker. Re-scans also need
scheduling.

## Decision
A `jobs` table. Workers claim work with `SELECT … FOR UPDATE SKIP LOCKED`, so two workers
never take the same job. `run_after` handles delays and retries.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Postgres jobs table (chosen) | No extra service; jobs survive restarts; one place to inspect state with SQL | Polling every 2 s; not built for thousands of jobs per second |
| Redis + RQ / Celery | Mature, fast | Extra service to run and host; more moving parts |
| FastAPI BackgroundTasks | Zero setup | Jobs die with the API process; no retries; no separate scaling |

## Consequences
Simple to run and debug. Revisit if we exceed ~10k scans/day or need fan-out; the queue lives
behind `worker/queue.py`, so swapping it touches one file.

# ADR-0004: Synchronous Python code

- Date: 2026-12-02
- Status: Accepted
- Asked Avra? No.

## Context
Readability is a top requirement: anyone should follow the logic from the comments. Async
code (await everywhere, event loops) is harder to read and debug for newcomers.

## Decision
Use synchronous SQLAlchemy sessions, sync FastAPI endpoints (FastAPI runs them in a thread
pool), and Playwright's sync API in the worker. Concurrency = run more worker processes.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Sync everywhere (chosen) | Easiest to read, test and debug | One page at a time per worker |
| Async everywhere | Higher throughput per process | Harder code, subtle bugs, little benefit at v1 scale |

## Consequences
To go faster, run 2–4 worker processes. Revisit only if profiling shows the worker is the
bottleneck at real load.

# ADR-0008: No login in v1

- Date: 2026-12-02
- Status: Proposed — waiting for Avra's confirmation (OPEN_QUESTIONS Q2)
- Asked Avra? Yes.

## Context
Accounts, passwords and sessions take days and add security risk. v1 is a demo and an
internal tool for BrewWeb and early agency pilots.

## Decision
No user accounts in v1. Anyone with the app can run a scan; scan and site pages are reachable
by their unguessable UUID links. Monitoring requires site-ownership verification, which
prevents watching other people's sites. Add rate limiting per IP on `POST /api/scans`.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| No auth + UUID links + verification (chosen) | Fast to build; enough for demo and pilots | Anyone with a link sees a report; no per-user history |
| Magic-link email login | Simple UX | Needs email provider, sessions, more testing |
| Hosted auth (Clerk / Supabase Auth) | Quick, secure | External account and cost; still integration work |

## Consequences
Before any public launch, add auth (likely hosted). Data model already has `sites`, so adding
`users` and `teams` later is additive.

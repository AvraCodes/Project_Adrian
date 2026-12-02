# Review — Architecture (pre-build), 2026-12-02

Lens: technical architect. Constraint: a startup — no need to handle industry-level scale
now, but the design must have a clear, cheap path to scale.

## How findings are weighted

- **Impact** (1–5): how bad it is if it bites.
- **Likelihood** (1–5): how likely it bites during v1 or the first pilots.
- **Risk = Impact × Likelihood** (max 25).
- **Effort**: S (< half a day), M (1–2 days), L (more).
- **Decision**: *Fix now* (change the plan) · *Design for* (shape the data/interfaces now,
  build later) · *Keep* (the current choice is right).

## Findings

| # | Finding | I | L | Risk | Effort | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| F1 | **SSRF.** We load arbitrary user-supplied URLs in a server-side browser. A URL (or a redirect, or a subresource, or DNS rebinding) can point at `localhost`, the private network or the cloud metadata service (`169.254.169.254`). Plan only said "no private IPs in production mode". | 5 | 4 | **20** | M | Fix now |
| F2 | **Flow contradiction + impure checks.** Flow ran checks (step 6) *before* AI (step 7), yet C02/C07/C10/C12 need AI. Passing the AI client into checks also makes checks slow, costly and non-deterministic. | 4 | 5 | **20** | S | Fix now |
| F3 | **Screenshots on local disk.** API and worker will run on different machines/containers on most hosts, and many hosts have ephemeral disks. Screenshots would vanish or be unreachable. | 4 | 4 | **16** | S | Fix now |
| F4 | **Retries not idempotent.** A scan that fails halfway and is retried would write duplicate pages and findings. | 4 | 4 | **16** | S | Fix now |
| F5 | **Monitoring false alarms.** "What changed" compares findings across scans, but if we change a check or the tracker list between scans, users see fake "new issues". Matching on "check + page + key evidence" was undefined and fragile. | 4 | 4 | **16** | S | Fix now |
| F6 | **Stuck jobs.** If a worker crashes mid-scan, its job stays `running` forever. | 4 | 3 | **12** | S | Fix now |
| F7 | **Scan location changes results.** Many sites show consent banners by visitor country. Scanning from a US/EU data centre can show a GDPR banner Indian users never see, which skews C05/C06. | 4 | 3 | **12** | S | Fix now |
| F8 | **Abuse of a public scanner.** With no login, anyone can make our servers crawl a third-party site repeatedly, and burn our AI budget. | 3 | 4 | **12** | S | Fix now |
| F9 | **Canonical site identity.** `http://`, `https://`, `www.` and the apex domain become different "sites"; redirects aren't followed when deciding the origin. | 3 | 4 | **12** | S | Fix now |
| F10 | **Ownership on the global `sites` row.** Verification + schedule lived on `sites` (unique per origin). When two agencies, or an agency and its client, both monitor one site, this breaks, and adding accounts later means a painful migration. | 3 | 3 | 9 | S | Fix now (`monitors` table) |
| F11 | **Duplicate scheduling.** With 2+ workers, each scheduler loop can enqueue the same re-scan. | 3 | 3 | 9 | S | Fix now |
| F12 | **Check metadata in two places.** Titles/severity/IDs in DPDP_CHECKS.md *and* code will drift; the home page list had no source. | 3 | 3 | 9 | S | Fix now |
| F13 | **No hard limits per scan.** No overall timeout; one browser reused across scans can leak memory. | 3 | 3 | 9 | S | Fix now |
| F14 | **We'd fail our own test.** A DPDP tool that stores screenshots and scan data with no retention policy or privacy notice is a credibility risk. | 3 | 3 | 9 | S | Fix now |
| F15 | **Repeated AI cost.** Re-scans re-grade an unchanged privacy notice every time. | 2 | 4 | 8 | S | Fix now (cache by content hash) |
| F16 | **Thin observability.** No plan for logs/timings, so debugging real-site failures will be guesswork. | 2 | 4 | 8 | S | Fix now (structured logs + timings); error tracker later |
| F17 | **Only the "before consent" state is captured.** We can't verify that clicking "Reject" actually stops trackers, which is the most valuable C06 evidence. | 4 | 2 | 8 | M | Design for (evidence carries `consent_state`); build in v1.1 |
| F18 | **One big job per scan.** No per-page parallelism. | 2 | 2 | 4 | M | Design for (scaling path); keep for v1 |
| F19 | Postgres table as queue instead of Redis/Celery | – | – | – | – | Keep — right for v1; swap point is one file |
| F20 | Sync Python code | – | – | – | – | Keep — readability wins; scale with more worker processes |
| F21 | Polling every 2 s instead of SSE/WebSockets | – | – | – | – | Keep — simplest thing that works |
| F22 | No login in v1 | – | – | – | – | Keep — now safer thanks to F8/F10 |
| F23 | Monorepo with pillars, pure checks, optional AI, generated TS types, fixture sites | – | – | – | – | Keep — these are the plan's strengths |

## What changed in the docs

| Finding | Change | Where |
| --- | --- | --- |
| F1 | Network guard: validate scheme/port, resolve DNS and block private/reserved IPs, re-check on every redirect and **every browser request** via Playwright request interception; `ALLOW_PRIVATE_TARGETS` only for tests | ARCHITECTURE §11, ADR-0010, plan M1/M2, CLAUDE.md rule 9 |
| F2 | Pipeline is now **capture → enrich (AI) → check (pure) → score**. Checks receive `EnrichedSiteEvidence`, never an AI client | ARCHITECTURE §1/§5/§7, ADR-0011, plan M3/M4, agent + skill text |
| F3 | `storage/` pillar with a `MediaStore` interface; v1 ships local disk; S3-compatible store (e.g. Cloudflare R2) is a drop-in later. DB stores keys, not paths | ARCHITECTURE §3/§4, ADR-0012 |
| F4 | Each attempt deletes that scan's pages/findings first, then writes; findings written in one transaction at the end | ARCHITECTURE §5/§12 |
| F5 | `scans.ruleset_version` + `findings.fingerprint`; diff only compares scans with the same ruleset, otherwise it labels changes "rule update" | ARCHITECTURE §4, ADR-0013, plan M6 |
| F6 | Job leases: `lease_expires_at`; a reaper re-queues expired leases | ARCHITECTURE §4/§12, plan M1 |
| F7 | Scan from an India region; region recorded on each scan | ARCHITECTURE §12, OPEN_QUESTIONS Q4 |
| F8 | Reuse a scan of the same site from the last 15 min; 1 active scan per target site; rate limit per IP; daily AI budget cap | ARCHITECTURE §11, plan M1/M4 |
| F9 | Canonical origin = final https origin after redirects; `www.` and the apex domain treated as the same site | ARCHITECTURE §5 |
| F10 | New `monitors` table (owner-side: verification, schedule) separate from `sites` (target) | ARCHITECTURE §4/§6, ADR-0014, plan M6 |
| F11 | Partial unique index: at most one queued/running scan per site | ARCHITECTURE §4/§12 |
| F12 | Check metadata lives in code; `GET /api/checks` serves it; a test fails if code and DPDP_CHECKS.md IDs disagree | ARCHITECTURE §6/§7, plan M3, add-check skill |
| F13 | Hard scan timeout (6 min); a new browser per scan | ARCHITECTURE §8/§12 |
| F14 | Retention: unmonitored scans' screenshots deleted after 30 days, scan data after 90; never store values typed into forms; Adrian's own privacy notice is a v1 must-have | PRD, ARCHITECTURE §11 |
| F15 | `ai_cache` table keyed by content hash + purpose + model | ARCHITECTURE §4 |
| F16 | Structured JSON logs carrying scan_id/job_id; per-stage timings stored on the scan | ARCHITECTURE §12 |
| F17 | `PageEvidence.consent_state` (`none` now; `rejected`/`accepted` in v1.1) | ARCHITECTURE §5, v2 backlog |
| F18 | Scaling path table | ARCHITECTURE §13 |

## Top 3 risks after the changes

1. **Legal accuracy** of the checks — still the biggest product risk; lawyer review before launch.
2. **Bot protection** (Cloudflare etc.) blocking scans of real sites — measure in M7; report "blocked" honestly.
3. **False positives** on real sites — M7 target ≤ 10%.

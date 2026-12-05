# Decisions (ADRs)

One file per decision: `ADR-<number>-<short-name>.md`. Never edit an accepted ADR's decision;
write a new ADR that supersedes it and link both ways.

| # | Decision | Status |
| --- | --- | --- |
| 0001 | [Monorepo split into pillars](ADR-0001-monorepo-pillars.md) | Accepted |
| 0002 | [Python backend, Next.js frontend](ADR-0002-stack.md) | Accepted |
| 0003 | [Postgres table as the job queue](ADR-0003-postgres-job-queue.md) | Accepted |
| 0004 | [Synchronous Python code](ADR-0004-sync-code.md) | Accepted |
| 0005 | [AI is optional and never the only judge](ADR-0005-ai-optional.md) | Accepted |
| 0006 | [Simple weighted score](ADR-0006-scoring.md) | Accepted |
| 0007 | [Bruno for the API collection](ADR-0007-bruno.md) | Accepted (Q1) |
| 0008 | [No login in v1](ADR-0008-no-auth-v1.md) | Accepted (Q2) |
| 0009 | [Hand-written UI with design tokens](ADR-0009-ui-tokens.md) | Accepted |
| 0010 | [Network guard against SSRF](ADR-0010-ssrf-network-guard.md) | Accepted (refined by 0018) |
| 0011 | [Pipeline: capture → enrich → check → score](ADR-0011-pipeline-enrich-then-check.md) | Accepted (refines 0005) |
| 0012 | [Media store interface for screenshots](ADR-0012-media-store.md) | Accepted |
| 0013 | [Ruleset versions and finding fingerprints](ADR-0013-ruleset-version-fingerprints.md) | Accepted |
| 0014 | [Separate sites (targets) from monitors (owners)](ADR-0014-sites-vs-monitors.md) | Accepted |
| 0015 | [Per-IP scan rate limit kept in memory](ADR-0015-in-memory-rate-limit.md) | Accepted |
| 0016 | [CI checks and a protected `main`](ADR-0016-ci-and-branch-protection.md) | Accepted (amended by 0017) |
| 0017 | [Review board, AI reviewers, "nothing breaks main"](ADR-0017-review-board.md) | Accepted |
| 0018 | [Browser reaches the internet only through a checking proxy](ADR-0018-browser-egress-proxy.md) | Accepted (refines 0010) |
| 0019 | [Pinned, deadline-bound origin check and fenced job leases](ADR-0019-pinned-origin-check-and-lease-fencing.md) | Accepted |
| 0020 | [Legal scope of the v1 checks](ADR-0020-legal-scope-of-v1-checks.md) | Accepted |
| 0021 | [Actionable findings and a no-cost "tip" result](ADR-0021-actionable-findings.md) | Accepted |
| 0022 | [How Adrian calls Claude (M4)](ADR-0022-how-adrian-calls-claude.md) | Accepted |
| 0023 | [Monitoring v1: browser-saved site list and printable report](ADR-0023-monitoring-v1-scope.md) | Accepted |
| 0024 | [Re-check ownership before every scheduled scan](ADR-0024-re-check-ownership.md) | Accepted |
| 0025 | [Frontend component tests with Vitest](ADR-0025-frontend-component-tests.md) | Accepted |
| 0026 | [Host the pilot on one Mumbai VM](ADR-0026-hosting-one-mumbai-vm.md) | Accepted |
| 0027 | [Brand direction "Clarity"](ADR-0027-brand-direction.md) | Accepted |
| 0028 | [Scan quality before polish; cap and watch the worker](ADR-0028-scan-quality-before-polish.md) | Accepted |

## Template

```markdown
# ADR-XXXX: <decision in a few words>

- Date: YYYY-MM-DD
- Status: Proposed | Accepted | Superseded by ADR-YYYY
- Asked Avra? yes/no (link to OPEN_QUESTIONS entry)

## Context
What problem were we facing? What forced a choice?

## Decision
What we chose, in one or two sentences.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |

## Consequences
What gets easier, what gets harder, and when we'd revisit this.
```

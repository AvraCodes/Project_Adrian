# ADR-0025: Frontend component tests with Vitest and React Testing Library

- Date: 2026-12-04
- Status: Accepted
- Asked Avra? Yes. Q15, option A, approved 2026-12-04.

## Context
The web app had no automated tests. CI only linted, type-checked and built it. The report
and monitor pages carry most of the product's meaning, and their wording and states
(needs review, not checked this time, verification lost) can break silently.

## Decision
- Add `vitest`, `@testing-library/react`, `@testing-library/jest-dom` and `jsdom` as
  **dev-only** dependencies of `apps/web`. Nothing ships to the browser.
- Component tests render pages and components against recorded API answers (fixture JSON
  files typed with the generated API types). They make no network calls.
- `pnpm test` runs them, and so does `make test`.
- Running them in CI needs one extra step in the web job of the workflow file. That edit
  is Avra's to approve (CLAUDE.md §7), so it is proposed separately.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| A: Vitest + RTL component tests (chosen) | Fast; no browser in CI; dev-only | Doesn't catch layout or real-browser bugs |
| B: Playwright end-to-end tests in CI | Tests the real thing | Slow; needs the API and DB in CI; changes a workflow |

## Consequences
We may add Playwright end-to-end tests later if component tests miss real bugs.

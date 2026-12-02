---
name: zoom-out-review
description: Use at the end of each milestone and every ~5 merged PRs in Project_Adrian — steps back from building to review progress from CTO, user, QA and backend perspectives and surface the top risks to Avra.
---

# Zoom-out review

Purpose: stop, look at the whole project as a CTO, a user, QA and a backend engineer would,
and correct course early.

1. **Gather facts** (yourself, quickly): current milestone and %, PRs merged since the last
   review (`git log --oneline`), test results (`make test`), open questions, STATUS.md.
2. **Run perspectives as sub-agents, in parallel where possible**, each with that fact sheet
   in its brief:
   - `cto-reviewer` → architecture, scope, debt, security, cost, top risks
   - `user-advocate` → walk the product as Riya (agency) and Karan (founder)
   - `qa-engineer` → run fixture scans, count false positives/negatives, list bugs
   - `backend-engineer` (review-only brief: "do not edit files") → data model, queue,
     scanner robustness, performance
3. **Write** `docs/05-reviews/review-<milestone>-<YYYY-MM-DD>.md` using the template in
   `docs/05-reviews/README.md`. Merge duplicates; keep it short and specific.
4. **Decide** the top 3 risks and a concrete action for each. Anything that changes scope,
   order or the stack goes to Avra as a DECISION NEEDED (CLAUDE.md §6).
5. **Update** `docs/STATUS.md` ("Last review" link) and commit on a `docs/review-<milestone>`
   branch; include it in the next PR or open a small docs PR.
6. **Tell Avra** in chat: where we are, the top 3 risks, and any decisions needed.

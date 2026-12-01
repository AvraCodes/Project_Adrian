---
name: ship-pr
description: Use when a task group is finished and ready for review in Project_Adrian — verifies, commits, pushes and opens a pull request with a full progress update for Avra.
---

# Shipping a pull request

1. **Verify for real.** Run `make lint` and `make test`. For UI work, run the app and look
   at the changed screens at desktop width and at 375px. Fix failures before continuing.
2. **Review your own diff** (`git diff main...HEAD`). Remove debug prints, stray files,
   unrelated changes. Every new block has a plain-English comment.
3. **Docs.** Update `docs/STATUS.md` (done / in progress / next / blockers). Update
   ARCHITECTURE, DPDP_CHECKS or README if behaviour changed. Write ADRs for any decision.
4. **Commits** follow `docs/06-process/WORKFLOW.md` §2. Squash noise commits ("wip", "fix
   typo") into meaningful ones before pushing.
5. **Push and open the PR:**
   ```bash
   git push -u origin <branch>
   gh pr create --base <main, or the branch of the PR below it> --assignee AvraCodes \
     --title "M<n>: <change in plain words>" \
     --body-file <filled copy of .github/pull_request_template.md>
   ```
   Fill every template section: stage, done, left, next steps, how to test, decisions, risks.
6. **Answer the reviewers.** Watch `gh pr checks <n>`. The architect and QA agents and
   CodeRabbit comment on the PR; fix every real finding with a new commit and reply on the
   thread (or explain with evidence why a finding is wrong).
7. **Tell Avra** in chat: PR link + three lines (what it does, how to test, anything he must
   decide) + the review state. **Only Avra merges**: never merge, never enable auto-merge.
8. If this PR completes a milestone or is the ~5th since the last review, run the
   `zoom-out-review` skill next.

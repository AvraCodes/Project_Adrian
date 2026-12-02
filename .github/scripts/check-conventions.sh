#!/usr/bin/env bash
# House-rule checks for a pull request (run by the "conventions" job in ci.yml).
#
# Big picture: CLAUDE.md and docs/06-process/WORKFLOW.md set a few rules that are easy to
# forget and easy for a machine to check. For the commits between BASE_SHA and HEAD_SHA:
#   1. Every commit message follows Conventional Commits: "type(scope): what changed".
#   2. docs/STATUS.md is updated in every PR (CLAUDE.md rule 7), once it exists on the base.
#   3. If check logic or the tracker list changed, RULESET_VERSION was bumped (ADR-0013).
# Each failure prints a plain message saying how to fix it. Exit code 1 = at least one failed.
#
# Inputs (environment): BASE_SHA, HEAD_SHA, EVENT_NAME, PR_AUTHOR (empty on pushes to main),
# PR_LABELS (comma-separated; "skip-status" waives rule 2 for tiny fixes).

set -uo pipefail

failed=0
fail() { echo "::error::$1"; failed=1; }

# On the very first push to a branch there is no "before" commit; nothing to compare.
if [ -z "${BASE_SHA:-}" ] || [ "$BASE_SHA" = "0000000000000000000000000000000000000000" ]; then
  echo "No base commit to compare against; skipping."
  exit 0
fi

# Compare against the point where this branch left its base, not the base's latest commit.
merge_base=$(git merge-base "$BASE_SHA" "$HEAD_SHA")
changed_files=$(git diff --name-only "$merge_base" "$HEAD_SHA")

# --- 1. Conventional commit messages --------------------------------------------------------
# Merge commits (e.g. "Merge branch 'main' into feat/x") are made by git/GitHub, not by
# us, so they are skipped.
pattern='^(feat|fix|docs|test|refactor|chore|ci|perf|build|revert)(\([a-z0-9-]+\))?!?: .+'
while IFS= read -r line; do
  sha=${line%% *}
  subject=${line#* }
  if ! [[ "$subject" =~ $pattern ]]; then
    fail "Commit ${sha:0:7} \"$subject\" is not a conventional commit. Use: type(scope): what changed  (see docs/06-process/WORKFLOW.md §2)"
  fi
done < <(git log --no-merges --format='%H %s' "$merge_base..$HEAD_SHA")

# --- 2. STATUS.md updated --------------------------------------------------------------------
# Only for pull requests (on main the PR already passed this), only once STATUS.md exists
# on the base branch; Dependabot PRs and PRs labelled "skip-status" are exempt.
if [ "${EVENT_NAME:-pull_request}" = "pull_request" ] && git cat-file -e "$merge_base:docs/STATUS.md" 2>/dev/null; then
  if [ "${PR_AUTHOR:-}" != "dependabot[bot]" ] && [[ ",${PR_LABELS:-}," != *",skip-status,"* ]]; then
    if ! grep -qx 'docs/STATUS.md' <<<"$changed_files"; then
      fail "docs/STATUS.md was not updated. Every PR updates the status board (CLAUDE.md rule 7), or add the 'skip-status' label for a tiny fix."
    fi
  fi
fi

# --- 3. RULESET_VERSION bumped when checks or trackers change ----------------------------------
# Changing what a check does, or which trackers we know, changes scan results, so the
# version stored on each scan must change too, or "what changed" diffs would lie. We compare
# the actual value (not just "a line mentioning it changed"), and the two places that
# hold it must agree.
ruleset_in_config() { git show "$1:backend/src/adrian/config.py" 2>/dev/null | sed -nE 's/.*ruleset_version: str = "([^"]+)".*/\1/p'; }
ruleset_in_env()    { git show "$1:.env.example" 2>/dev/null | sed -nE 's/^RULESET_VERSION=([^ #]+).*/\1/p'; }

if grep -qE '^backend/src/adrian/(checks/|scanner/.*tracker)' <<<"$changed_files"; then
  old_version=$(ruleset_in_config "$merge_base")
  new_version=$(ruleset_in_config "$HEAD_SHA")
  if [ -z "$new_version" ] || [ "$old_version" = "$new_version" ]; then
    fail "Check logic or the tracker list changed but RULESET_VERSION was not bumped (still '$new_version' in backend/src/adrian/config.py, ADR-0013)."
  fi
fi
env_version=$(ruleset_in_env "$HEAD_SHA")
config_version=$(ruleset_in_config "$HEAD_SHA")
if [ -n "$env_version" ] && [ -n "$config_version" ] && [ "$env_version" != "$config_version" ]; then
  fail "RULESET_VERSION differs: .env.example says '$env_version', config.py says '$config_version'. Keep them the same."
fi

if [ "$failed" -eq 0 ]; then
  echo "All convention checks passed."
fi
exit "$failed"

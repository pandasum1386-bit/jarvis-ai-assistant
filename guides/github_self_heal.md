---
name: github_self_heal
description: Connect to GitHub via gh/git, inspect failed Actions build logs, self-diagnose syntax and unit tests, fix bugs with edit_file, re-test until green, and push verified updates.
---

# GitHub & Self-Debug / Self-Fix Skill

Use this workflow whenever the user asks JARVIS to **connect to GitHub**, **check/fix a failed build**, **debug himself**, **fix a bug**, or **push an update**.

## 0. Rules
- **Verify before claiming fixed**: Never say a bug is fixed until `self_diagnose_and_test` returns `PASS`.
- **Confirm destructive git/GitHub actions**: Always confirm before `git push --force`, `git reset --hard`, `git clean -f`, or deleting repos/branches.
- **Minimal edits only**: Fix the root cause with `edit_file`; do not rewrite unrelated files or break working features (especially voice chat).
- **Reply in 1 short sentence**: Summarize what was fixed and whether tests/build passed.

---

## 1. Check GitHub Connection & Status
1. Call `github_cli` with `args: "auth status"` to verify login.
   - If not logged in, tell the user to run `gh auth login` in a terminal once.
2. Call `git_command` with `args: "status --short"` to see the current branch and changed files.
3. To inspect recent CI/EXE builds:
   - `github_cli` with `args: "run list --limit 5"`
4. To inspect a failed build log:
   - `github_cli` with `args: "run view <run_id> --log-failed"`

---

## 2. Self-Debug & Self-Fix Loop
Run this loop continuously until every check passes:

1. **DIAGNOSE**: Call `self_diagnose_and_test` (optionally pass `pattern` for a targeted test file).
2. **READ ERROR**: Inspect the exact filename, line number, and traceback from `[SYNTAX ERRORS]`, `[UNIT TESTS]`, or `gh run view --log-failed`.
3. **LOCATE CODE**: Call `read_file` or `grep_search` on the failing file and surrounding lines.
4. **PATCH**: Call `edit_file` with the smallest clean fix.
5. **RE-TEST**: Call `self_diagnose_and_test` again. If it fails, loop back to step 2 and fix the next error.
6. **COMMIT & PUSH** (when user asked to update GitHub / rebuild EXE):
   - `git_command` with `args: "diff --stat"`
   - `git_command` with `args: "add <changed_files>"`
   - `git_command` with `args: "commit -m \"<short clear message>\""`
   - `git_command` with `args: "push origin main"`
7. **VERIFY BUILD**: Call `github_cli` with `args: "run list --limit 2"` to confirm the new GitHub Actions build started cleanly.

---

## 3. Useful GitHub Commands (`github_cli`)
- List your repos: `repo list --limit 10`
- Clone a repo: `repo clone owner/repo`
- List PRs / issues: `pr list` / `issue list`
- View a PR / issue: `pr view <number>` / `issue view <number>`
- Check latest release: `release list --limit 5`
- Check Actions runs: `run list --limit 5`
- View failed log: `run view <id> --log-failed`

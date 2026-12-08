---
description: "Write the review pack for the current branch (what changed, why, who, checks, open items) and a visual review page, so you can push with confidence. Usage: /change-report [base branch] [quick]"
argument-hint: "[base branch, default main] [quick = no new checks or review]"
---

Arguments: $ARGUMENTS

Write the **review pack** for the current branch: `reports/<branch>/review.md` (branch with `/`
→ `-`), plus `reports/<branch>/review.html`, so the human can see clearly what changed and
what the agents did before pushing. It works for any branch: one built by `/engineer`, one from
an older session, or a setup or chore branch with no specs. You do not change product code.

## Rules
- Environment: `.env.test` is the ONLY env file you may read. Never open, print or quote any
  env file's values; variables by NAME only. Never commit or push.
- Facts only. Use the fixed status words in `docs/REPORTS.md` of the agents repo: **Verified**
  only when a recorded check passed at a named commit; **Implemented · source inspected** for
  what you only read; **Unknown** where no record exists (say which record is missing). Never
  guess who did something: agent logs, Handoff blocks and commits are the only sources.
- Write for a person who was not in the session: plain words first, details after.
- No bare ids: every R-n, T-n, F-n, D-n or A-n you write has its plain title next to it. Every
  action a person must take is an A-n in `reports/ACTIONS.md` (see "Ids and your to-do list" in
  `docs/REPORTS.md`).

## Steps
1. **Scope.** Base = the first argument, else `origin/main`, `main`, `origin/master` or `master`.
   Record branch, `git merge-base <base> HEAD`, head commit, `git log --oneline <mb>..HEAD`,
   `git diff --stat <mb>` and `git status --porcelain` (uncommitted files are NOT in the push:
   say so). If an `.env*` file other than an example is tracked or not ignored, put it first in
   the checklist as a blocker.
2. **Read the whole diff, without env files.** List files first (`git diff --name-status -M <mb>`,
   `git ls-files --others --exclude-standard`). Never print the diff or contents of an env file
   (any basename starting with `.env`), on either side of a rename: a file renamed from or to an
   env file is treated as an env file too. Read the rest with
   `git diff --no-renames <mb> -- . ':(exclude,glob)**/.env*' ':(exclude)<each such renamed path>'`,
   and read untracked files one by one, skipping env files and symlinks (`test -L`; never follow
   a link). For each file: what changed,
   why (from specs, commit messages, the code itself), risk (high: auth, data, money,
   migrations, security config, permissions, dependencies, CI; medium: shared code, APIs,
   project settings; low: copy, styles, tests, docs).
3. **Find the records.** Specs touched on the branch (`specs/*/spec.md`, `tasks.md`) and their
   `execution.md`; `reports/<branch>/execution.md`; the manager's wrap-up if pasted. For a spec
   with no execution.md, write one from `.claude/templates/execution-report.md`, mapping files and
   tests to its R-n (tests are named `R-n: ...`); mark the Agent log **Unknown** where there is
   no record. Work with no spec gets plain purposes (setup, config, docs), not invented R-n ids.
4. **Checks at head** (skip with `quick`): run the `tester` agent (lint, typecheck, full suite,
   build, with only `.env.test` via `.claude/scripts/with-test-env.sh` when present). Record the
   commit and the results. If the project has no such commands, say so.
5. **Review** (skip with `quick`, or when a recorded review covers the head commit AND
   `git status --porcelain` is empty; any staged, unstaged or untracked change needs a new review): run
   `code-reviewer` on the diff, and `security-reviewer` when the diff touches auth, input
   handling, secrets, payments, uploads, database queries, external calls, dependencies,
   permissions or hooks. Record findings; do not fix them unless the human asks.
6. **Write `reports/<branch>/review.md`** from `.claude/templates/pr-review.md` (if missing, use
   its sections: Verdict, What this PR does, Start here: review checklist, Specs in this PR,
   Files changed, Commits, Checks at head, Open items and admin actions, Unknowns, Suggested PR
   description). Every file in the diff appears in Files changed. The verdict line is exactly
   `**Ready to push: YES | YES WITH OPEN ITEMS | NO** · <why>`: NO when a check fails, a
   blocking finding is open, or an env file would be committed.
7. **Update the to-do list** `reports/ACTIONS.md` (from `.claude/templates/actions.md`): every open
   item from step 6 that a person must act on (env variables by name, secrets, migrations,
   deploys, settings, manual checks, decisions on findings, outside sign-offs) is an A-n with
   why, blocks, steps and "Done when". Keep existing A-n numbers; new ones get the next free
   number. Where the records do not say how, write **Unknown** and ask, instead of guessing.
8. **Make the visual view**: `python3 .claude/scripts/change-report.py --base <base>`. If the
   script is missing, tell the human to run `./install.sh --project <path>` from the agents repo.
9. **Reply** with the "Where things stand" summary from `docs/REPORTS.md` (verdict; Done; Needs
   you with steps; Waiting on others; each item an id with its plain title), then the review
   checklist and the paths (`review.md`, `review.html`: open it in a browser, `reports/ACTIONS.md`).
   Do not commit or push.

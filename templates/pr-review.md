<!--
PR review pack: ONE per branch, saved as reports/<branch>/review.md (branch name with "/" → "-").
This is the page to read first before you push. It sums up every spec on the branch and
covers work that has no spec (setup, chores, retrospective changes).
Written by the engineering-manager at wrap-up, or by /change-report for any branch.
Then run:  python3 .claude/scripts/change-report.py   → reports/<branch>/review.html (visual view)
Rules: docs/REPORTS.md. Never write a secret or an env value here; env variables by NAME only.
No bare ids: every id (R-n, T-n, F-n, D-n, A-n) is written with its plain title. Actions for a
person are A-n entries in reports/ACTIONS.md; this file lists the ones for this branch.
Delete these comments and any example rows when you fill it in.
-->
# <branch> · Change review

## Verdict
**Ready to push: <YES | YES WITH OPEN ITEMS | NO>** · <one line why>

| | |
|---|---|
| Branch | `<branch>` → base `<main>` |
| Commits | <3> (`<base sha>`..`<head sha>`) <+ uncommitted: N files, NOT in the push> |
| Size | <12> files · +<340> / −<25> lines |
| Specs | <specs/003-demo-cta> · <none (chore)> |
| Evidence scope | <what was inspected and run, at which commit, e.g. "diff read in full; tester run @ a1b2c3d; no E2E"> |
| Report date | <YYYY-MM-DD HH:MM> |

## What this PR does, in plain words
<!-- 3 to 6 bullets. What a user, an admin or another developer will notice. -->
- <...>

## Start here: review checklist
<!-- Ordered by risk. Each item: what to look at, why, and where. Keep it short. -->
- [ ] <`.claude/settings.json`: the deny/ask rules agents work under (high: security config)>
- [ ] <`CLAUDE.md` commands: confirm `pnpm test` is the right command>
- [ ] <Admin: nothing to add | A1 · Add `X` to production (steps in [ACTIONS.md](../ACTIONS.md))>

## Specs in this PR
| Spec | Route | Requirements | Gates | Report |
|---|---|---|---|---|
| <003-demo-cta> | <feature> | <4 Verified · 1 Partial> | <tester PASS · review APPROVE · E2E PASS> | [execution.md](../../specs/003-demo-cta/execution.md) |

## Files changed
<!-- Every file in `git diff --stat <base>`. Group by area if many. Risk as in the execution
     report. "By": agent (and task) from the agent logs, a commit author, or Unknown. -->
| File | Change | Delivers | Why | Risk | By |
|---|---|---|---|---|---|
| <`CLAUDE.md`> | <added> | <setup> | <project commands and testing settings for the agents> | <medium> | <Unknown (no agent log)> |

## Commits
| Commit | Message | Author |
|---|---|---|
| <`1ef127c`> | <chore: add Claude agents setup> | <admin / agent session> |

## Checks at head
| Check | Command | Commit | Result |
|---|---|---|---|
| <Lint> | <`pnpm lint`> | <`1ef127c`> | <PASS / FAIL (n new) / not run: why> |

## Open items and admin actions
<!-- Each item a person must act on is an A-n defined in reports/ACTIONS.md (why, steps,
     "Done when"). Group: Needs you, then Waiting on others, then Agents. -->
| Id | Item (plain words) | Type | Owner | Status | Blocks |
|---|---|---|---|---|---|
| [A1](../ACTIONS.md) | <...> | <admin env / manual check / decision / sign-off / deferred / risk> | <admin / counsel / agents> | <Needs you / Waiting on others / Agents> | <push / deploy / nothing> |

## Unknowns
<!-- What records were missing, so a reader knows what was NOT established. -->
- <Agent ownership of `x.ts`: no agent log or handoff; commit author only.>

## Suggested PR description
```
<title>

<what and why, linked specs, checks run, open items>
```

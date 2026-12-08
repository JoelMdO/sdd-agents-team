<!--
Execution report: ONE per spec, saved as specs/<NNN-name>/execution.md
(no spec folder, e.g. a trivial change or a bug: reports/<branch>/execution.md).
The engineering-manager creates it at kickoff and updates it after EVERY specialist hands off.
Write for a person who reviews the result later and was not in the session.
Rules: docs/REPORTS.md. Status words are fixed (see the legend at the bottom).
Never write a secret or an env value here; env variables by NAME only.
No bare ids: every R-n, T-n, F-n, D-n or A-n is written with its plain title (or sits in a row
that has it). Actions for a person are A-n entries in reports/ACTIONS.md; link them from here.
Delete these comments and any example rows when you fill it in.
-->
# <NNN-name> · Execution report

## Verdict
**Ready to push: <YES | YES WITH OPEN ITEMS | NO>** · <one line why>

| | |
|---|---|
| Spec | [spec.md](spec.md) · [plan.md](plan.md) · [tasks.md](tasks.md) |
| Route · TDD | <feature> · <strict> <(override from request) if so> |
| Branch | `<branch>` · base `<base>` @ `<sha>` → head `<sha>` <+ uncommitted changes, if any> |
| Requirements | <4> Verified · <1> Partial · <0> Missing · <0> Unknown (of <5> active) |
| Gates | tester <PASS> · code review <APPROVE> · security <no findings / not triggered: reason> · E2E <PASS / not applicable: reason> · live <PASS / open item> |
| Report updated | <YYYY-MM-DD HH:MM> by engineering-manager |

## What changed, in plain words
<!-- 3 to 6 bullets a non-engineer understands. What a user or admin will notice. -->
- <Visitors see a "Book a demo" button in the home page hero.>
- <Clicking it opens the booking page in a new tab and records a `demo_click` event.>

## Before you push: check these
<!-- The reviewer's 5-minute path, most important first. Only things a human should look at:
     high-risk files, deviations from the spec, checks agents could not run, admin actions. -->
- [ ] <Read `lib/auth/session.ts` (high risk: changes who can see the page). Agents: developer T-3, security-reviewer.>
- [ ] <A1 · Add `CALENDLY_URL` to production (already in `.env.test`): steps in [ACTIONS.md](../../reports/ACTIONS.md).>
- [ ] <Manual: real Safari was not available; open /, tap the button on an iPhone.>
- [ ] <Deviation: the button is in the hero, not the navbar (decision D-1).>

## Requirements and evidence
<!-- One row per ACTIVE R-n in spec.md, same id, short wording. Struck-through R-n: list them
     with status Removed. "Verified" ONLY with a named passing test or check at a named commit. -->
| R | Requirement (short) | Status | Implemented in | Proved by | Evidence |
|---|---|---|---|---|---|
| R-1 | <When a visitor opens /, the hero shall show a "Book a demo" button> | <Verified> | <`app/page.tsx` `Hero`> | <`R-1: shows the demo button` (unit), E2E `home.spec.ts`> | <tester run @ `a1b2c3d`: 42/42 pass; E2E PASS 3 browsers> |
| R-2 | <...> | <Partial> | <...> | <...> | <live round not run: Live tests not ready> |

## Files changed
<!-- Every file in `git diff --stat <base>` must appear here (reconcile at wrap-up).
     Change: added | modified | deleted | renamed. Risk: high (auth, data, money, migrations,
     config, security, deps) | medium (shared code, APIs) | low (copy, styles, tests, docs). -->
| File | Change | Delivers | Why | Risk | By | Reviewed |
|---|---|---|---|---|---|---|
| `app/page.tsx` | modified | R-1 | <adds the button to the hero> | low | developer (T-1) | code-reviewer |
| `tests/home.test.ts` | added | R-1, R-2 | <red tests for the button> | low | test-writer (T-1) | code-reviewer |

## How it works
<!-- One flow per user-visible behaviour: from the REAL trigger (click, request, job) to the
     visible result or saved state. Exact function names. Mark each step new / changed / reused
     only when the diff shows it. Add a small Mermaid diagram only when branches or order matter. -->
### Flow: <book a demo> (R-1, R-2)
Trigger: <click on "Book a demo"> → Outcome: <booking page opens in a new tab; event stored>

| Step | Function or handler | What it does | Source | New? |
|---|---|---|---|---|
| 1 | <`DemoButton.onClick`> | <sends the event, then opens the URL> | <`components/DemoButton.tsx:12`> | new |
| 2 | <`track()`> | <POST /api/events> | <`lib/analytics.ts:30`> | reused |

## Agent log
<!-- One row per specialist call, in order, copied from the agent's Handoff block, plus one
     row per human gate. Checks: the exact command and its result. Never invent a result:
     write "not run". -->
| # | Step | Agent | R / T | What it did | Files | Checks → result | Decisions / deviations |
|---|---|---|---|---|---|---|---|
| 1 | Specify | planner | R-1..R-5 | <wrote spec.md> | none (read-only) | none | <assumed mobile-first> |
| 2 | Gate 1 | human (admin) | | <approved spec> | | | <changed R-3 wording> |
| 3 | T-1 red | test-writer | T-1 · R-1 | <2 failing tests> | `tests/home.test.ts` (A) | `pnpm test home` → FAIL 2 (expected: missing button) | none |

## Decisions and deviations
<!-- Anything that differs from spec.md / plan.md, or a choice a reviewer might question. -->
| Id | Decision | Why | Decided by | Impact on spec / plan |
|---|---|---|---|---|
| D-1 | <button in hero, not navbar> | <navbar is shared layout, higher risk> | <architect, approved at gate 2> | <plan.md updated> |

## Verification
### Test gate (tester) at `<sha>`
| Check | Command | Result |
|---|---|---|
| Lint | `<pnpm lint>` | <PASS> |
| Typecheck | `<pnpm typecheck>` | <PASS> |
| Tests (mocked) | `<pnpm test>` | <PASS 42/42> |
| Build | `<pnpm build>` | <PASS> |

### Live round
<PASS: run id `<id>`, `<pnpm test:live>` 6/6 against test DB branch, emails confirmed by the admin | Not run: <why>>

### E2E
| Journey / R | chromium | chrome | webkit | safari (real) |
|---|---|---|---|---|
| <book a demo (R-1, R-2)> | <PASS> | <PASS> | <PASS> | <not set up> |

### Review findings
<!-- One row per finding from code-reviewer, security-reviewer or e2e-supervisor. F-n numbers
     continue across review loops in this report and are never reused. "Title" is plain words a
     non-engineer understands. A finding that needs the human's decision gets an A-n in
     reports/ACTIONS.md; put that id in Resolution. -->
| F | Title (plain words) | Where | Severity | By | Resolution | Evidence |
|---|---|---|---|---|---|---|
| F1 | <Link to the booking page can let that page control ours> | <`app/page.tsx:40` missing `rel="noopener"`> | <should fix> | <code-reviewer> | <fixed by developer, loop 1> | <re-review APPROVE> |
| F2 | <...> | <...> | <...> | <security-reviewer> | <waiting on A8 · Decide 2 review findings> | <> |

## Open items and admin actions
<!-- Anything a person must do is an A-n, defined (why, steps, "Done when") in
     reports/ACTIONS.md. This table only lists them for this spec, with their plain titles. -->
| Id | Item (plain words) | Type | Owner | Status | Blocks |
|---|---|---|---|---|---|
| [A1](../../reports/ACTIONS.md) | <Add `CALENDLY_URL` to production> | admin env | admin | <Needs you> | <deploy> |
| [A2](../../reports/ACTIONS.md) | <Set up Live tests so the live round can run> | deferred check | admin | <Needs you> | <nothing (accepted at gate 2)> |

## Suggested commit message
```
<feat(home): add Book a demo button to hero (R-1..R-3)>

<body: what and why, R-n list, Refs specs/NNN-name>
```

<!--
## Status legend (use these words exactly)
Verified                       a recorded check (named test, command, E2E run) passed at the cited commit
Implemented · source inspected the code is there, but no check proves it yet
Partial                        some of the requirement is done or proved; say what is missing
Failed                         a check ran and failed
Missing                        not implemented
Deferred                       left out on purpose, with the human's OK (say when)
Removed                        struck through in spec.md
Unknown                        no record either way (say what record is missing)
-->

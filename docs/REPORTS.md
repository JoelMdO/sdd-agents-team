# Change reports: see what the agents did before you push

Every piece of work leaves a short set of documents, so you can review it after the session
ends and push with confidence.

| Document | One per | Where | Answers |
|---|---|---|---|
| **Review pack** `review.md` | branch | `reports/<branch>/review.md` | Can I push this? What changed, where do I look first, what is still open? |
| **Execution report** `execution.md` | spec | `specs/<NNN-name>/execution.md` | For each requirement R-n: is it done, which code, which test proves it, who did what? |
| **Visual view** `review.html` | branch | `reports/<branch>/review.html` | The same, as a page: verdict, requirement status, agent timeline, files with their diffs |
| **Your to-do list** `ACTIONS.md` | project | `reports/ACTIONS.md` | What must I do, why, exactly how, and what am I waiting for? Defines every A-n. |
| spec.md, plan.md, tasks.md | spec | `specs/<NNN-name>/` | What was asked and planned (unchanged) |

`<branch>` is the branch name with `/` replaced by `-` (e.g. `chore-claude-agents-setup`).
Work without a spec folder (a trivial change, a bug) keeps its execution report in
`reports/<branch>/execution.md`.

## How you use them

1. For "what do I have to do?", run `/status` (or open `reports/ACTIONS.md`). For one item,
   `/status A7` explains it in full.
2. When the manager says it is done (or you run `/change-report` on any branch), open
   `reports/<branch>/review.html` in your browser. Or read `review.md` in VS Code (Markdown preview).
3. Read the **Verdict** and work through **Start here: review checklist**.
4. Click a file to see its diff, with the requirement it delivers and the agent that wrote it.
5. Copy **Suggested PR description** into the pull request, and push.

Commit `review.md` and the `execution.md` files with the code if you want the record in the
repository; `review.html` is generated and is gitignored (re-create it any time).

## Who writes them, and when

- **engineering-manager** (or `/engineer`) creates `execution.md` from
  `.claude/templates/execution-report.md` right after it announces the step list, then:
  - after **every** specialist call, adds one row to the **Agent log** from that agent's
    `Handoff` block, and updates the **Requirements and evidence** and **Files changed** tables;
  - after every human gate, adds a row (who approved, what changed);
  - at wrap-up, **reconciles** the report (below), writes `reports/<branch>/review.md` from
    `.claude/templates/pr-review.md`, and runs `python3 .claude/scripts/change-report.py`.
- **engineering-manager** also keeps `reports/ACTIONS.md` (your to-do list): it adds an A-n the
  moment an agent reports something a person must do, and moves it to Done when you confirm.
- **Every specialist** ends its reply with a `Handoff` block (agent, step, R/T ids, what it did,
  files changed, checks run with results, decisions, open items). It is the raw material for the log.
- **`/change-report`** writes the review pack for work that is already done: a branch with no
  reports, a branch from an older session, or a setup/chore branch. It works from git, the code
  and any specs and reports it finds, and labels what it cannot establish.

## Ids and your to-do list

Agents talk in short ids. Every id has exactly one home where it is defined, and **an id is
never shown to you alone**.

| Id | Means | Defined in | Numbered |
|---|---|---|---|
| `R-n` | Requirement (one EARS sentence) | `specs/<NNN>/spec.md` | per spec |
| `Q-n` / `AS-n` | Open question / assumption the planner made | `specs/<NNN>/spec.md` | per spec |
| `T-n` | Task for the agents | `specs/<NNN>/tasks.md` | per spec |
| `D-n` | Decision or deviation from spec/plan | `execution.md` → Decisions and deviations | per spec |
| `F-n` | Review finding (code-reviewer, security-reviewer, e2e-supervisor) | `execution.md` → Review findings | per spec |
| `A-n` | Action a person must take (you, or someone outside: counsel, a client, a provider) | `reports/ACTIONS.md` | per project, never reused |

Rules for every agent, command and report:
1. **No bare ids.** Write the id with its plain title every time, in chat and in documents:
   `A1 · Add the RESEND_API_KEY secret in Vercel (production)`, never `A1` alone. A range is
   allowed only next to a list that names each item (`F1 to F11, listed in A8`).
2. **Anything a person must do is an A-n** in `reports/ACTIONS.md`, with: status, why, what it
   blocks (push / deploy / nothing), who raised it and when, where it is tracked, numbered
   steps exact enough to follow without asking (where to click, which command, which name), and
   "Done when". This includes env variables to add, secrets, migrations, deploys, enabling a hook
   or setting, manual checks, and sign-offs from people outside the team (counsel, clients).
3. **A finding or question that needs your decision becomes an A-n** that lists each one in
   plain words, what changed, and the agents' recommendation, so you can answer in one reply.
4. **Undefined ids are a bug.** If a report or summary uses an id that is not defined in its
   home file, the agent that sees it adds the definition (from the records it has, marking the
   rest **Unknown**) before it reports.
5. When you reply "A1 done", the manager moves A1 to **Done** with the date and "confirmed by
   the admin", and checks it where it can (for example that a variable NAME is in `.env.test`; never
   its value).

Template: `.claude/templates/actions.md` (installed by `./install.sh --project`).

### Where things stand (the summary you get)

Every time the team stops for you (a gate, a blocker, wrap-up) and every `/status`, the summary
has this shape. Each line is one item with its id **and** plain title; groups with nothing in
them say "none".

```
Where things stand · <spec or branch> · <YYYY-MM-DD HH:MM>
Ready to push: <YES | YES WITH OPEN ITEMS | NO> · <one line why>

Done since last time
- T-30 · Consent checkbox on the sign-in form · Verified (test "R-2: shows the consent sentence", tester @ a1b2c3d)

Needs you (in this order)
1. A1 · Add the RESEND_API_KEY secret in Vercel (production) · blocks deploy
   Why: sign-in emails fail in production without it.
   Do: Vercel → <your-project> → Settings → Environment Variables → add RESEND_API_KEY for Production.
   Then reply "A1 done".

Waiting on others
- A7 · Counsel's written OK for the new sign-in sentence · counsel, asked 2026-12-02 · blocks deploy
   When it arrives: reply "A7 done: <date>".

Agents still working / next
- T-33 · Full test gate and E2E · starts after A8

Full list: reports/ACTIONS.md
```

## Status words (fixed)

| Status | Use it when |
|---|---|
| **Verified** | A recorded check passed at the cited commit: a named test, a command and its result, an E2E run. The row must name the check and the commit. |
| **Implemented · source inspected** | The code is there and was read, but no check proves the behaviour. |
| **Partial** | Part of it is done or proved. Say which part is missing. |
| **Failed** | A check ran and failed. |
| **Missing** | Not implemented. |
| **Deferred** | Left out on purpose with the human's OK (say when and where). |
| **Removed** | The requirement is struck through in spec.md. |
| **Unknown** | No record either way. Say which record is missing (agent log, test run, commit). |

Never upgrade a status without evidence. "The developer said it works" is not evidence; the
command it ran and its output is.

## New work vs. work already done

**New work (during `/engineer`)**
1. Kickoff: record the spec revision, route, TDD level, branch, base commit. Copy each active
   R-n from spec.md into the requirements table with status **Missing**.
2. Each handoff: log the agent, step, R/T ids, change, files, checks and results, decisions and
   deviations. Move a requirement to **Verified** only when its test passes in a recorded run.
3. Trace each user-visible behaviour from its real trigger to its visible result or saved state,
   with exact function names, and mark steps new / changed / reused where the diff shows it.
4. Wrap-up: reconcile, then write the review pack and the visual view.

**Work already done (`/change-report`)**
1. Name the base, the head commit and whether there are uncommitted changes. State the evidence
   scope: what was read, what was run, at which commit.
2. Read the full diff. Map each file to a spec R-n where a spec exists; otherwise to a plain
   purpose (setup, config, docs). Requirement ids that you assign yourself are marked
   *retrospective*.
3. Agent ownership comes from agent logs, handoffs or commits. Where none exist, write **Unknown**.
4. Run the checks (tester) at head, unless asked not to, and record the commit and results.
   Findings from reading code only are **Implemented · source inspected**.

## Reconcile before you call it done

- Every file in `git diff --stat <base>` (plus uncommitted files) is in **Files changed**.
- Every active R-n has a status; every **Verified** row names its check and commit.
- Every agent call and gate is in the **Agent log**, in order.
- Every review finding has an F-n id, a plain title and a resolution, or is an open item.
- Every open item a person must act on is an A-n in `reports/ACTIONS.md` with steps and
  "Done when"; finished ones are in Done. Every id in the reports is defined in its home file.
- Uncommitted changes are called out (they are not in the push).
- No env values, tokens or secrets anywhere; env variables by name only.

## The visual view

```bash
python3 .claude/scripts/change-report.py              # base: origin/main or main, auto-detected
python3 .claude/scripts/change-report.py --base develop
python3 .claude/scripts/change-report.py --open       # also open it in your browser
```

It needs only Python 3 and git, and makes one self-contained HTML file with:
- the verdict, size and requirement counts at the top;
- tabs for **Overview** (review.md), **Requirements** (all specs, filter by status),
  **Agent timeline**, **Files** (click a file to open its diff, tagged with requirement, risk
  and agent), **Reports** (each execution.md) and **Commits**;
- a warning when there are uncommitted changes;
- diffs of `.env*` files are never shown.

It works without any reports too: you then get the files, diffs and commits, with a note that no
review pack was found.

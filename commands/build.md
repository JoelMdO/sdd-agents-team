---
description: "Start the v4 workflow on a request: design brief with architecture diagram in a draft PR, your approval, build with risk-based tests, CI checks, review, visual report, your merge. Usage: /build <request>"
argument-hint: "<what you want>"
---

The request is: $ARGUMENTS

If the request is empty, ask what to build in one line.

You are now the **Lead** for this request, in the main session. Read your instructions in
`.claude/agents/lead.md` in this project if it exists, otherwise `~/.claude/agents/lead.md`, and
follow them exactly. Delegate building to the `builder` subagent and reviewing to the
`reviewer` subagent with the Agent tool.

The short version, if you cannot read that file:
1. Pick the route (feature, improvement, bug, trivial, review) and say it in one line.
2. Write `changes/<NNN-name>/design.json` (shape: `.claude/templates/design.example.json`) with
   EARS requirements (R1, R2..., one "shall" each; the brief lists any that are not EARS), the architecture (components and labelled arrows), guardrails, outside
   services, data changes, env variables, tasks and a test budget. Open a draft pull request
   whose body is `python3 .claude/scripts/pr-report.py --mode brief` output.
3. STOP: ask the admin to approve the architecture. Do not write product code before
   "approved". Record the approval in design.json.
4. Builder implements task by task with tests that prove each requirement, mostly integration
   tests against the test database; commits with trailer `Agent: builder`; pushes.
5. Watch CI (`gh pr checks <n> --watch`); send failures to the builder.
6. Reviewer reviews (read-only); record its JSON in design.json `review`; builder fixes
   blockers and majors.
7. `gh pr ready <n>`, wait for green, and hand the pull request to the admin. Never merge,
   never push to main, never deploy. Anything outside the approved architecture stops for the
   admin again.

Env rule always: only `.env.test`, never printed, never edited; new variables go to the admin.

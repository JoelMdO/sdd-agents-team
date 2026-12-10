# Software engineering agent team for Claude Code

Two workflows live here. **v4 (`/build`) is the new default**: a small team, one draft pull
request per change, CI on every push, a visual report on the pull request, and two stops for
you (architecture approval and merge). The v3 team (`/engineer`, 10 agents, strict TDD, change
reports) is still installed and documented further down until v4 has proven itself.

## v4 · `/build`

```
request → design brief + diagram in a draft PR → YOU APPROVE THE ARCHITECTURE
        → builder: code + tests → CI on every push → reviewer → visual report → YOU MERGE
```

| Agent | Job | Edits files? |
|-------|-----|--------------|
| `lead` | Talks to you, writes the design brief (`changes/<NNN-name>/design.json`) and opens the draft PR, runs builder and reviewer, hands you the PR | design.json only |
| `builder` | Code and its tests together, debugging, fixes; commits per task (`Agent: builder` trailer) and pushes the feature branch | yes |
| `reviewer` | Correctness, security, plan vs build, test quality; returns findings as JSON for the report | no |
| CI (`agent-pr.yml`) | Lint, typecheck, tests on a throwaway Neon branch, build, browser tests on the Vercel preview, architecture-approved check, visual report comment | n/a |

**Your two stops.** (1) Architecture: the Lead posts the PR link and a plain summary; reply
`approved` or say what to change (a missing piece, a guardrail, an API to remove). If the build
later needs anything outside what you approved (new route, service, table, dependency, env
variable, weaker guardrail), it stops and asks again. (2) Merge: only you merge, on GitHub.
Everything else that needs you (env variables, a production migration) appears in the report's
"Your to-do" section and does not hold up the work.

**What you review.** One comment on the pull request, updated on every push, rendered by GitHub
on the web and the mobile app: verdict, 1 Architecture (diagram; red new, blue changed, grey
existing; plan-vs-build differences), 2 Where it changed (files by layer, what each does, links to
diffs), 3 Tests (counts per level, every requirement and the tests that prove it), 4 Security and
review, 5 Agent timeline, 6 Your to-do. The same page as HTML is the `visual-report` artifact
of the run, or locally: `python3 .claude/scripts/pr-report.py --html reports/report.html`.

**Specs.** Every requirement is one EARS sentence with one "shall" ("When <trigger>, the
system shall ...", "If <condition>, then the system shall ...", and so on). Ids are written
without a hyphen in v4: R1, T1, F1, A1 (v3 below keeps R-1). The design brief and the report
list any requirement that is not EARS, the verdict stays "Not ready" until it is fixed, and
the reviewer raises it as a finding.

**Tests.** Risk-based: every requirement proven by a test named after it (`R3: ...`), mostly
integration tests against the real test database, unit tests only for branching logic, two or
three browser journeys, a budget of about 10 to 25 per feature. Test-first only for bugs.

**Guardrails kept.** `.env.test` only, never printed or edited; new variables go to you; tests
never touch production; live emails only to `LIVE_TEST_EMAIL_RECIPIENTS`. New: agents may push
feature branches (so CI runs), but `guard.py` denies any push to main/master/production, force
pushes ask you, and `gh pr merge` is denied.

### Use it
```
/build Admins can invite a teammate by email; the link expires after 7 days
```
or start the session as the Lead: `claude --agent lead`.

### Set up a project for v4 (once per project)
1. `./install.sh` (agents and commands) and `./install.sh --project <path>` (guardrails,
   `pr-report.py`, `design.example.json`, `.github/workflows/agent-pr.yml`).
2. Open `.github/workflows/agent-pr.yml` and check the commands in its `env:` block match the
   project's CLAUDE.md (install, lint, typecheck, test with JUnit output to `reports/junit/`,
   migrate, build, Playwright). `package.json` needs a `packageManager` field for pnpm.
3. Playwright: read the preview URL and the Vercel bypass header from env in `playwright.config.ts`:
   ```ts
   use: {
     baseURL: process.env.BASE_URL ?? "http://localhost:3000",
     extraHTTPHeaders: process.env.VERCEL_AUTOMATION_BYPASS_SECRET
       ? { "x-vercel-protection-bypass": process.env.VERCEL_AUTOMATION_BYPASS_SECRET,
           "x-vercel-set-bypass-cookie": "true" }
       : {},
   },
   ```
   and keep a project named `chromium` (drafts run only that one).
4. **You add in GitHub only what the project uses** (repository → Settings → Secrets and
   variables → Actions). Nothing here is mandatory: CI checks what is set, adapts, and says in
   the run what is missing and why.

   | Setting | Add it when | Where to get it |
   |---------|-------------|-----------------|
   | Secret `ENV_TEST_FILE` | Tests use services (database, email, APIs). Required if the repo commits `.env.test.example` | Paste the whole content of your `.env.test` |
   | Variable `NEON_PROJECT_ID` + secret `NEON_API_KEY` | The database is Neon and you want a throwaway branch per PR (add both) | Neon console → project → Settings → Project ID; Account settings → API keys → Create |
   | Secret `VERCEL_AUTOMATION_BYPASS_SECRET` | Vercel Deployment Protection is on for previews. CI fails with a clear message if it is needed and missing | Vercel → project → Settings → Deployment Protection → Protection Bypass for Automation |
   | Variable `E2E_MODE=off` | No Vercel previews (skips browser tests). A repo that has never had a deployment is skipped automatically after 5 minutes | – |

   - **`.env.test.example`** (optional): commit it with the variable NAMES your tests need and
     no values. CI then requires `ENV_TEST_FILE` and warns which names are missing from it (names
     only, never values). Without it and without the secret, tests run with an empty `.env.test`.
   - **Neon**: each PR gets its own Neon branch `ci/pr-<number>` from your default branch, deleted
     when the PR closes. Without Neon, tests use `DATABASE_URL` from `ENV_TEST_FILE`.
   - Make sure Vercel **preview** deployments use a test or Neon preview database, never
     production (Neon's Vercel integration does this per preview).
5. **Branch protection** (Settings → Branches → add rule for `main`): require a pull request
   before merging, require status checks `checks`, `architecture` and `e2e` to pass. Do not
   require approvals: you open the PRs from your own account and GitHub does not let an author
   approve their own PR, so your merge is the approval.

---

## v3 · `/engineer` (previous workflow)

Spec-driven development (SDD) with test-driven development (TDD) and a live-services test round.
Agents are split by job, not by language. Language and framework details come from each
project's `CLAUDE.md`.

## What's in this folder

| Path | What it is | Where it goes |
|------|------------|---------------|
| `agents/lead.md`, `builder.md`, `reviewer.md` | v4 team | `~/.claude/agents/` (once) |
| `commands/build.md` | v4: `/build <request>` | `~/.claude/commands/` (once) |
| `templates/design.example.json` | v4: shape of a change's design brief | `<project>/.claude/templates/` via `--project` |
| `project-template/.github/workflows/agent-pr.yml` | v4: CI checks, Neon branch, browser tests on the preview, visual report comment | `<project>/.github/workflows/` via `--project` |
| `project-template/.claude/scripts/pr-report.py` | v4: builds the design brief and the visual report (Markdown + Mermaid, and HTML) | `<project>/.claude/scripts/` via `--project` |
| `agents/*.md` (the other 10) | The v3 agents | `~/.claude/agents/` (once, all projects) |
| `commands/engineer.md` | The `/engineer` command that starts the team | `~/.claude/commands/` (once) |
| `commands/change-report.md` | `/change-report`: writes the review pack for any branch before you push | `~/.claude/commands/` (once) |
| `commands/status.md` | `/status`: what is done, what you must do (with steps), what is waiting; `/status A7` explains any id | `~/.claude/commands/` (once) |
| `templates/execution-report.md` | Per-spec report: requirement status, agent log, files, checks | `<project>/.claude/templates/` via `--project` |
| `templates/pr-review.md` | Per-branch review pack: verdict, review checklist, files, checks | `<project>/.claude/templates/` via `--project` |
| `templates/actions.md` | Per-project to-do list `reports/ACTIONS.md`: every action you must take (A-n), with why, steps and "Done when" | `<project>/.claude/templates/` via `--project` |
| `templates/CLAUDE.nextjs.md` | Project settings for JS / React / Next.js | `<project>/CLAUDE.md` |
| `templates/CLAUDE.python.md` | Project settings for Python | `<project>/CLAUDE.md` |
| `templates/request-form.md` | The form you fill in for a feature, improvement or bug | `<project>/specs/requests/_template.md` |
| `templates/env.test.example` | Settings for live tests (test DB, real email recipients, sandbox keys) | `<project>/.env.test` |
| `project-template/.claude/` | Guardrails (permission rules, hooks, test-env runner) and `scripts/change-report.py` (the visual review page) | `<project>/.claude/` via `./install.sh --project <path>` |
| `docs/HOOKS.md` | How the guardrails work and how to create or edit hooks | read it here |
| `docs/REPORTS.md` | The change reports: what each one is for, who writes it, status words | read it here |

## The team

| Agent | Job | Can edit files? | Model |
|-------|-----|-----------------|-------|
| engineering-manager | Triage, route work, save spec docs and change reports, stop at gates | Spec docs and reports only | inherit |
| planner | Spec: what and why. New feature, or improvement (studies the code first) | No | opus |
| architect | Plan: how. plan.md + tasks.md | No | opus |
| test-writer | QA: failing tests first (mocked), then live tests | Test files only | sonnet |
| developer | Make the tests pass, then refactor. Never edits tests | Yes | sonnet |
| code-reviewer | Review the diff | No | opus |
| security-reviewer | QA: OWASP + dependency audit | No | opus |
| debugger | Failing test that reproduces the bug, then the fix | Yes | opus |
| tester | Gate: lint, typecheck, full test suite, production build (only `.env.test`) | No | sonnet |
| e2e-supervisor | Gate: E2E on the production build in Chromium, real Chrome, WebKit (+ real Safari), plus an exploratory pass in the real browser | E2E tests only | sonnet |

---

## Step 1. Install (once per computer)

macOS / Linux, from this folder (re-run after any change or `git pull`):
```bash
./install.sh
```
Windows (PowerShell):
```powershell
New-Item -ItemType Directory -Force "$HOME\.claude\agents", "$HOME\.claude\commands"
Copy-Item agents\*.md "$HOME\.claude\agents\"
Copy-Item commands\*.md "$HOME\.claude\commands\"
```
Check: open Claude Code in VS Code, type `/agents` (you should see the 10 agents) and type
`/` (you should see `/engineer`, `/change-report` and `/status`).

## Step 2. Set up each project (once per project)

1. **CLAUDE.md**: copy `templates/CLAUDE.nextjs.md` or `templates/CLAUDE.python.md` to the
   project root as `CLAUDE.md`. Fill in the `<...>` parts. The important bits:
   - **Commands**: how to install, lint, typecheck, test. The agents run these.
   - **Testing**: `TDD: strict | light | off`, and whether live tests are `ready`.
   - **Do not**: files the agents must never touch.
   Tip: in a new project you can run `/init` first, then merge in the template.
2. **Request form**: create `specs/requests/` and copy `templates/request-form.md` into it as
   `_template.md`.
3. **Live tests** (can wait until the app has a DB / email / APIs):
   - Copy `templates/env.test.example` to `.env.test` and add `.env.test` to `.gitignore`.
   - Fill in the test database URL, the email provider key, and
     **`LIVE_TEST_EMAIL_RECIPIENTS` with the real addresses you choose**. Live tests send real
     emails to those addresses only, and nowhere else.
   - Optional: `LIVE_TEST_IMAP_*` (an app password for one of those inboxes) lets the agent
     check the email arrived by itself. Without it, it checks the provider's delivery status
     or asks you to confirm.
   - Set `Live tests: ready` in CLAUDE.md.

4. **Guardrails** (recommended for every project), from this repo:
   ```bash
   ./install.sh --project ~/path/to/project
   ```
   Adds `.claude/settings.json` (permission rules + hooks, merged with what's there),
   `.claude/hooks/guard.py`, `.claude/hooks/stop-checks.sh` and `.claude/scripts/with-test-env.sh`,
   and makes sure `.env.test` is in `.gitignore`. Commit the `.claude/` files with the project.
   What they do and how to change them: [docs/HOOKS.md](docs/HOOKS.md).

## Step 3. Ask for work

There are three ways. Pick by how much detail you have.

### A. Quick: one line
```
/engineer Add a "Book a demo" button to the home page hero that opens our Calendly page
/engineer Improve the SEO of the home page
/engineer The /api/orders endpoint returns 500 when the cart is empty
```

### B. Detailed: fill in the request form (best for new features)
1. Copy `specs/requests/_template.md` to `specs/requests/demo-cta.md`.
2. Fill in what you know. Only **What** is required; blanks become questions from the planner.
   The most useful parts are **Done when** (each line becomes an EARS requirement R-n and its
   tests) and **External services involved** (each one gets a live test).
   To skip the manager's guess, fill the **Route** lines: `route: improvement` and `TDD: light`.
3. Run:
   ```
   /engineer specs/requests/demo-cta.md
   ```

### C. Call one agent directly (no full process)
```
Use the planner to study the checkout page and suggest improvements
Use the code-reviewer to review my uncommitted changes
Use the security-reviewer on the auth folder
Use the debugger: npm test fails in cart.test.ts
```

## Step 4. What happens next, and what you do

| Stage | What the team does | What you do |
|-------|--------------------|-------------|
| Route | Manager uses your `route:` / `TDD:` lines if given, else picks by its rules, then posts the route, TDD level and the numbered step list before starting | Nothing, or reply `route: improvement` / `TDD: light` to change it |
| Spec | Planner writes `specs/NNN-name/spec.md`: a plain summary, then requirements R-1, R-2... as EARS sentences. For improvements it reads the current code first | **Gate 1**: read the summary, check the R lines, answer the open questions, reply "approved" or edit `spec.md` |
| Plan | Architect writes `plan.md` + `tasks.md`, lists external services | **Gate 2**: check the approach and task list, reply "approved" |
| Build | Per task: test-writer writes failing tests → developer makes them pass → refactor | Nothing. Watch the to-do list. Tasks get ticked in `tasks.md` |
| Live round | Test-writer runs live tests: real test DB, real emails to your addresses, sandbox APIs | First time only: confirm the targets. Confirm the test emails arrived if asked |
| Checks | tester (lint, typecheck, suite, build) → code reviewer (+ security reviewer) → fix loop (tester re-run after each fix) | Nothing, unless they disagree with the developer after 3 rounds |
| E2E | e2e-supervisor runs once, after review and fixes, in all browsers (features and UI changes) | Nothing |
| Wrap up | Reconciles the execution report, writes the review pack `reports/<branch>/review.md` and the visual page `review.html`, posts the verdict and suggested commit message | Step 5 below, then commit and push yourself (agents never commit) |

You can stop or redirect at any time by just typing, e.g. "skip the live round for now" or
"change R-3 to ..." or "route: improvement".

## Step 5. Review before you push

Every run leaves documents that show what the agents changed and did (details:
[docs/REPORTS.md](docs/REPORTS.md)):

| Document | What you get |
|---|---|
| `reports/<branch>/review.html` | **Open this in your browser.** Verdict (*Ready to push: YES / YES WITH OPEN ITEMS / NO*), size, requirement status bar, and tabs: Overview, Requirements (filter by status), Agent timeline, Files (click to see the diff, tagged with requirement, risk and agent), Reports, Commits. Warns about uncommitted files and env files |
| `reports/<branch>/review.md` | The same review pack as text: what the PR does in plain words, a **Start here** checklist ordered by risk, files, checks at head, open items, unknowns, a suggested PR description |
| `specs/<NNN-name>/execution.md` | Per spec: each requirement R-n with its status, code and proving test; how each flow works; the agent log (every handoff, with files and checks); decisions; verification; open items |
| `reports/ACTIONS.md` | **Your to-do list**, one per project: every action you must take (A-n), with why, what it blocks, exact steps and "Done when", plus what is waiting on others (e.g. counsel) and what is done |

Status words are fixed and honest: **Verified** only with a named check at a named commit;
**Implemented · source inspected** when the code is there but nothing proves it; **Unknown**
when there is no record.

For a branch built earlier, without reports (for example a setup or chore branch), run:
```
/change-report            # base main; runs tester + reviewers for fresh evidence
/change-report main quick # only read git and the code, no new checks
```
Re-make the page any time: `python3 .claude/scripts/change-report.py --open`.

### What do I have to do? `/status`

Agents never show you an id alone: `A1` is always written as `A1 · Add the RESEND_API_KEY
secret in Vercel (production)`, and every time they stop for you, you get a **Where things
stand** summary: Done / Needs you (in order, with steps) / Waiting on others / Agents still
working. At any time:
```
/status               # the summary, from reports/ACTIONS.md and the reports
/status A7 F1-F11     # explain these ids in full: what, why, status, steps, where defined
/status fix           # add missing definitions to reports/ACTIONS.md (for older projects)
```
When you finish an action, tell the agents "A1 done"; it moves to Done with the date.

## Optional: the manager as the default for a project

Instead of typing `/engineer` each time, put this in `<project>/.claude/settings.json`:
```json
{ "agent": "engineering-manager" }
```
Every new session in that project then starts as the manager. (From a terminal:
`claude --agent engineering-manager`.) Note: the manager only works as the main session or via
`/engineer`; a subagent cannot start other subagents.

---

## Reference

### The flow
```
request → route: from your `route:` line, else triage rules → manager posts route + step list
  ├─ feature:      planner (spec.md) → GATE → architect (plan.md, tasks.md) → GATE
  │                → per task: test-writer RED (failing mocked tests for its R-n)
  │                            → developer GREEN (make them pass, never edits tests) → REFACTOR
  │                → LIVE ROUND: real test DB / real emails to admin's addresses / sandbox APIs
  │                → tester (build, lint, typecheck, full suite)
  │                → code-reviewer + security-reviewer → fix loop (developer / debugger, tester re-run)
  │                → e2e-supervisor ONCE (browsers) → reports (execution.md, review.md/.html) → summary
  ├─ improvement:  planner Mode B (reads current code) → architect (light) → ONE GATE → same, TDD light
  │                (live round only if it touches an external service; E2E only if UI-visible)
  ├─ bug:          debugger (failing test that reproduces it → fix) → tester → review → E2E if UI
  ├─ trivial:      developer → tester → code-reviewer
  └─ review:       code-reviewer and/or security-reviewer

Ids: spec.md R-1, R-2… (one EARS sentence each = requirement + acceptance test)
     → tasks.md T-n "delivers: R-1, R-2" → tests named "R-1: …".
```

### Two test tiers
- **Tier 1, mocked**: fast, runs on every change, used for red/green.
- **Tier 2, live**: real database (test instance), real emails sent through your email provider
  to `LIVE_TEST_EMAIL_RECIPIENTS` only, real third-party sandbox APIs. Opt-in
  (`pnpm test:live`, `pytest -m live`), reads only `.env.test`, cleans up its data, and stops if
  a target looks like production. Runs once all tasks are green and CLAUDE.md says
  `Live tests: ready`. If not ready, the manager tells you what to set up and keeps it open.
  A feature that uses a real service is not done until its live tests pass.

### Files the team creates in your project
```
specs/
  requests/demo-cta.md        ← your form (optional)
  003-demo-cta/
    spec.md                   ← summary + EARS requirements R-1, R-2…
    plan.md                   ← how, files, external services, risks
    tasks.md                  ← ordered tasks, ticked as they finish
    execution.md              ← what was done: R-n status + evidence, agent log, files, checks
reports/
  feat-demo-cta/              ← one folder per branch
    review.md                 ← review pack: verdict, checklist, files, checks, PR description
    review.html               ← visual view (generated, gitignored)
```

### Environment variables: `.env.test` only
- `.env.test` is the only env file any agent may read or use. Agents never open `.env`,
  `.env.local` or `.env.production`, and won't run a command that loads them.
- `.env.test` is never committed and its values are never printed; agents refer to variables by
  name only.
- Agents never edit env files. When work needs a new variable, the agent stops and tells you
  (the admin) the name, purpose, example format, and whether `.env.test`, production or both
  need it. You add it by hand. The manager's wrap-up lists all such variables.

### When is a task done?
The manager stops on its own only when all of these hold, and reports each one:
tasks ticked and every requirement R-n has a passing test → `tester` PASS (lint, typecheck,
full suite, build) → reviewers have no blocking findings → `e2e-supervisor` PASS in every browser
(features and UI changes) → live round passed or accepted → admin actions listed → nothing committed.
You're only needed at: spec gate, plan gate, first live run, approval prompts (push, rm -rf, new
dependency, migration), new env variables, and the final commit/push.

### Changing things later
- **A feature already built**: its documents stay in the project at `specs/NNN-name/`
  (commit them with the code). To change it: `/engineer change specs/003-demo-cta: <what>`.
  The team updates that spec (with a changelog entry) and adds new tasks, instead of starting over.
- **Project settings**: edit `<project>/CLAUDE.md` and `.env.test` directly.
- **The agents themselves**: the master copy is your clone of this repo.
  Edit here, commit, push, then run `./install.sh`. The installed copies in `~/.claude/agents/`
  and `~/.claude/commands/` get overwritten by install, so don't edit those directly.
  Changes apply to new sessions.

### Overriding per project
A file with the same name in `<project>/.claude/agents/` replaces the global agent for that
project, e.g. a stricter `security-reviewer.md` for a payments app.

## License and trademarks

MIT, see [LICENSE](LICENSE).

This is an independent community project. It is not made, endorsed or supported by Anthropic.
Claude and Claude Code are trademarks of Anthropic, PBC, used here only to say what the agents
work with. The visual reports load [Mermaid](https://github.com/mermaid-js/mermaid) (MIT) from
a CDN at view time; the CI workflow uses GitHub Actions from GitHub, pnpm and Neon under their
own licenses. Nothing from them is copied into this repo.

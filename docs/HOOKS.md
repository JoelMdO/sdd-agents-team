# Guardrails: permissions and hooks

Two layers protect every project. Both live in the project's `.claude/` folder, are installed
with `./install.sh --project <path>`, and apply to you, the main session and every agent.

| Layer | File | What it does |
|-------|------|--------------|
| Permission rules | `.claude/settings.json` → `permissions` | Simple allow / ask / deny by tool and pattern |
| Hooks | `.claude/settings.json` → `hooks`, scripts in `.claude/hooks/` | Your own script runs before/after Claude acts and can block, ask, or send feedback |
| Test-env runner | `.claude/scripts/with-test-env.sh` | Runs builds/tests in a mirror of the project where `.env.test` is the only env file |

Permission rules are quick but only match simple patterns (and a `deny` always beats an
`allow`, so "deny all `.env*` except `.env.test`" can't be written as rules alone). The hook
does the precise checks. Keep both: if one is misconfigured, the other still catches it.

## What is installed

**Deny** (blocked, no prompt)
- Reading, editing or writing any `.env*` file except reading `.env.test`
- Any command that names `.env.test` except an existence check (`test -f`, `[ -f … ]`, `ls`,
  `git check-ignore`). So printing, copying, moving, deleting or uploading it (`cat`, `cp`, `mv`,
  `rm`, `unlink`, `curl -F @…`, `scp`, `< .env.test`, `source` …) is blocked. Commands that need
  its values run through `.claude/scripts/with-test-env.sh`, which never names it to the agent.
- Any command naming another `.env*` file, `env`, `printenv`, and `git clean -x`/`-X` (it
  deletes ignored files, which include every `.env` file)
- Any `git add/commit` while `.env.test` is not in `.gitignore`, or that names `.env.test`
- Pushing to `main`, `master`, `production`, `prod` or `release` (also a bare `git push` while on
  one of them), and merging pull requests (`gh pr merge`): only the admin ships

**Ask** (you get an approval prompt every time)
- Force pushes and branch deletes (`git push --force`, `-f`, `--delete`, `:branch`).
  A normal push of a feature branch is allowed without a prompt (v4), so CI can check every push.
- `rm -rf` (any order of the flags)
- Uploading or pulling secrets: `gh secret set`, `gh variable set`, `vercel env add|rm|pull`, `gh gist create`
- Adding dependencies: `pnpm add`, `npm install <pkg>`, `yarn add`, `bun add`, `uv add`, `pip install`, `poetry add`
- DB migrations: `drizzle-kit migrate|push|drop`, `pnpm db:migrate|push|deploy|reset`, `prisma migrate deploy|reset`, `prisma db push`, `alembic upgrade|downgrade`, `manage.py migrate|flush`, destructive `neon` commands.
  A command can't tell prod from test reliably, so **every** migration asks; check the target before you approve.

**Stop hook** (when Claude finishes a turn that changed code)
- ESLint on the changed files, `tsc --noEmit`, and `ruff`/`mypy` on changed Python files.
- If something fails, Claude is told and keeps working to fix it (once per stop, so it can't loop).
- Tests and builds are NOT run here (slow, and they need `.env.test`); the `tester` agent does that.

## How hooks work (30-second version)

Claude Code runs your command at certain moments and sends it the tool call as JSON on stdin:

```json
{ "tool_name": "Bash", "tool_input": { "command": "git push origin main" }, "cwd": "...", "hook_event_name": "PreToolUse" }
```

The script answers by exit code and/or JSON on stdout:

| Result | Effect |
|--------|--------|
| exit 0, no output | carry on (normal permission rules apply) |
| JSON `permissionDecision: "deny"` | blocked; Claude sees your reason |
| JSON `permissionDecision: "ask"` | you get a prompt with your reason |
| exit 2 + message on stderr | blocked (PreToolUse) / "keep working" (Stop); Claude sees the message |

Events you'll use most: `PreToolUse` (before a tool runs: guardrails), `PostToolUse` (after:
formatters), `Stop` (when Claude finishes: checks), `UserPromptSubmit` (before your prompt is
processed), `SessionStart` (inject context).

## Common tasks

### See what's active
In Claude Code: `/hooks` (hooks) and `/permissions` (rules). Restart the session after editing
files by hand; Claude Code reads settings at start-up.

### Add a command that needs your OK
Edit `ASK_RULES` in `.claude/hooks/guard.py`: add a `(regex, reason)` line, e.g.
```python
(r"\bvercel\s+(deploy|--prod)\b", "Deploying needs your OK"),
```
Optionally also add `"Bash(vercel deploy:*)"` to `permissions.ask` in `settings.json`.

### Block something completely
Add to `permissions.deny` in `settings.json`, e.g. `"Bash(git reset --hard:*)"`, or in
`guard.py` call `decide("deny", "reason")` for that pattern.

### Allow another env file (not recommended)
Change `ALLOWED_ENV` in `guard.py` and remove the matching `deny` rules. The agents' own
instructions also say `.env.test` only, so update those too.

### Add or change a Stop check
Edit the `CHECKS` block in `.claude/hooks/stop-checks.sh`. Each check is
`run <command>`. Keep it fast (under a minute); slow checks belong to the `tester` agent.

### Add a formatter after every edit (example of a new hook)
In `settings.json` → `hooks`:
```json
"PostToolUse": [
  { "matcher": "Edit|Write|MultiEdit",
    "hooks": [ { "type": "command", "command": "pnpm exec prettier --write \"$(jq -r '.tool_input.file_path')\" >/dev/null 2>&1 || true" } ] }
]
```

### Test a hook without Claude
```bash
echo '{"tool_name":"Bash","tool_input":{"command":"git push origin main"}}' | python3 .claude/hooks/guard.py
echo '{"tool_name":"Read","tool_input":{"file_path":".env.local"}}' | python3 .claude/hooks/guard.py
```
No output means "allowed"; otherwise you see the decision and reason.

### Turn a hook off for a moment
Comment it out in `settings.json` (or move the entry out) and restart the session. Don't
disable `guard.py` while agents are running.

### Per project vs. everywhere
- Per project (default here): `<project>/.claude/settings.json`, committed with the project so it
  applies on any machine.
- Your machine only, not committed: `<project>/.claude/settings.local.json`.
- Every project on your Mac: `~/.claude/settings.json` (same format). The paths in the hook
  commands use `$CLAUDE_PROJECT_DIR`, so a global copy needs the scripts in each project or
  absolute paths to `<path-to-this-repo>/project-template/.claude/...`.

## Running things with only `.env.test`

Next.js, Vite/Vitest and others load `.env`, `.env.local` and `.env.production` by themselves.
To make sure tests and builds never touch production values:

```bash
.claude/scripts/with-test-env.sh pnpm test --run
.claude/scripts/with-test-env.sh pnpm build
.claude/scripts/with-test-env.sh sh -c 'pnpm build && pnpm exec playwright test'
```

It mirrors the project to `$TMPDIR/claude-testenv/<project>/` without any `.env*` file,
installs dependencies there when the lockfile changes, loads `.env.test` into the process
(never printed) and runs the command. The `tester` and `e2e-supervisor` agents always use it.

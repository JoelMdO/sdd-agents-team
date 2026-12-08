#!/usr/bin/env bash
# Usage:
#   ./install.sh                      install agents + /engineer into ~/.claude (all projects)
#   ./install.sh --project <path>     install guardrails into one project: .claude/settings.json
#                                     (permissions + hooks, merged with any existing file),
#                                     .claude/hooks/*, .claude/scripts/* (test-env runner,
#                                     change-report.py, pr-report.py), .claude/templates/,
#                                     .github/workflows/agent-pr.yml (CI + visual report),
#                                     and .env.test + generated reports in .gitignore
# Re-run after pulling or editing this repo. Changed files are backed up first.
set -euo pipefail
cd "$(dirname "$0")"
repo=$(pwd)
stamp=$(date +%Y%m%d-%H%M%S)

if [ "${1:-}" = "--project" ]; then
  proj=$(cd "${2:?usage: ./install.sh --project <path>}" && pwd)
  backup="$proj/.claude/backup-$stamp"
  mkdir -p "$proj/.claude/hooks" "$proj/.claude/scripts" "$proj/.claude/templates"
  for src in project-template/.claude/hooks/* project-template/.claude/scripts/*; do
    rel=${src#project-template/}; dest="$proj/$rel"
    if [ -f "$dest" ] && ! cmp -s "$src" "$dest"; then mkdir -p "$backup/$(dirname "$rel")"; cp "$dest" "$backup/$rel"; fi
    cp "$src" "$dest"; chmod +x "$dest"; echo "installed $dest"
  done
  for src in templates/execution-report.md templates/pr-review.md templates/actions.md templates/design.example.json; do
    rel=".claude/$src"; dest="$proj/$rel"
    if [ -f "$dest" ] && ! cmp -s "$src" "$dest"; then mkdir -p "$backup/$(dirname "$rel")"; cp "$dest" "$backup/$rel"; fi
    cp "$src" "$dest"; echo "installed $dest"
  done
  # CI workflow (v4): checks, Neon branch, browser tests on the Vercel preview, visual report
  mkdir -p "$proj/.github/workflows"
  src=project-template/.github/workflows/agent-pr.yml; rel=.github/workflows/agent-pr.yml; dest="$proj/$rel"
  if [ -f "$dest" ] && ! cmp -s "$src" "$dest"; then mkdir -p "$backup/.github/workflows"; cp "$dest" "$backup/$rel"; fi
  cp "$src" "$dest"; echo "installed $dest (edit its commands to match CLAUDE.md)"
  settings="$proj/.claude/settings.json"
  [ -f "$settings" ] && { mkdir -p "$backup/.claude"; cp "$settings" "$backup/.claude/settings.json"; }
  python3 - "$repo/project-template/.claude/settings.json" "$settings" <<'PY'
import json, sys, os
tpl = json.load(open(sys.argv[1]))
cur = json.load(open(sys.argv[2])) if os.path.exists(sys.argv[2]) else {}
cur.setdefault("$schema", tpl["$schema"])
perms = cur.setdefault("permissions", {})
# v4: agents push feature branches (CI checks every push); guard.py denies main/master and merges
if "Bash(git push:*)" in perms.get("ask", []):
    perms["ask"].remove("Bash(git push:*)")
for k in ("deny", "ask"):
    lst = perms.setdefault(k, [])
    for rule in tpl["permissions"][k]:
        if rule not in lst: lst.append(rule)
# an allow rule must not undo a deny/ask from the template
if "allow" in perms:
    perms["allow"] = [r for r in perms["allow"] if r not in tpl["permissions"]["deny"] + tpl["permissions"]["ask"]]
hooks = cur.setdefault("hooks", {})
for event, groups in tpl["hooks"].items():
    have = hooks.setdefault(event, [])
    existing = {h.get("command") for g in have for h in g.get("hooks", [])}
    for g in groups:
        if not any(h["command"] in existing for h in g["hooks"]):
            have.append(g)
json.dump(cur, open(sys.argv[2], "w"), indent=2); open(sys.argv[2], "a").write("\n")
print("merged", sys.argv[2])
PY
  gi="$proj/.gitignore"
  grep -qxF ".env.test" "$gi" 2>/dev/null || { printf '\n# local test env (never commit)\n.env.test\n' >> "$gi"; echo "added .env.test to $gi"; }
  grep -qxF "reports/*/review.html" "$gi" 2>/dev/null || { printf '\n# generated review pages (python3 .claude/scripts/change-report.py)\nreports/*/review.html\n' >> "$gi"; echo "added reports/*/review.html to $gi"; }
  grep -qxF "reports/junit/" "$gi" 2>/dev/null || { printf '\n# test results and local visual reports\nreports/junit/\nreports/report.html\n' >> "$gi"; echo "added reports/junit/ to $gi"; }
  [ -d "$backup" ] && echo "previous versions backed up in $backup (add .claude/backup-* to .gitignore or delete it)"
  echo "Done. Restart Claude Code in that project, then run /hooks and /permissions to check."
  exit 0
fi

mkdir -p "$HOME/.claude/agents" "$HOME/.claude/commands"
backup="$HOME/.claude/backup-$stamp"
for src in agents/*.md commands/*.md; do
  dest="$HOME/.claude/$src"
  if [ -f "$dest" ] && ! cmp -s "$src" "$dest"; then
    mkdir -p "$backup/$(dirname "$src")"; cp "$dest" "$backup/$src"
  fi
  cp "$src" "$dest"
  echo "installed $dest"
done
[ -d "$backup" ] && echo "previous versions backed up in $backup"
echo "Done. In Claude Code run /agents to check."

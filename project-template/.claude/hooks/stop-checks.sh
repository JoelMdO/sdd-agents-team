#!/usr/bin/env bash
# Stop hook: when Claude finishes a turn with code changes, run fast checks on the changed files.
# If a check fails, Claude is told (exit 2) and keeps working to fix it. Runs at most once per
# stop (stop_hook_active) so it can never loop. Edit CHECKS below; see docs/HOOKS.md.
set -uo pipefail
input=$(cat)
case "$input" in *'"stop_hook_active": true'*|*'"stop_hook_active":true'*) exit 0;; esac
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || exit 0

# Changed files (staged, unstaged, untracked), excluding deleted ones
changed=$( { git diff --name-only --diff-filter=d HEAD 2>/dev/null; git ls-files --others --exclude-standard; } | sort -u )
[ -z "$changed" ] && exit 0

js=$(printf '%s\n' "$changed" | grep -E '\.(ts|tsx|js|jsx|mjs|cjs)$' || true)
py=$(printf '%s\n' "$changed" | grep -E '\.py$' || true)
out=""; fail=0
run() { local r; r=$("$@" 2>&1); local c=$?; if [ $c -ne 0 ]; then fail=1; out+=$'\n'"\$ $*"$'\n'"$(printf '%s' "$r" | tail -40)"; fi; }

# ---- CHECKS (edit me) ----------------------------------------------------------------
if [ -n "$js" ] && [ -f package.json ]; then
  pm=pnpm; [ -f package-lock.json ] && pm=npx; [ -f yarn.lock ] && pm=yarn
  # lint only the changed files, so old errors elsewhere don't block you
  [ -x node_modules/.bin/eslint ] && run $pm exec eslint --no-warn-ignored $js
  # whole-project typecheck (fast, needs no env)
  [ -f tsconfig.json ] && [ -x node_modules/.bin/tsc ] && run $pm exec tsc --noEmit
fi
if [ -n "$py" ]; then
  command -v ruff >/dev/null && run ruff check $py
  command -v mypy >/dev/null && [ -f pyproject.toml ] && grep -q "mypy" pyproject.toml && run mypy $py
fi
# Tests are NOT run here: they need .env.test and take longer. The tester agent runs them via
# .claude/scripts/with-test-env.sh.
# ---------------------------------------------------------------------------------------

if [ $fail -ne 0 ]; then
  echo "Stop checks failed on the files you changed. Fix these before finishing:$out" >&2
  exit 2
fi
exit 0

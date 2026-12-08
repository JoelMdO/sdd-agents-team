#!/usr/bin/env bash
# Run any command (build, tests, e2e, dev server) with ONLY .env.test as its environment.
#
#   .claude/scripts/with-test-env.sh pnpm build
#   .claude/scripts/with-test-env.sh pnpm test --run
#   .claude/scripts/with-test-env.sh pnpm exec playwright test
#
# Why: Next.js, Vite/Vitest and many tools load .env, .env.local and .env.production on their
# own. To guarantee they never see those (production) values, this script mirrors the project
# into a separate folder WITHOUT any .env* file, loads .env.test into the process environment
# (never printing it), and runs the command there.
set -euo pipefail
[ $# -gt 0 ] || { echo "usage: $0 <command...>" >&2; exit 64; }
root=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
if [ ! -f "$root/.env.test" ]; then
  echo "with-test-env: .env.test is missing. Ask the admin to create it (see .env.test.example)." >&2
  exit 3
fi
mirror="${CLAUDE_TEST_MIRROR:-${TMPDIR:-/tmp}/claude-testenv/$(basename "$root")}"
mkdir -p "$mirror"
EXCL=( '.git' 'node_modules' '.next' '.turbo' '.venv' '__pycache__' 'playwright-report' 'test-results' '.env' '.env.*' )
if command -v rsync >/dev/null; then
  args=(); for e in "${EXCL[@]}"; do args+=(--exclude "$e"); done
  rsync -a --delete "${args[@]}" "$root/" "$mirror/"
else
  # fallback: clear the mirror (keeping installed deps) and copy with tar
  find "$mirror" -mindepth 1 -maxdepth 1 ! -name node_modules ! -name .venv ! -name .claude-testenv-lock -exec rm -rf {} +
  args=(); for e in "${EXCL[@]}"; do args+=(--exclude "$e"); done
  tar -C "$root" "${args[@]}" -cf - . | tar -C "$mirror" -xf -
fi
# belt and braces: no env file may exist in the mirror
find "$mirror" -path "$mirror/node_modules" -prune -o -name '.env*' -type f -print -exec rm -f {} + >/dev/null

cd "$mirror"
lockhash() { { cat pnpm-lock.yaml package-lock.json yarn.lock uv.lock poetry.lock 2>/dev/null || true; } | shasum | cut -c1-40; }
if [ "$(cat .claude-testenv-lock 2>/dev/null)" != "$(lockhash)" ]; then
  if   [ -f pnpm-lock.yaml ];   then pnpm install --frozen-lockfile --prefer-offline >/dev/null
  elif [ -f package-lock.json ]; then npm ci --prefer-offline >/dev/null
  elif [ -f yarn.lock ];        then yarn install --frozen-lockfile >/dev/null
  elif [ -f uv.lock ];          then uv sync >/dev/null
  fi
  lockhash > .claude-testenv-lock
fi

set -a
# shellcheck disable=SC1091
. "$root/.env.test"
set +a
exec "$@"

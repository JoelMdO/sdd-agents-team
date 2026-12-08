# CLAUDE.md — <project name>

<!-- Copy to the project root as CLAUDE.md and fill in the <...> parts. The agents read this file. -->

## Project
<One or two lines: what it does (API, CLI, data pipeline, library) and who uses it.>

## Stack
- Python <3.12>
- Framework: <FastAPI | Django | Flask | none>
- Data: <SQLAlchemy | Django ORM | ...>, DB: <Postgres | SQLite>
- Validation: <pydantic v2>
- Env/packaging: <uv | poetry | pip + venv>, config in `pyproject.toml`

## Commands
- Install: `<uv sync>`
- Run: `<uv run fastapi dev app/main.py>`
- Format: `<uv run ruff format .>`
- Lint: `<uv run ruff check .>`
- Typecheck: `<uv run mypy .>` (or pyright)
- Tests: see Testing below
- Single test: `<uv run pytest tests/test_x.py::test_name -q>`
- Coverage: `<uv run pytest --cov=app>`
- Security: `<uv run pip-audit>`, `<uv run bandit -r app>`

## Testing
- TDD: <strict | light | off>   (default if blank: strict for features, light for improvements)
- Tier 1, mocked (every change): `<uv run pytest -m "not live">` — respx/responses for HTTP mocks
- Tier 2, live (real test services): `<uv run pytest -m live>` — tests marked `@pytest.mark.live`
  (register the marker in `pyproject.toml` and set `addopts = "-m 'not live'"`)
- Live tests: <ready | not ready — what is missing>
  - Env file: `.env.test` (gitignored; keys listed in `.env.test.example`)
- Env rule for agents: `.env.test` is the ONLY env file agents may read or use. Never commit it,
  never print its values. Agents never edit env files: if a new variable is needed they notify the
  admin, who adds it manually to `.env.test` and to production.
  - Database: <Postgres via `docker compose up -d db-test` | testcontainers-python> — `DATABASE_URL` in `.env.test`
  - Email: real sends through <Resend | SendGrid | Postmark | SMTP> using the test API key in `.env.test`
    - `LIVE_TEST_EMAIL_RECIPIENTS=<you@yourdomain.com,second@yourdomain.com>` — real addresses chosen by the admin; the ONLY addresses live tests may email
    - Optional automatic inbox check: `LIVE_TEST_IMAP_HOST`, `LIVE_TEST_IMAP_USER`, `LIVE_TEST_IMAP_PASSWORD` (an app password for one of those inboxes). Without it, the agent checks the provider's delivery status or asks you to confirm.
  - Third-party APIs: <Stripe test mode `sk_test_...` | ...>
- Run builds and tests that load env via `.claude/scripts/with-test-env.sh <command>` (only `.env.test`).
- Guardrails: `.claude/settings.json` + `.claude/hooks/` (see sdd-agents-team docs/HOOKS.md).
- Never point tests at production.

## Structure
- `<app/ | src/package/>` application code
- `tests/` pytest tests, fixtures in `conftest.py`
- `specs/` spec-driven development documents (spec.md, plan.md, tasks.md per feature)

## Conventions
- Type hints on all public functions; mypy/pyright must pass.
- Follow PEP 8 via ruff; docstrings on public modules, classes and functions.
- Use pydantic models at API boundaries; never trust raw request data.
- Config from env vars (pydantic-settings); document them in `.env.example`.
- No mutable default arguments; use context managers for files/connections.
- Async: do not call blocking I/O inside `async def`.
- Tests: pytest style (plain `assert`), fixtures over setup methods, mock external services.

## Do not
- Do not edit migrations that are already applied: <alembic/versions/ | */migrations/>.
- Do not add dependencies without asking.
- Do not commit or push unless asked.

# CLAUDE.md — <project name>

<!-- Copy to the project root as CLAUDE.md and fill in the <...> parts. The agents read this file. -->

## Project
<One or two lines: what the app does and who uses it.>

## Stack
- Next.js <15> (App Router | Pages Router), React <19>, TypeScript (strict)
- Styling: <Tailwind | CSS Modules | styled-components>; UI kit: <shadcn/ui | none>
- Data: <Prisma | Drizzle | Supabase | REST API at ...>
- Auth: <NextAuth/Auth.js | Clerk | Supabase Auth | none>
- Validation: <zod>
- Package manager: <pnpm | npm | yarn>
- Hosting: <Vercel | ...>

## Commands
- Install: `<pnpm install>`
- Dev: `<pnpm dev>`
- Lint: `<pnpm lint>`
- Typecheck: `<pnpm tsc --noEmit>`
- Tests: see Testing below
- Single test: `<pnpm test path/to/file.test.tsx>`
- Build: `<pnpm build>`

## Testing
- TDD: <strict | light | off>   (default if blank: strict for features, light for improvements)
- Tier 1, mocked (every change): `<pnpm test>` — Vitest/Jest + React Testing Library, MSW for HTTP mocks
- Tier 2, live (real test services): `<pnpm test:live>` — files `*.live.test.ts`, excluded from `pnpm test`
- E2E: `<pnpm exec playwright test>`
- Live tests: <ready | not ready — what is missing>
  - Env file: `.env.test` (gitignored; keys listed in `.env.test.example`)
- Env rule for agents: `.env.test` is the ONLY env file agents may read or use. Never commit it,
  never print its values. Agents never edit env files: if a new variable is needed they notify the
  admin, who adds it manually to `.env.test` and to production.
  - Database: <local Postgres via `docker compose up -d db-test` | Testcontainers | Supabase test project> — `DATABASE_URL` in `.env.test`
  - Email: real sends through <Resend | SendGrid | Postmark | SMTP> using the test API key in `.env.test`
    - `LIVE_TEST_EMAIL_RECIPIENTS=<you@yourdomain.com,second@yourdomain.com>` — real addresses chosen by the admin; the ONLY addresses live tests may email
    - Optional automatic inbox check: `LIVE_TEST_IMAP_HOST`, `LIVE_TEST_IMAP_USER`, `LIVE_TEST_IMAP_PASSWORD` (an app password for one of those inboxes). Without it, the agent checks the provider's delivery status or asks you to confirm.
  - Third-party APIs: <Stripe test mode `sk_test_...` | ...>
- Run builds and tests that load env via `.claude/scripts/with-test-env.sh <command>` (only `.env.test`).
- Guardrails: `.claude/settings.json` + `.claude/hooks/` (see sdd-agents-team docs/HOOKS.md).
- Never point tests at production.

## Structure
- `app/` routes, layouts, `page.tsx`, `route.ts` handlers
- `components/` shared UI; `components/ui/` design-system primitives
- `lib/` utilities, server helpers, db client
- `specs/` spec-driven development documents (spec.md, plan.md, tasks.md per feature)

## Conventions
- Server Components by default; add `"use client"` only when needed (state, effects, browser APIs).
- Data fetching in Server Components or server actions; never expose secrets to the client.
- Only `NEXT_PUBLIC_*` env vars reach the browser. Document new vars in `.env.example`.
- SEO: use the Metadata API (`export const metadata` / `generateMetadata`), one `<h1>` per page,
  `next/image` with `alt`, `app/sitemap.ts` and `app/robots.ts`.
- Accessibility: semantic HTML, labels on inputs, keyboard-reachable controls.
- Components: PascalCase files; hooks start with `use`; colocate tests as `*.test.tsx`.
- Validate all server inputs with zod.

## Do not
- Do not edit generated files: <e.g. prisma client, .next/>.
- Do not add dependencies without asking.
- Do not commit or push unless asked.

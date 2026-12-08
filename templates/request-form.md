<!--
Request form. Copy to <project>/specs/requests/<short-name>.md, fill in what you know,
then run:  /engineer specs/requests/<short-name>.md
Only "What" is required. Leave anything else blank and the planner will ask.
The two lines under "Route" are optional: fill them to skip the manager's guess.
-->
# Request: <short name>

## Route (optional override; beats the manager's triage)
route: <trivial | improvement | feature | bug | review>
TDD: <strict | light | off>
<!--
trivial      typo, copy, rename, config value. developer → tester → review
improvement  changes something that exists (SEO, a CTA, a field). light plan, one approval, TDD light
feature      new capability (new table, new service, new page flow, auth, payments). full spec + plan + TDD
bug          something that should work is broken. failing test first, then fix
review       review or audit only, no code changes
Blank = the manager picks and tells you the route and steps before starting; reply to change it.
-->

## What
<One or two sentences. e.g. "Add a 'Book a demo' button to the home page hero.">

## Why
<The goal or problem. e.g. "More demo sign-ups from organic visitors.">

## Where (improvements and bugs)
<Page, URL, route, file or feature it touches. e.g. "/ (app/page.tsx), hero section">

## Who uses it
<e.g. anonymous visitors, logged-in customers, admins>

## Must have
- <e.g. Button visible above the fold on mobile and desktop>
- <e.g. Opens the Calendly booking page in a new tab>

## Nice to have
- <...>

## Out of scope
- <...>

## Done when (in plain words; the planner turns each line into an EARS requirement R-n)
- <e.g. Clicking the button on mobile opens the booking page>
- <e.g. A "demo_click" analytics event is recorded>

## Bug details (bugs only)
- Steps to reproduce:
- Expected:
- Actual:
- Error message / screenshot:

## External services involved
<!-- tick what this touches; live tests will be written for each -->
- [ ] Database
- [ ] Email (live tests send to the addresses in LIVE_TEST_EMAIL_RECIPIENTS only)
- [ ] Payments: <provider>
- [ ] Other API: <name>

## Constraints and references
<Design links, copy text, deadlines, libraries to use or avoid, SEO keywords, etc.>

## Settings for this request (optional)
- Stop for my approval: <after spec and plan (default) | after plan only | at the end only>

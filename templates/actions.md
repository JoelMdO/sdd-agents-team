<!--
Your to-do list: ONE per project, saved as reports/ACTIONS.md and committed with the code.
It is the single place that defines every A-n (an action a person must take) and says, for each
one, what it is, why, what exactly to do, how we know it is done, and what it blocks.
The engineering-manager (or /engineer) keeps it current; /change-report and /status read it and
add missing entries. Rules: docs/REPORTS.md ("Ids and your to-do list") in the agents repo.

Rules
- A-n ids are project-wide and never reused or renumbered. Next free number = highest A-n + 1.
- An entry never leaves the file: when it is finished it moves to "Done" (or "Not needed") with
  the date and who confirmed it.
- Every id written here (R-n, T-n, F-n, D-n, Q-n, other A-n) has its plain title next to it and,
  where it is defined in another file, a link to it.
- Never write a secret or an env value; env variables by NAME only.
Delete these comments and the example entries when you fill it in.
-->
# Your to-do list

Updated <YYYY-MM-DD HH:MM> by <engineering-manager | /change-report | /status>.
Reply to the agents with "A1 done" (or "A1 done: <note>") when you finish an item.

## At a glance
<!-- One row per entry that is not Done or Not needed. Order: what blocks the next step first. -->
| Id | What (plain words) | Status | Who | Blocks | Spec / branch |
|---|---|---|---|---|---|
| A1 | <Add the `RESEND_API_KEY` secret in Vercel (production)> | Needs you | admin | deploy | <007-signin-consent · feat/signin-consent> |
| A7 | <Get counsel's written OK for the new sign-in sentence> | Waiting on others | counsel (admin asks) | deploy | <007-signin-consent> |
| A8 | <Decide 11 review findings that changed after you approved them> | Needs you | admin | push | <007-signin-consent> |

Status words: **Needs you** (a person on our side must act) · **Waiting on others** (someone
outside the team: counsel, a client, a provider) · **Agents** (the team is still doing it; no
action from you) · **Done** · **Not needed**.

## Needs you

### A1 · Add the `RESEND_API_KEY` secret in Vercel (production)
| | |
|---|---|
| Status | Needs you |
| Why | <Sign-in emails are sent with Resend; production has no key, so emails would fail after deploy (R-4 "send the sign-in link by email").> |
| Blocks | <deploy (not the push)> |
| Raised | <2026-12-02 by architect in plan.md "Admin actions", during T-32 "Send sign-in emails with Resend"> |
| Tracked in | <[plan.md](../specs/007-signin-consent/plan.md) · [execution.md](../specs/007-signin-consent/execution.md)> |

**Steps**
1. <Open Vercel → project `<your-project>` → Settings → Environment Variables.>
2. <Add `RESEND_API_KEY` for **Production** only. Value: the production API key from Resend → API Keys (it starts with `re_`).>
3. <Do not redeploy yet: that happens in A3 · Run the production migration and deploy.>

**Done when:** <the variable is listed in Vercel for Production. Reply "A1 done".>

### A8 · Decide 11 review findings that changed after you approved them
| | |
|---|---|
| Status | Needs you |
| Why | <You approved findings F1 to F11 at gate 2; the fixes since then changed what each one means, so each needs a new yes/no.> |
| Blocks | push |
| Raised | <2026-12-03 by engineering-manager after review loop 2> |
| Tracked in | <[execution.md → Review findings](../specs/007-signin-consent/execution.md)> |

**Steps:** for each finding, reply "accept", "fix" or "defer". The agents recommend:
| Finding | What it is, in plain words | What changed since you approved | Recommended |
|---|---|---|---|
| F1 | <Sign-in link expires after 24 h instead of 15 min (`lib/auth/link.ts:40`)> | <now 1 h after the fix> | <accept> |
| F2 | <...> | <...> | <fix> |

**Done when:** every finding above has your answer, recorded in the Review findings table.

## Waiting on others

### A7 · Get counsel's written OK for the new sign-in sentence
| | |
|---|---|
| Status | Waiting on others · <counsel, asked by the admin on 2026-12-02> |
| Why | <The consent sentence under the sign-in button is legal text (R-2); it must not go live without counsel's written OK.> |
| Blocks | deploy |
| Raised | <2026-12-01 by planner as Q2, made an action at gate 1> |
| Tracked in | <[spec.md R-2](../specs/007-signin-consent/spec.md)> |

**The exact text to approve:** "<By signing in you agree to our Terms and Privacy Policy.>"

**Steps**
1. <Send the sentence above to counsel (done 2026-12-02).>
2. <When the written OK arrives, save it (PDF or email) where you keep legal records, and reply "A7 done: <date of OK>".>
3. <If counsel changes the wording, paste the new wording: the agents update R-2 and the code.>

**Done when:** <you confirm the written OK exists, with its date.>

## Agents are on it
<!-- Optional: work the team still owes, so the list shows the whole picture. No steps for you. -->
| Id | What | Who | Next |
|---|---|---|---|
| T-33 | <Run the full test gate and E2E after A8> | <tester, e2e-supervisor> | <starts when A8 is done> |

## Done
<!-- Newest first. Keep the entry text short: title, date, who confirmed, any note. -->
- ~~A2 · Turn on the pre-commit git hook~~ · done <2026-12-03>, confirmed by <admin> · <note>

## Not needed
- ~~A4 · <...>~~ · <why, date, who decided>

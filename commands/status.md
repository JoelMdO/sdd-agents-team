---
description: "Where things stand: what is done, what you must do (with exact steps), what is waiting on others, and what any id like A7, F3 or T-31 means. Usage: /status [id ...] [fix]"
argument-hint: "[ids to explain, e.g. A1 A7 F1-F11 T-31] [fix = add missing definitions to reports/ACTIONS.md]"
---

Arguments: $ARGUMENTS

Tell the human, in plain words, where the work in this project stands and what they must do.
You read the project's records; you do not change product code, run tests, commit or push.

## Rules
- Environment: `.env.test` is the ONLY env file you may read. Never open, print or quote any
  env file's values; env variables by NAME only.
- **No bare ids.** Every id you write (R-n, T-n, F-n, D-n, Q-n, AS-n, A-n) has its plain title
  next to it. A range (`F1 to F11`) only next to a list that names each one.
- Facts only. If an id is not defined anywhere, say so plainly ("A5 is not defined in any
  report"), then give your best reading from the records you found, labelled **Unknown** with
  the sources you used. Never present a guess as a fact.

## Where ids live (see "Ids and your to-do list" in docs/REPORTS.md of the agents repo)
| Id | Home |
|---|---|
| A-n (actions for a person) | `reports/ACTIONS.md` |
| R-n, Q-n, AS-n | `specs/<NNN>/spec.md` |
| T-n | `specs/<NNN>/tasks.md` |
| D-n, F-n | `specs/<NNN>/execution.md` (Decisions and deviations, Review findings) |

Older projects may use other places: `plan.md` "Admin actions", `reports/<branch>/review.md`
and `execution.md` "Open items", `specs/*/` notes, commit messages, and the manager's wrap-up
pasted into a file. Search them too (`grep -rn` for the id across `specs/`, `reports/`, `docs/`,
`CLAUDE.md`, and `git log --all --grep`). Do not read env files.

## Steps
1. **Collect.** Read `reports/ACTIONS.md` if it exists, then every `specs/*/tasks.md`,
   `specs/*/execution.md`, `reports/*/review.md` and `reports/*/execution.md` (other branches'
   packs only help define ids; the verdict comes from the current branch's pack). Note the current
   branch, `git status --porcelain` (uncommitted work) and the latest commit.
2. **If ids were given**, explain each one (expand ranges like `F1-F11`), one block per id:
   - `<id> · <plain title>`: what it is, why it exists, current status, who must act, what it
     blocks (push / deploy / nothing), where it is defined (path and section), and, when a person
     must act, the numbered steps and "Done when".
3. **Otherwise**, print the "Where things stand" summary:
   ```
   Where things stand · <project> · branch <branch> · <date time>
   Ready to push: <from reports/<current branch, "/" → "-">/review.md only (never another
   branch's pack), or "no review pack for this branch yet: run /change-report">
   Done (recent)
   - <id> · <plain title> · <evidence: Verified with test/run, or Done confirmed by whom and when>
   Needs you (in this order: what blocks the next step first)
   1. <A-n> · <plain title> · blocks <push/deploy/nothing>
      Why: <one line>. Do: <exact steps, or "see reports/ACTIONS.md A-n" if longer than 3 steps>.
      Then reply "<A-n> done".
   Waiting on others
   - <A-n> · <plain title> · <who, since when> · <what you do when it arrives>
   Agents still working / next
   - <T-n> · <plain title> · <next step>
   Not defined anywhere (needs a definition)
   - <id as seen> · <where it was used> · <best reading, Unknown>
   Full list: reports/ACTIONS.md
   ```
   Groups with nothing in them say "none".
4. **With `fix`**, or when `reports/ACTIONS.md` does not exist and you found open items: write or
   update `reports/ACTIONS.md` from `.claude/templates/actions.md` (if the template is missing,
   use: At a glance table; sections Needs you, Waiting on others, Agents are on it, Done, Not
   needed; each entry with Status, Why, Blocks, Raised, Tracked in, Steps, Done when).
   - Keep existing A-n numbers; new entries get the next free number. Never renumber or reuse.
   - An action that older records already call `A5` keeps that number if it is free, so the
     human's existing notes still match; say so in the entry's Raised line.
   - Where the records do not say why or how, write **Unknown** and add the question for the
     human to the entry, instead of guessing steps.
   - Then tell the human which entries you added or changed. Do not commit.
5. Finish with the one next thing the human should do.

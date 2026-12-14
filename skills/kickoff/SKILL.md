---
name: kickoff
description: Start a new project from a rough idea. Grills the user on architecture, then writes AGENTS.md, CLAUDE.md, a plan index and one detailed file per task, ready for delikit. Writes no product code.
argument-hint: "[your idea, as rough as you like]"
disable-model-invocation: true
---

# Kickoff

Turn a rough idea into files a fresh agent can build from, one task at a time.
The user rants and answers questions; you write everything. Write no product code.

## 1. Look first

List the folder. If any of `AGENTS.md`, `CLAUDE.md`, `plan/` or
`.claude/run-task.md` exists, read it and propose changes. Never overwrite it
without a yes.

## 2. Grill

Take the idea from the arguments or chat; if there is none, ask the user to dump
it unedited. If an interactive grilling or interview skill is already in your
loaded skills list, use it; do not search disk, probe missing paths, or install
skills without asking. Otherwise grill directly in rounds: ask numbered decision
questions with a recommended default so "yes" accepts it, never re-ask what the
user already said, and wait for answers before the next round.

Whichever grilling method you use, keep kickoff's file and stop rules and cover:

- the core job, and what is out of scope
- how a mistake is fixed (edit, delete, undo) and what data must never be lost
- stack, data, auth and security, external services, where it runs
- how it is proven to work: unit, end-to-end, lint, typecheck commands
- for each screen: layout, colours, what is shown, what every click does, empty
  and error states, phone width, reference images or sites

Research facts yourself and keep the URL and date. Decisions are the user's.
Write no files until they confirm the shared understanding. A question they
leave open goes under `## Assumptions` in `plan/spec.md` with the value you
chose, and is marked `(assumed)` wherever a task uses it.

## 3. Write the files

| File | Holds only |
| --- | --- |
| `AGENTS.md` | what every agent needs about this project: stack, layout, commands, constraints, and a "Read when" list pointing to `plan/spec.md`, `plan/PLAN.md` and other docs. Under 60 lines. No repeats of the user's global rules |
| `CLAUDE.md` | the line `@AGENTS.md`, then Claude-only notes if there are any |
| `plan/spec.md` | architecture decisions, each with its reason; rejected options; out of scope; assumptions |
| `plan/PLAN.md` | the index below, no task detail |
| `plan/tasks/NN-name.md` | one task each |
| `.claude/run-task.md` | the Init template in `../delikit/references/run-task.md` if `delikit` is installed, else minimal keys (`Plan and next task`, `Notes`, `Gates`, `Focused test`, `Constraints`, `High risk`, `Git`, `Close`) with no `Review:` line |

Create `.agents/` or other `.claude/` files only when something goes in them.

In `.claude/run-task.md`: delete the `Review:` line, so the user's global review
routing applies (`none` would switch reviews off); plan is `plan/PLAN.md`; the
Gates line notes that task 01 creates the commands; Close is "set the task's status and `Next:` in
`plan/PLAN.md`; write anything that differed from plan into the affected task
files".

If the folder is not a git repository, run `git init`, add a `.gitignore` that
covers `.env` and build output, and offer a first commit (delikit compares
against `HEAD`). If declined, say that delikit needs one before task 01.

### Plan index

```markdown
# Plan
Next: 01

| # | Task | Tier | Depends | Status |
| --- | --- | --- | --- | --- |
| 01 | [Foundation: add one expense, see the total](tasks/01-foundation.md) | medium | none | todo |
| 04 | Receipt photos | low | 01 | later |
```

### Tasks

- 01 is the thinnest end-to-end slice, and sets up the test, lint and typecheck
  commands.
- One task is one outcome a fresh agent can finish and check alone.
- Write a file for each task whose result is already decided. A task that is
  not decided stays one `later` row with no file.
- Tests belong to the task they test, written first (TDD). Add a separate
  verification task only to check several finished tasks together: all unit and
  end-to-end tests pass and the main flows work in the running app.
- Tier: `high` for auth, money movement, data loss, changes to existing data or security;
  `low` for small mechanical work; else `medium`.
- Name no models or agents. Routing lives in `~/.agents/routing.md`.
- Every detail traces to the user's words, their answers or a cited source. If a
  result needs a detail you do not have (a colour, a click, an empty state), ask
  while grilling; if it stays open, choose a value and mark it `(assumed)`.

### Task file

```markdown
# 03: Today's bookings
Tier: medium · Depends: 01, 02 · UI: yes, the user reviews it

## Goal
What the user can do when this is done.

## Context
Read first:
- `plan/spec.md#section` — decision that shapes this task
- `path/to/file` — existing pattern or interface to match

Traps and sources (`<url> — fact taken, date`), only what a fresh agent cannot find fast.

## Expected result
What is true on screen or in the data, exact and item by item. For UI:
- Header: today's date and the number of bookings.
- One row per booking, earliest first: time, name, party size.
- A cancelled booking is struck through and says "Cancelled".
- Click a row: the booking's detail page, with a link back.
- No bookings: the text "No bookings today".

## Steps
Short, and only where order matters.

## Done when
- [ ] tests for the expected result were written first and pass
- [ ] lint and typecheck pass
- [ ] real check: do X in the running app, see Y (UI: screenshot at phone and
      desktop width, shown to the user)

## Owned files
Files or directories this task may create or edit (keeps parallel tasks disjoint).

## Out of scope

## Notes
Filled in by the agent that does the task:
- Baseline HEAD:
- Reproduction / observations:
- Decisions / deviations:
- Checks run (exact commands and results):
```

## 4. Check, then stop

Check: every `PLAN.md` link opens a file and every task file has a row; each task
file has Read first, Owned files, Expected result, and Done when; no model name or unfilled `<...>` placeholder anywhere.

Then show the plan table and anything you assumed, and end with:
`Next: start a new chat and run delikit run-task 01`.
Do not start task 01.

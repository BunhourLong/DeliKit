---
name: new-task
description: Turn a rough feature idea, architecture note, or UI request into a goal-driven, research-backed task brief in an existing project's plan. Use when the user wants to create or queue work for an agent. For initial project architecture use kickoff. For implementing a task or writing product or test code use delikit.
---

# New task

Turn the user's rough request into a self-contained Markdown task file a fresh agent can implement and verify alone. Write no product code; stop after planning.

## 1. Inspect and research first

1. Find the active queue from `AGENTS.md`, `CLAUDE.md`, `.claude/run-task.md`, or `plan/PLAN.md`. Read one nearby task to match the project's ID, filename, status, and dependency conventions. If no queue exists yet, create `plan/PLAN.md` (`Next: 01` and a `| # | Task | Tier | Depends | Status |` table) and `plan/tasks/NN-name.md`.
2. Inspect relevant code, existing architecture decisions (`plan/spec.md`), and real check commands (test, lint, typecheck, build), using a routed read-only research worker when global routing requires it. Capture the exact `path:line` anchors the executor should read first.
3. Research unfamiliar libraries, APIs, platform limits, or interaction patterns before writing the brief. Verify facts instead of guessing, and record sources as `<url> — fact taken, date` in `## Context`.
4. Ask a focused question only when a missing answer materially changes the goal or safe scope. Record minor choices as `(assumed)` where used.

## 2. Shape the task

- Write one task file per independently verifiable outcome. Reuse a matching open task on a repeated request instead of duplicating it.
- Keep model names out of task files; routing lives in `~/.agents/routing.md` or `.claude/run-task.md`.
- **Settled UI:** specify layout, states (empty, loading, error), every user action, and phone/desktop review expectations directly.
- **Undecided UI or architecture fork:** when an important interaction or design choice depends on feel and has no established pattern, write a **design exploration task** first. Have its executor build two small, disposable prototypes for the same user journey with the same sample data, naming the tradeoff, how the user tries both, and what decision to record. Keep production implementation out of the exploration task (as a dependent follow-up task after the user chooses).

## 3. Write the task file

Match the project's existing task template if one is in use; otherwise use:

```markdown
# NN: Short title
Tier: low|medium|high · Depends: <IDs|none> · UI: yes, the user reviews it (omit if non-UI)

## Goal
What the user can do when this is done.

## Context
Read first:
- `path:line` or `plan/spec.md#section` — why the executor needs it

Traps and verified research (`<url> — fact taken, date`), only what a fresh agent cannot find fast.

## Expected result
Exact observable behavior on screen, in data, or in CLI/API output, item by item.

## Steps
Short, and only where order matters.

## Done when
- [ ] automated tests covering the expected result pass (written first if project uses TDD)
- [ ] project gates pass (<exact lint/typecheck/build commands>)
- [ ] real check: do X through the normal entry point, see Y (UI: screenshot/walkthrough for user review)

## Owned files
Explicit files or directories the executor may create or edit.

## Out of scope

## Notes
Filled in by the agent that does the task:
- Baseline HEAD:
- Reproduction / observations:
- Decisions / deviations:
- Checks run (exact commands and results):
```

Tier: `high` for auth, money movement, data loss, migrations/existing data changes, or security; `low` for small mechanical work; else `medium`.

For a design exploration task, replace the automated-test checkbox in `## Done when` with: both disposable prototypes run on the same sample data, tradeoffs are noted, and the user's choice is recorded before production work starts.

## 4. Link and verify

1. Link the brief from the active queue using its existing convention. Preserve unrelated entries, completion statuses, and `Next:` unless the user asked to reprioritize or the queue was empty.
2. Check before stopping: queue link resolves to the file, IDs and dependencies are valid, `Read first`, `Owned files`, `Expected result`, and `Done when` are concrete, and no model names or unfilled `<...>` placeholders remain.
3. Report the task ID, file path, any `(assumed)` choices or open decisions, and the execution command (`delikit run-task <ID>`).

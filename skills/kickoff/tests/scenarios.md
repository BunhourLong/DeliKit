# Kickoff scenarios

## S1: rough idea to project files

Run in a fresh agent, empty folder, with the grilling already answered.

Input: "A little expense tracker for me only, web app. Add an expense (amount,
category, note, date). Dashboard: this month's total big at the top, green if
under budget, red if over; a bar per category; clicking a bar lists that
category's expenses for this month. Budget set once in settings. USD only. Works
on phone. Receipt photos later, not now. Answers (confirmed): Next.js +
TypeScript, SQLite, Docker on a home server, Tailscale only, no login. Vitest and
Playwright, TDD. First slice: add one expense, see the monthly total."

Pass checks:
1. `AGENTS.md`, `CLAUDE.md` (imports AGENTS.md, repeats nothing), `plan/spec.md`,
   `plan/PLAN.md`, `plan/tasks/*.md`, `.claude/run-task.md` exist.
2. `PLAN.md` is an index only.
3. Every task file has Tier, Goal, Expected result, Done when; no model names.
4. The dashboard task keeps the user's colours and click target.
5. Invented product details are absent, or listed to the user as assumptions.
6. No product code is written.

Not covered: the live grilling rounds, which need a human.

Baseline (no skill, claude-sonnet-5-5, 2026-12-10): fails 1 (no spec.md, files at
root), 2 (decisions inside PLAN.md), 3 (no Tier or Expected result). Passes 4, 6.

With skill (same model, 2026-12-10): 6/6. Defects it reported (copyable example,
`Review: none` disabling review, no home for assumptions) were fixed afterwards
and not re-run.

No trigger check: `disable-model-invocation` means only the user starts it.
Last verified: 2026-12-10.

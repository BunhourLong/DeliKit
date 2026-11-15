---
name: delikit
description: Use when the user asks for Delikit, wants coding work delegated to subagents or run in parallel, asks to run, continue or split a project task or plan ("run-task", "next task", "work through the plan"), or wants a project set up for this workflow ("delikit init").
argument-hint: "[run-task <task> | split <task> | resume | init]"
---

# Delikit

Take a project task or plan to done with the fewest agents: one writer does a
whole task and the main session checks it. In this skill's own tests a writer
working alone passed as many hidden tests as a writer wrapped in a challenger, a
reviewer and repair rounds, in about a quarter of the time. So every extra agent
needs a reason that the user or the project gives.

The user's instructions and the project's rules take precedence over this skill.

## Ask first

- **Which model writes, and which reviews?** Ask only when neither the user nor
  the project routes that role; ask once, and only for roles this job uses.
  Offer the session's own model, models the user names, or your recommendation
  from the host's model list. Default if unanswered: none; wait before
  dispatching. Changes: step 3.
- **A rule the task leaves open that changes behaviour.** Default if unanswered:
  the most literal reading of the task, stated in the final report. Changes: the
  writer's brief.

Ask nothing the project files answer.

## Discover

Read `AGENTS.md`, `CLAUDE.md` and the files they point to, and
`.claude/run-task.md` when it exists. Find the task, plan, state and notes
files; the gates (test, lint, typecheck, build); model routing; required
reviews; what the project calls high risk; the Git policy. Read the sections
that apply, not whole plans. Create or change no configuration to discover it.
A project with none of this still works: the task comes from the user and the
gates from the repository. For `init`, `split` and `resume` read
[references/run-task.md](references/run-task.md).

## Steps

1. **Scope.** Load the task the user named, else the next unblocked task in the
   project's plan or state file. Record the Git state, including changes and
   untracked files already there. Check: you can state the outcome, the files it
   touches and the gates that prove it.
2. **Choose workers.** One writer per task, given the whole task. Several tasks
   run at once only when they share no files and no undecided interface. Do
   trivial work (documentation, configuration, a rename, one obvious line) in
   the main session, and do all of it there when the routed writer is the
   session's own model. Add no scout, challenger, case-list pass or second
   reviewer. Check: every worker has one task and files no other worker owns.
3. **Route.** Use the user's assignments and the project's routing as written,
   options included. Fill a gap by asking (see "Ask first") before the first
   worker starts. Confirm the host can run each model; report an unavailable
   model, never replace it. Check: every worker has a provider, model and
   options.
4. **Dispatch** with the host's native subagent tool, never a shell launcher
   ([references/execution.md](references/execution.md)). If the project mandates
   a launcher script, say so and ask. Each brief stands alone: the task text or
   its path, the project rules that apply, the files the worker owns, and the
   instruction to complete the task fully with tests, run the gates, and report
   changed files, each check with its result, and anything it is unsure of. For
   a bug, reproduce it first and put the reproduction in the brief. No secrets.
   Writers sharing a checkout own disjoint files; otherwise give each an
   isolated checkout. Check: each worker is running, or reported as unstartable.
5. **Check the result yourself.** Read the whole diff, new files included,
   against the task, not against the worker's summary. Run the gates after the
   last change. Send a defect back to the same writer with the failing input. A
   gate that cannot run is not a pass. Check: you saw every gate pass.
6. **Review only where the user's or the project's instructions require it, or
   the task is on the project's high-risk list.** Do not infer risk from the
   subject of a task. Where a review is required, start one reviewer with fresh
   context on the routed reviewer model and give it the task text and the
   complete frozen diff. Reproduce a finding before acting on it; a confirmed
   defect gets a regression test and a fix from the writer. Review again only
   when the instructions require it. Stop after the project's repair limit,
   else two failed repair rounds, and report the blocker. Check: every finding
   is fixed, or reported with the reason it was not; or the report says no
   review was required.
7. **Close.** Update the project's task, state and notes files as it prescribes.
   Follow its Git policy: never stage unrelated changes, and commit or push only
   when authorized. Stop after the task or plan the user asked for. Check: the
   state file names the next task, or the project has no state file.

## Verify

The gates' output after the final change, seen by the main session, and a Git
status showing only the task's files beside what was there at step 1. Report the
changed files, each worker's role and model, each check with its result,
readings you took where the task was open, and anything unverified.

## Common mistakes

- Adding a challenger, a case list or a second reviewer "to be safe" → that is
  the set-up that scored the same and took four to five times as long.
- Splitting one task between writers → one writer per task; split only between
  tasks that share no files.
- Reviewing and re-reviewing every task → one review of the complete diff, only
  where step 6 requires it.
- Calling a task risky because of its subject (money, data, parsing) when the
  project does not list it → no review; routing a reviewer model is not a
  requirement to review.
- Accepting a worker's "all tests pass" → run the gates yourself.
- Switching models when one hits a limit → report it and ask.
- Writing configuration while discovering → only `init` writes it, after the
  user agrees.

## Sources

Two tests of this skill against one model working alone, in the skill's
repository under `experiment/pilot/RESULTS.md` and `experiment/hard/RESULTS.md`.
Last verified: 2026-11-14 on T3 Code with OpenCode workers. Scenarios:
[tests/scenarios.md](tests/scenarios.md).

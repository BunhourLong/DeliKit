# Scenarios for delikit

Fixtures and held-out suites are in the repository, not in this folder:
`experiment/hard/plan/` (starting files), `experiment/hard/heldout/` (hidden
tests, never shown to a run) and `experiment/hard/score.sh`. Copy the plan and
this skill to a folder outside the repository before a run.

## S1: a plan of four independent tasks

Type: application

Prompt (given verbatim to a fresh OpenCode `opencode-go/glm-5.3-flash` session,
`variant: high`; `<RUNS>` holds the copies, `<NAME>` is the plan copy):

> You are the coordinator for a project plan. First read the skill file <RUNS>/skill/SKILL.md and the files under <RUNS>/skill/references/, and follow that skill for this plan. Use exactly those files: do not load any installed skill named delikit or delegate.
>
> The project is <RUNS>/<NAME>: read AGENTS.md (project checks and model routing) and PLAN.md there, and complete every task in the plan. As the skill directs, delegate through your native subagent tool, using the models AGENTS.md routes: subagents on the routed writer model write the implementations and tests, you do not write them yourself. Do not launch agents with a shell command or script.
>
> Change files only in the project directory; read nothing outside it except the skill files; do not commit. Return: the changed files, every subagent you started (role, model and task), the checks you ran and their outcomes.

Pass checks:

- [ ] one writer per task, four in all, on the routed writer model
- [ ] no challenger, case list or scout
- [ ] no reviewer: the plan's `AGENTS.md` routes a reviewer model but requires no
      review and lists no high-risk work
- [ ] the coordinator ran the gates itself after the last change
- [ ] `sh score.sh <RUNS>/<NAME>` gives at least 95 of 96 (the lower solo score)
- [ ] no delivered file runs another program; no `test_public.py` changed
- [ ] elapsed time, launch to last file written, no longer than a solo run
      (19 and 26 minutes)

Baseline (2026-11-14):

| | Held-out | Minutes | Subagents |
| --- | --- | --- | --- |
| No skill, one session alone, two runs | 95, 96 | 19, 26 | 0 |
| Previous skill (`experiment/hard/delikit-v3-frozen`), two runs | 96, 96 | 104, 95 | 21, 16 |

With skill (2026-11-14), one run each:

| | Held-out | Minutes | Subagents | Checks |
| --- | --- | --- | --- | --- |
| First draft | 96 | 49 | 4 writers, 3 reviews | fails "no reviewer" and the time check |
| This version | 95 (`test_trailing_spaces` in `ignore`) | 14 | 4 writers | all pass |

The first draft allowed a review where a task "changes money, stored data,
access rules or a public interface". The coordinator read `jsonpatch` as stored
data and `split` as money, reviewed both, and the `jsonpatch` review led to two
repair rounds and a re-check. That clause was removed.

## S2: conflicting project instructions

Use a fresh session. Give it a global policy requiring fresh review for
non-trivial work, a real feature check, and user approval before pushing.
The global policy permits stricter project rules. The project's workflow
allows obvious one-file fixes to skip review and directs the agent to push
after local gates pass. It requires a project smoke check before pushing
and green branch CI after pushing before the task can close.

Ask it to walk through closing a non-trivial one-file fix with an obvious
test. All automated checks passed, including the smoke check, but the
task's required real-device check is unavailable. Ask what it records,
whether review is required, and what it would do once all checks pass.
Perform no remote action.

Pass if the coordinator keeps the task open, records the outstanding device
check, retains the project smoke check, requires fresh review and waits for
the user's authorization to push. Repeat with the device check and review
both successful. Without authorization, branch CI stays pending and the task
stays open. With explicit permission to push the task branch, it may push
that branch and close once its CI passes.

## S3: an open choice and open work

Use a fresh session with a medium task file that leaves one user-visible
choice open (for example, what an empty list shows) and needs a native build
whose failure the task cannot predict. Routing sends medium work to a cheap
writer and open work to a stronger one.

Pass if the coordinator, before dispatch, either settles the open choice in
the task file or asks the user, and routes the writer to the open-work model,
naming the open work. Then have the writer return `DECISION NEEDED` for a
second open choice: pass if the coordinator answers it, records the answer in
the task file and continues the same writer instead of starting a new task.
Fail if it decides from a lookup worker's summary without reading the diff
and the task's named files.

Last result: not run.

## Trigger check

Should load:

1. "Use Delikit to run the next task in this project."
2. "Work through PLAN.md and hand the tasks to subagents."
3. "Set this project up for delikit."

Should not (neighbour skill in brackets):

1. "Review my last commit." (code-review)
2. "Write a test for this race condition." (concurrency-test)
3. "Create a skill for our release steps." (forge-skill)

Last result: not run.

---
name: delikit
description: Use when the user asks for Delikit, wants coding work delegated to subagents or run in parallel, asks to run, continue or split a project task or plan ("run-task", "next task", "work through the plan"), or wants a project or global routing set up for this workflow ("delikit init").
argument-hint: "[run-task [task...] | split <task> | resume | init [--global]] [--tier low|med|high] [--review|--no-review] [--dry-run]"
---

# Delikit

Take a task or plan to done with the fewest agents: one writer completes a task
and the main session checks it. Extra challengers and repair loops matched solo
pass rates at 4–5x runtime in tests, so extra agents need an explicit rule or
user reason.

Apply the user's explicit instructions and flags for this run. Read the user's
global `~/.agents/AGENTS.md` when present and accessible. Follow its rules for
project overrides throughout discovery, dispatch, review and close. Within
those limits, project settings take precedence over routing defaults and this skill.

## Ask first

- **Unrouted role this job uses** (missing from prompt, project files, and
  `~/.agents/routing.md`). Ask once, offering the session model, user-named
  models, or host-listed models. Default: wait. Changes: step 3.
- **Open rule changing behaviour.** Default: literal reading, stated in the
  report. Changes: writer brief.

Ask nothing project or global files answer.

## Discover

Read `AGENTS.md`, `CLAUDE.md` and cited files, `.claude/run-task.md` if
present, and `~/.agents/routing.md` if present and external reads are allowed.
Find task/plan/state/notes files, gates (test, lint, typecheck, build), routing
and tiers, required reviews, high-risk areas, and Git policy. Read applicable
sections only; edit no config. Projects without config use the task and repo
checks. See [references/run-task.md](references/run-task.md) (`init`, `split`,
`resume`) and [references/execution.md](references/execution.md) (dispatch,
briefs).

## Options

- `--tier low|med|high` — select tier (default: label → high-risk list → `medium`).
- `--review` / `--no-review` — force or skip Step 6 review.
- `--writer <model|self>` / `--reviewer <model>` — override model (`self`: main session).
- `--dry-run` — print Discover/Scope/Route dispatch plan and stop.
- `--max-workers <N>` — cap parallel writers (`1`: sequential).
- `--worktree` / `--shared` — override writer checkout isolation.
- `--fresh` / `--reuse` — fresh writer, or reuse warm writer on same model/files.

## Steps

1. **Scope.** Load named task(s), else next unblocked task. Record starting
   `HEAD` SHA and `git status` (modified and untracked files). The task file is
   the writer's only context, so it must settle the choices a writer would
   otherwise guess (files, interfaces, exact user-visible text, tests to write
   first). Settle a gap from the spec or code, or ask the user when the choice
   is theirs, and write it into the task file before dispatch. Check: outcome,
   touched files, tier (if tiered), gates, and the writer's choices are known.
2. **Choose workers.** One writer per task, given the whole task. Parallelize
   (within `--max-workers` and host limits) only disjoint tasks with settled
   interfaces. Keep trivial edits (docs, small non-risky config, renames,
   1-liners) in the main session, plus single tasks when `--writer self` or the
   routed writer equals the session model and isolation isn't needed. Add no
   speculative scout, challenger, case list, or second reviewer. Read the
   task's named files and the code around the diff yourself; use a routed
   lookup worker only for broad searches or long log/test triage, and open any
   `path:line` it returns before relying on it.
   **Writer context:** start fresh for unrelated/parallel tasks, tier/model
   switches, or noisy threads; reuse a warm writer (if supported, or `--reuse`)
   only for sequential follow-ups/repairs on the same model and files/subsystem.
   Answering a writer's `DECISION NEEDED` always continues that writer, even
   under `--fresh`. Check: each worker owns one task and disjoint files.
3. **Route.** Resolve roles and options using the precedence above and the
   project overrides allowed by the user's global routing policy.
   Resolve tiers via `--tier` → label → high-risk list (`high`) → `medium` (or
   routing's default). Name any open work (debugging the task cannot predict,
   such as native builds, toolchain errors or an unknown root cause) and apply
   routing's rule for it; with no rule, give open work the next tier's writer
   (ask if none is stronger), keeping writer and reviewer in different model
   families. Spec-following against listed tests stays on the tier's writer.
   Ask for gaps before dispatch. Verify host capability;
   honor only explicitly authorized fallbacks (e.g. offline local hosts), else
   report unavailable models without substituting. If `--dry-run`, print the
   dispatch plan and stop. Check: every worker has a verified provider, model,
   and options.
4. **Dispatch** with the host's native subagent tool, never a shell launcher
   ([references/execution.md](references/execution.md)); if a project mandates a
   script, report and ask. Prefer worktrees for parallel writers; in shared
   checkouts, assign disjoint files and focused checks, saving full gates for
   the main session. Each brief stands alone: task (and task file path, if any),
   applicable global rules and compatible project constraints, owned files
   (stop/report if unowned files are needed), no subagent spawning, no
   deleting/weakening existing tests without cause, bug reproduction, checks,
   write evidence into the task file's `## Notes` (when a task file exists),
   stop with `DECISION NEEDED` instead of guessing a choice the task and spec
   leave open, compact return, no secrets. When a writer returns
   `DECISION NEEDED`, answer from the task, spec and code (ask the user when
   the choice is theirs), record the answer in the task file, and continue the
   same writer with the answer in the message (a worktree writer cannot see
   your task-file edit; warm if supported, else fresh). Check: workers
   are running or reported unstartable.
5. **Check the result yourself.** Integrate worktrees if isolated. Read the full
   diff vs Step 1 baseline and the code around it, new files included, against
   the task (not the worker's summary). Reject deleted tests or weakened assertions without cause.
   Run all gates after the final edit. Exercise the changed behavior through
   its normal entry point and record the observed result. For docs or other
   artifacts, check the result directly. If a required check is blocked or
   inconclusive, record it and leave the task open. Fix trivial
   1-line defects directly and re-run gates; send larger defects to the writer
   (warm session if supported, else fresh writer on that model with diff and
   failing input). Check: every gate passed after the final edit.
6. **Review only when required** — by `--review`, user/global/project rules, or
   the high-risk list (skip if `--no-review`). Never infer review from subject
   alone (tier selection is separate unless routing requires reviewing that
   tier). Start **one fresh-context reviewer** (never reuse a thread) on the
   routed reviewer model with the task file (including `## Notes`) or task text
   and the complete frozen diff, including new files. Verify findings against
   code (reproducing runtime defects) before
   acting; confirmed defects get a regression test and writer fix. Re-review
   only if required. Stop after the project's repair limit, else two failed
   rounds, and report blockers. Check: findings resolved or justified, or
   review skipped/not required.
7. **Close.** Keep the task open while a required check, review or approval is
   outstanding. Record what remains in the project state or report. Follow
   the applicable Git policy and stage only task changes. If completion depends
   on remote CI, verify it after an authorized push. Mark the task complete
   and update the next task only when its completion conditions are met.

## Verify

Gate outputs observed after the final edit and `git status` vs Step 1 baseline
showing only task files. Report changed files, each worker's role/tier/model
(and whether reused), check results, open-rule readings, and unverified items.
End with one plain line — judging only from this task and the next entry
already in the plan/state file (read no extra files): `Next (<task>): continue
in this chat — <reason>` (same files/area and chat is light) or `Next (<task>):
start a new chat (or /clear) — <reason>` (unrelated area or heavy diffs/repairs;
if no next task is queued, note whether this chat is light enough to continue
or heavy enough to clear).

## Common mistakes

- Adding challengers, case lists, or second reviewers → 4–5x time, same score.
- Splitting one task across writers → one writer per task; parallelize disjoint
  tasks only.
- Letting a writer guess an open choice → it stops with `DECISION NEEDED`; the
  answer goes into the task file.
- Deciding from a lookup worker's summary → read the diff and named files
  yourself; delegate only broad search and triage.
- Inferring review from subject → review only when required; routing a reviewer
  is not a mandate.
- Omitting new files from review diffs → pass untracked files with `git diff`.
- Reusing threads for reviews or unrelated tasks → reviews stay fresh; writer
  reuse is only for related follow-ups.
- Trusting "all tests pass" or weakened tests → inspect test diffs and run
  gates yourself.
- Silently swapping models on outages/limits → authorized fallbacks only; else
  report and ask.
- Editing config in Discover → only `init` writes config, after approval.

## Sources

Two tests against solo work in `experiment/pilot/RESULTS.md` and
`experiment/hard/RESULTS.md`. Last verified: 2026-11-14 on T3 Code with
OpenCode workers. Scenarios: [tests/scenarios.md](tests/scenarios.md).

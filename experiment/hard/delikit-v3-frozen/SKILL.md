---
name: delikit-v3-frozen
description: Coordinate bounded coding work using available native subagents, or run one project task end to end using the built-in run-task mode. Use when the user asks for Delikit, delegation, parallel agents, or a project task through this workflow.
---

# Delikit

The main session is accountable for the outcome. Use this skill for a bounded
delegation or choose **run-task** to take one task through the project lifecycle.
For run-task, split, or resume, read [references/run-task.md](references/run-task.md).
For T3 or another host's delegation mechanics read
[references/execution.md](references/execution.md). The user's explicit scope and
higher-priority runtime instructions take precedence over this skill.

## Discover and preflight

Read applicable user and project instructions (`AGENTS.md`, `CLAUDE.md`, and
their references). Discover existing task configuration, especially
`.claude/run-task.md`, and search for the requested task, plan, state and notes,
including host-specific project configuration. Find gates (project test, lint,
typecheck and build checks where applicable), reviewers, risk and Git policies.
Read the relevant sections, not whole plans.
An explicit task takes precedence over a roadmap. Preserve uncommitted and
untracked user work. Do not create or modify configuration merely to discover it.

Resolve goal, boundaries, relevant invariants, dependencies and expected output
before a dependent worker starts. Identify what can be done independently,
including file ownership and shared external resources. Choose the smallest
useful number of workers; a direct search may beat a scout. A sequence with
tightly dependent decisions can stay in one agent.

Size the work by what the task leaves open, not by its kind. Parsing, state,
retries or several modules do not make a task open when its rules are written
down.

- **Trivial** (documentation, configuration, a rename, one obvious line, and
  none of the points under Open): one worker or none.
- **Specified** (every rule the code needs is written in the task or visible in
  the repository, and a mistake is cheap to undo): one worker gets the task text
  and the repository evidence. Skip "Checks before code": the steps before
  the code add time here and no correctness. The review described under
  "Execute and validate" still applies.
- **Open** (any one of these): the case list and the independent challenge.
  - a rule the code needs is missing, or can be read two ways;
  - the task's words are wider than its examples ("any number", "any length",
    "all existing callers"), or it points to an outside standard instead of
    stating the rules;
  - stored data, a public interface or existing callers must keep working;
  - a mistake costs money, data, security or a release, or the project marks
    the work high risk.

When unsure, number the requirements (step 1 below) and decide from the result:
no requirement marked `assumed` and none of the points above means specified.

## Checks before code

A writer left to choose its own cases tests the routine ones, so its first
version is only as complete as the cases it was given. Do this before any writer
starts on open work. Resolve model routing first (see "Model routing"); the
challenger is a worker too.

1. **Number the requirements.** One behaviour per line, in the task's words.
   Mark each `stated` (quote the task), `convention` (`path:line` in the
   repository), `documented` (the section of a standard or documentation the
   task names) or `assumed`. An assumption that changes behaviour is a question
   for the user; if the user does not answer, take the most literal reading of
   the task and record it on the requirement line and in the final report.
2. **Write cases for every requirement:** exact input and exact expected
   result, or, where the task allows several results, the property every valid
   result has. Never pick one valid result as the expected one.
   Cover, wherever the requirement has them:
   - the limit itself and both sides of it; zero, one and many; empty; equal or
     repeated values; order;
   - the least convenient *valid* value of each kind of input the task allows.
     Read the task's words, not the easy implementation: "a number" covers very
     large, zero, negative and fractional values; "a string" covers surrounding
     and inner whitespace, case and non-ASCII text; "a list" covers empty, one
     element, duplicates and other iterables;
   - every way to be invalid, the exact error, and that nothing changed
     afterwards;
   - what a sequence of calls leaves behind: after a rejection, after a failure,
     after a limit is reached, and counters that must start again;
   - existing behaviour that must stay the same, and older data or callers that
     must still work.

   An expected result must follow from the task text, existing behaviour or
   authoritative documentation. One you cannot derive is an open question (step
   1), not a case.
3. **Independent challenge.** Start a fresh read-only agent, on
   a different model from the writer when routing allows. Where the host cannot
   start one, make a separate pass yourself from the task text alone and report
   the challenge as not independent. Give the agent the task text
   and the relevant repository facts only: not your case list, not a design, not
   code written for this task. Ask it for:
   - cases a plausible first implementation gets wrong, each with the input, the
     expected result and the sentence of the task or of the named standard
     that requires it;
   - requirements that conflict or can be read two ways;
   - convenient library calls that break a stated rule, with the input that
     shows it.

   It edits nothing.
4. **Merge.** Keep a challenger case only when its expected result follows from
   the task; drop any other with one line of reason. Settle each ambiguity as in
   step 1. Never change a requirement to fit a case.
5. **Hand over.** The writer's brief carries the numbered requirements and the
   whole merged case list, and says: turn every case into a test, failing before
   the implementation where the project works test-first; report a case that
   looks wrong with evidence, never drop or alter it silently; the listed cases
   are the floor, not the definition of done.

The later review receives the same requirements and cases and checks the diff
against them, then looks for what the list missed.

## Model routing

Use the user's explicit model assignments and applicable project/task routing,
including defaults and settings, without asking again. Follow referenced project
instructions even if their routing is not in a table or a standard filename.
If routing is absent or incomplete, ask once for only the missing assignments:
user-selected models, use of the current session model where supported, or a
recommendation by the main session based on available models and evidence.
Do not assume a recommendation is approved, invent a fallback, or require an
answer for an unused role. A challenger or other read-only role without its own
assignment uses the reviewer's. Resolve all model assignments needed by the planned
workers before starting the first worker; if a gap requires a user answer, wait
for it before dispatching. If an assigned provider/model is unavailable or an
assignment conflicts, follow an already authorized fallback or report it and
ask for a decision. Check actual provider capabilities before dispatch; a model
catalog entry is not a guarantee of access. Do not hard-code model rosters.

## Execute and validate

Delegate with the host's supported native tools, never a shell worker launcher.
If a project mandates a script or CLI to launch workers, explain the conflict
and ask for a compatible route; do not silently use the launcher or ignore a
mandatory project rule. If a bug is being fixed, reproduce it before changing
code and provide the reproduction to the worker.
Keep each brief self-contained: goal, necessary context and constraints, owned
files/resources, concrete work, exclusions, for open work the numbered
requirements and case list from "Checks before code", and concise return format. Give a writer the
repository evidence it needs instead of leaving it to guess: the interfaces it
must call or keep (`path:line`), an existing pattern or test to copy, checks
that already fail before the change, and what other workers own. Read-only scouts return evidence with paths/lines and uncertainty.
Workers must not start other workers unless explicitly assigned that authority.
Send only necessary information; do not include secrets. Require actual access
controls where needed: role labels alone are not a sandbox.

Run independent work concurrently within host and project limits. Parallel
writers need isolated checkouts, non-overlapping ownership and agreed interfaces;
consider shared ports, databases and generated files too. A clean checkout may
omit uncommitted or ignored inputs: provide necessary context in the brief or
choose an appropriate available isolation. Never overwrite user changes. Work
that consumes another worker's output starts after that output exists.

Judge worker output against the task and evidence, not its success claim.
Integrate changes deliberately, check the combined diff including new files,
run applicable project gates after the final change, and obtain fresh-context
independent verification for non-trivial work when supported and authorized,
as well as any review required by project instructions. Verify review
findings; a confirmed defect needs a suitable regression check. Follow the
project's repair limit; otherwise stop after two failed repair rounds and report
the blocker. Report models, checks, findings, and anything unverified.

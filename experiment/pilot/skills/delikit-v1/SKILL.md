---
name: delikit-v1-archived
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

Resolve goal, acceptance checks, boundaries, relevant invariants, dependencies,
and expected output before a dependent worker starts. Identify what can be done
independently, including file ownership and shared external resources. Choose
the smallest useful number of workers; a direct search may beat a scout. A
sequence with tightly dependent decisions can stay in one agent.

## Model routing

Use the user's explicit model assignments and applicable project/task routing,
including defaults and settings, without asking again. Follow referenced project
instructions even if their routing is not in a table or a standard filename.
If routing is absent or incomplete, ask once for only the missing assignments:
user-selected models, use of the current session model where supported, or a
recommendation by the main session based on available models and evidence.
Do not assume a recommendation is approved, invent a fallback, or require an
answer for an unused role. Resolve all model assignments needed by the planned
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
files/resources, concrete work, exclusions, acceptance checks, and concise
return format. Read-only scouts return evidence with paths/lines and uncertainty.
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

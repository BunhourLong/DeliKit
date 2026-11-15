# Run-task option

Use for `delikit run-task [id or description]`, or when a user asks Delikit to
complete the next project task. This is part of Delikit; it does not invoke a
separate run-task skill or its script runner. Existing project task configuration,
task-specific instructions, and required project skills remain applicable.

1. Load the requested task, or the next unblocked task named in the project
   state/plan. Read only relevant notes and cited sections. Record the starting
   Git state and task baseline, including pre-existing changes and new files.
2. State the outcome, affected areas, invariants, risk, dependencies and
   exclusions. Size the task as [SKILL.md](../SKILL.md) describes; for open
   work resolve routing (step 4) and then follow its "Checks before code"
   (numbered requirements, a case list and an independent challenge) before any
   writer starts. Ask only
   about genuinely unresolved decisions. Preserve project requirements for plan
   approval and high-risk ownership.
3. If the task is too large to finish coherently, propose independently
   verifiable steps that preserve all requirements and keep inseparable changes
   together. Do not automatically begin the next task. Follow project limits on
   session scope. For `split`, produce the requested plan and stop; do not
   implement it unless separately authorized.
4. Resolve routing using Delikit's model rules, and follow
   [execution.md](execution.md) for the host's preflight and dispatch. Prepare bounded assignments;
   dispatch only the useful work. Include required project constraints, skills
   and, for open work, the numbered requirements and the merged case list in
   each writer's brief. For bugs reproduce the failure first.
   For behavior changes use the project's test-first rules where applicable;
   documentation-only changes need appropriate validation, not artificial tests.
5. Review and integrate the complete task diff, including untracked files and
   changes across checkpoints. Run scoped tests and full applicable gates. Use
   the project's required independent reviewers and test passes; for open work
   give reviewers the numbered requirements and the merged case list. Judge findings,
   fix confirmed defects, rerun affected gates, and re-review when warranted or
   required. Never count an unavailable required gate as a pass.
6. Once gates and review pass, update the configured task, state and notes with
   the outcome and next task. Follow the project's Git policy and existing user
   authorization; never stage unrelated changes. Stop after the task unless
   the user and applicable project instructions authorize a broader scope.
   Report changes, checks, models, limitations and next step.

## Resume

Read the recorded task, original baseline, notes, current diff, outstanding
checks and blockers. Continue at the unfinished step without claiming previous
checks ran again. An unavailable model is not permission to switch models.
If blocked or interrupted, record enough task, state, model, isolation and
failure information to resume, without marking the task complete.

## Missing project setup

Infer the task and available checks from the user's request, project instructions,
and existing files. If a necessary decision is absent, ask; do not invent a
state file, project policy, or passing gate. Propose persistent configuration only
when useful or requested and respect existing authorization before creating it.

# Run-task, split, resume and init

`delikit run-task [id or description]` is the steps in [SKILL.md](../SKILL.md)
applied to one project task. It does not call a separate run-task skill or a
script runner. Project task configuration and required project skills still
apply. Use test-first where the project requires it for behaviour changes;
documentation-only changes need a suitable check, not artificial tests.

## Split

For `delikit split <task>`, or when a task is too large to finish coherently:
propose steps that can each be verified alone, keep changes that cannot be
separated together, and lose no requirement. Stop after the proposal; implement
only when the user authorizes it. Do not begin the next task automatically.

## Resume

Read the recorded task, the original baseline, the notes, the current diff,
outstanding checks and blockers. Continue at the unfinished step without
claiming earlier checks ran again. An unavailable model is not permission to
switch models. When blocked or interrupted, record the task, state, model,
isolation and failure so it can be resumed, and do not mark the task complete.

## Init: set a project up

For `delikit init`, or when the user asks to set a project up. A project works
without this file; it saves discovering the same facts and asking for routing
in every session.

1. Discover as SKILL.md describes. If `.claude/run-task.md` exists, propose
   changes to it; never overwrite it.
2. Fill the template from what the project already shows. Ask only for what it
   does not show, normally the worker routing, and the Git policy when no
   instruction states one. Invent no gate, policy or file.
3. Show the result. Write `.claude/run-task.md` once the user agrees. Create
   nothing else.

```markdown
# Task configuration

- Plan and next task: <file and section> | none (the user gives the task)
- Notes: <file> | none
- Gates: <one command line that must pass>
- Focused test: <command for one test or package>
- Constraints: <instruction files and rules a worker must be told>
- High risk: <what needs a review, and who writes it> | none
- Review: <required reviewer and when> | none
- Git: <policy> (default: never stage, commit or push)
- Close: <files to update>; stop after one task

## Worker routing

| Job | Provider and model | Options |
| --- | --- | --- |
| Implementation, tests, fixes | <provider/model> | <options> |
| Review | <provider/model> | <options> |
```

# Run-task, split, resume and init

`delikit run-task [task ...]` runs the steps in [SKILL.md](../SKILL.md) across
one or more named tasks (or the next unblocked task), with optional flags from
SKILL.md. It does not invoke a separate run-task skill or script runner.
Project task configuration and required project skills still apply. Use
test-first where the project requires it for behaviour changes;
documentation-only changes need a suitable check, not artificial tests.

## Split

For `delikit split <task>`, or when a task is too large to finish coherently:
propose steps that can each be verified alone, keep changes that cannot be
separated together, and lose no requirement. Stop after the proposal; implement
only when the user authorizes it. Do not begin the next task automatically.

## Resume

Read the recorded task, the original baseline, the notes, the current diff,
outstanding checks and blockers. Continue at the unfinished step without
claiming earlier checks ran again. An unavailable model or unhandled provider
usage limit is not permission to switch models — record state and stop rather
than inventing an unapproved substitute. When blocked or interrupted, record
the task, baseline `HEAD` SHA, tier/model, isolation, finished steps, and
failure in the project's state/notes file (or output a structured resume block
in the final report if none exists) without marking the task complete.

## Init: set a project up (`delikit init`)

For `delikit init`, or when the user asks to set a project up. A project works
without this file; it saves discovering the same facts and asking for routing
in every session.

1. Discover as SKILL.md describes. If `.claude/run-task.md` exists, propose
   changes to it; never overwrite it.
2. Fill the template from what the project already shows. Worker routing
   defaults to `~/.agents/routing.md` when present; ask only for
   project-specific overrides (if any) and what the project does not show (such
   as Git policy when none is stated). Invent no gate, policy or file.
3. Show the result. Write `.claude/run-task.md` once the user agrees. Create
   nothing else.

```markdown
# Task configuration

- Plan and next task: <file and section> | none (the user gives the task)
- Notes: <file> | none
- Gates: <one command line that must pass>
- Focused test: <command for one test or package>
- Constraints: <instruction files and rules a worker must be told>
- High risk: <paths/areas routed as high tier or requiring review> | none
- Review: <required reviewer and when, if overriding global routing> | none
- Git: <policy> (default: never stage, commit or push)
- Close: <files to update>; stop after one task

## Worker routing

Inherits `~/.agents/routing.md` when present. List only project-specific overrides below, or omit this table when none apply:

| Job | Provider and model | Options |
| --- | --- | --- |
| <override job or omit> | <provider/model> | <options> |
```

## Global init (`delikit init --global`)

Scaffolds `~/.agents/routing.md` once so every project inherits default worker
routing without committing or `.gitignore`-ing routing files in every repo. If
`~/.agents/routing.md` already exists, propose edits instead of overwriting it.
Show the proposed file and write only after the user agrees; create nothing
else.

```markdown
# Global Worker Routing (Delikit)

Default worker routing for projects using `delikit`, unless `.claude/run-task.md` or project instructions override a row.

## Active routing

| Job | Provider and model | Options | Authorized fallback |
| --- | --- | --- | --- |
| High-risk implementation, tests, fixes | `<provider> / <model>` | `<options>` | — |
| High-risk review | `<provider> / <model>` | `<options>` | — |
| Medium implementation, tests, fixes | `<provider> / <model>` | `<options>` | — |
| Medium review | `<provider> / <model>` | `<options>` | — |
| Low implementation, tests, fixes | `<provider> / <model>` | `<options>` | — |
| Low review | `<provider> / <model>` | `<options>` | — |
| Read-only search & triage (optional) | `<provider> / <model>` | `<options>` | main session |

## Tiers, review, and context reuse

- **Default tier:** resolve `--tier low|med|high` -> task/project label -> project high-risk list (`high`) -> `medium`.
- **Reviews:** <every non-trivial task | high-risk and project-required only> (`--review` / `--no-review` overrides per run). Keep writer and reviewer in separate model families where available.
- **Context reuse:** reviews are always fresh; reuse a warm writer session only for sequential follow-ups or repairs on the same model and files/subsystem (`--fresh` forces new).
```

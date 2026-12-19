# Execution adapters

## Host dispatch

- Use the host's native subagent tool. Before the first T3 `delegate_task`, call
  `orchestrator_capabilities` once per thread as runtime instructions require.
- Use an enabled provider instance, exact model ID, and supported
  `target.options`.
- T3 roles (`implementation`, `review`, etc.) are labels, not sandboxes; require
  real access controls where needed.
- Use `isolation: "worktree"` for parallel writers and account for uncommitted
  or ignored inputs they will not see. Never create a child's checkout in the
  shell or inside its prompt.
- Follow runtime rules for async completion, waits, cancellation, and child
  questions; never poll a running delegate or silently replace it.

## Context reuse vs fresh sessions

- **Reviews and re-checks are always fresh** (a new `delegate_task` on T3;
  never `t3_thread_send` or session reuse).
- **Writers:** start a fresh session for unrelated tasks, parallel tasks,
  tier/model switches, or long/noisy threads. A sequential follow-up or repair
  on the **same writer model** and **same files/subsystem** may reuse an idle
  warm writer session where the host supports continuing it (unless `--fresh`
  is set). Answering a writer's `DECISION NEEDED` always continues that
  writer, with the answer in the message.

## Capability gaps & fallbacks

- If the host lacks cross-provider delegation, use its native tool only when it
  satisfies the chosen model and user request; otherwise explain the limitation
  and ask for a routing decision.
- Never substitute a CLI, script, model, provider, or wider permissions without
  explicit authorization (except fallbacks explicitly authorized in routing,
  such as an offline local host).
- Inspect actual host capabilities rather than assuming all hosts support T3
  features. If no suitable isolation exists, serialize writers. If no
  delegation tool exists, report the gap and ask (proceed in the main session
  only if authorized).
- Use a host model-list tool before recommending models; if availability cannot
  be established, say so and ask the user for an exact model or routing
  decision.

## Worker brief template

Write briefs that work without inherited history, global rules or ignored files. Keep
raw logs out of the main context and preserve verification evidence.

- **Goal:** task requirement or path, plus reproduction steps if fixing a bug.
- **Context:** read-first files/sections (`path:line` and why), relevant
  codebase notes, baseline `HEAD`, and non-ignored constraints (no secrets).
- **Owned files:** explicit files/directories this worker may edit (from the
  task file's `## Owned files` when present); stop and report to the
  coordinator if an unowned file is needed.
- **Constraints:** applicable global rules and compatible project requirements,
  no spawning subagents unless authorized, and do not delete existing tests or
  weaken assertions without an explicit requirement. If the task file or spec
  does not settle a choice (a design decision, an interface, user-visible
  behaviour), stop and return `DECISION NEEDED: <question, options considered>`
  instead of guessing; list every open choice you have found in that one reply.
- **Checks:** focused tests/lint to run (save full project gates for main
  session integration when sharing a checkout).
- **Task notes:** when a task file exists, update its `## Notes` section
  before returning (baseline `HEAD`, reproduction/observations, decisions or
  deviations, and checks run with exact results).
- **Return:** changed files, checks run with exact results, and any uncertainty
  or blockers (`path:line`); or `DECISION NEEDED` with the work done so far.

## Review brief

- Always dispatch in a fresh context on the routed reviewer model.
- Include the task file (including `## Notes`) or acceptance criteria and the
  complete frozen diff **including new untracked files** (or the exact starting
  baseline SHA plus new file paths).
- Verify each reported finding against the code before scheduling repairs.

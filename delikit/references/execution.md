# Execution adapters

Use the available host-native agent tool. Before the first T3 `delegate_task`,
call `orchestrator_capabilities` once per thread as runtime instructions require.
Use the enabled provider instance, exact model and supported `target.options`.
T3 roles are labels, not permissions. Use `isolation: "worktree"` for parallel
writers and account for unavailable uncommitted or ignored inputs. Never create
a child's checkout in shell or inside its prompt. Follow runtime instructions
for async completion, waits, cancellation and responding to child questions;
do not poll a running delegate or silently replace it.

If the host lacks cross-provider delegation, use its supported native tool only
when that satisfies the chosen model and user request. Otherwise explain the
limitation and obtain a routing decision. Never substitute a CLI, script, model,
provider, or wider permissions without authorization. Model options, available
tools and isolation differ across hosts; inspect actual capabilities instead of
assuming all hosts support T3 features. If no suitable isolation exists, serialize
writers. If no delegation tool exists and delegation is required, report the
limitation and request a decision; only proceed in the main session if the user
authorizes it or their request permits that. When recommending models, use a
host model-list tool if available; if availability cannot be established, say
so and ask the user for an exact model or routing decision.

Give each worker an independently usable brief: Goal, Context, Do, Don't, Done
when. Include the applicable task requirements, paths, relevant constraints,
expected checks, ownership and report format. Do not assume a child inherits
conversation history or ignored project files. For an independent review,
provide the task/acceptance criteria and complete frozen diff or exact baseline
plus new files. Each T3 review or re-check is a fresh delegation when required
by the active runtime. Preserve evidence and keep large logs out of the main
context.

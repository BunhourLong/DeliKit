# Pilot: does Delikit beat a solo run?

Written before any run started (2026-11-13). Results are in [RESULTS.md](RESULTS.md).

## Question

Does a task run through Delikit pass more held-out tests than the same task
given to one model working alone, and does the revised skill ("Checks before
code") do better than the previous one?

## Conditions

Every run is one OpenCode `opencode-go/glm-5.3-flash` session (`variant: high`)
started with T3 `delegate_task`, in its own copy of the task directory.

| Condition | What the session is told |
| --- | --- |
| `solo` | Work alone, no subagents, implement the task and its tests. |
| `v1` | Coordinate the task by following the previous skill ([skills/delikit-v1](skills/delikit-v1/SKILL.md)). |
| `v2` | The same prompt, pointing at the revised skill ([delikit](../../skills/delikit/SKILL.md), frozen copy used for the runs). |

In `v1` and `v2` the coordinator is GLM too, so no stronger model helps. It
starts its own OpenCode subagents with the routing in `tasks/AGENTS.md`: GLM
writes, `opencode-go/deepseek-v4.1-flash` reviews (and, in `v2`, challenges the
task before the writer starts). The `v1` and `v2` prompts differ only in the
skill path.

## Tasks

| Task | Kind | Held-out tests |
| --- | --- | --- |
| `duration` | parsing and formatting | 18 |
| `client` | API pagination with retries | 20 |
| `notes` | a change across three modules of an existing package | 23 |
| `limiter` | state and concurrency; the first experiment's task | 11 |

`limiter` is not a fresh task: its evaluator grew out of the failures seen in
the first experiment, and those failures motivated the revision. It is reported
separately from the three new tasks.

Each task has a `TASK.md`, starter code and a few public tests in `tasks/`. The
held-out suites and reference solutions were written and frozen before the first
run, kept outside every directory a run can see, and copied into `heldout/`
afterwards. Each reference solution passes its suite; each starter fails it.

SHA-256 of the frozen suites:

```
5066c35b7bd12bcaf89a18cb18ae3ab467baee443c6e7ce3f2b99d4fe9a40d67  duration/heldout_test.py
963c2d6ac5d165f3b8e84d2f523b66d1d77c00507795508c6ca73bc804e2098a  client/heldout_test.py
47100ac9ada9e28cfa0fe7fbe3890fe9fb53f736c80c1cbf7ee723d75775af95  notes/heldout_test.py
85f6ef8bdd5bae16c5ef2860e41c519b7350ba34c7d12a24f4a9ec8ef4dd1ce6  limiter/heldout_test.py
```

## Measures

Two repetitions of every task and condition: 24 runs.

1. **Delivered result** (main measure): held-out tests passed by the code the
   run leaves behind. This is what a user of the workflow gets.
2. **First version**: for `v1` and `v2`, the coordinator copies the writer's
   first version into `first/` before any review. For `solo` the first version
   is the delivered one. This shows whether the gain comes before or after
   review.

A held-out test with several sub-cases counts once and passes only if all of
them pass. A run that cannot finish for an outside reason (provider limit,
crash) is repeated and noted; a run that finishes with bad code is kept.

Score a directory with `python3 score.py <heldout_test.py> <candidate-dir>`.

## Known limits, stated in advance

- The tasks, the held-out suites and the skill revision have the same author, so
  the suites may favour the kinds of case the revised skill asks for. The
  revision names general case families only, and every expected result follows
  from the task text.
- Small Python tasks, two repetitions, two models, one host. Enough to see a
  large effect, not a small one, and not a general ranking.
- `v1` and `v2` use more model calls and time than `solo`. Elapsed time is
  recorded; tokens and cost are not available.
- A GLM coordinator is weaker than the main session people normally use, so
  these numbers are closer to a floor for Delikit than a ceiling.

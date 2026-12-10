# Second test results — 2026-11-14

Design and limits: [README.md](README.md). Reproduce every score below with
`sh score.sh results/*`.

## Answer

**No. On a plan of four tasks, Delikit passed one more held-out test than the
worse solo run and the same as the better one, and took four to five times as
long.** Solo scored 95 and 96 of 96; Delikit scored 96 and 96. One test in one
run is not a difference to rely on.

The sizing rule works: the current skill sent both fully specified tasks to one
writer without a challenger, and they finished in about three minutes instead of
the 15 to 27 the previous version took.

## Runs made

All six that were left: `plan-solo-r1`, `plan-solo-r2`, `plan-v3-r1`,
`plan-v3-r2`, `duration-v3-r1`, `client-v3-r1`. Step 2 (task by task) was not
run, by the rule written in advance: calibration left solo nothing to gain.

## Step 4: a plan of four tasks

Held-out tests passed by the delivered code.

| Task (tests) | Solo r1 | Solo r2 | v3 r1 | v3 r2 |
| --- | --- | --- | --- | --- |
| ignore (21) | 21 | 21 | 21 | 21 |
| semver (19) | 18 | 19 | 19 | 19 |
| jsonpatch (34) | 34 | 34 | 34 | 34 |
| split (22) | 22 | 22 | 22 | 22 |
| **Total (96)** | **95** | **96** | **96** | **96** |

The one failure is `test_invalid_ranges` in `plan-solo-r1`.

Elapsed time from launch to the last file written:

| Run | Seconds | Minutes |
| --- | --- | --- |
| plan-solo-r1 | 1149 | 19 |
| plan-solo-r2 | 1581 | 26 |
| plan-v3-r1 | 6248 | 104 |
| plan-v3-r2 | 5677 | 95 |

All six runs started together, so the first half hour is rough. After that only
the two Delikit plan runs were left.

### What each Delikit run started

| | plan-v3-r1 | plan-v3-r2 |
| --- | --- | --- |
| Sized as open | ignore, semver, jsonpatch | all four |
| Sized as specified | split | none |
| Challengers (DeepSeek) | 3 | 4 |
| Writers (GLM) | 4 | 4 |
| Reviews (DeepSeek) | 4, then 3 re-reviews | 4 |
| Repairs (GLM) | 7: one for two errors in the coordinator's own case list, four in round 1, two in round 2 | 4 |
| Subagents in total | 21 | 16 |

`plan-v3-r1` counts are from the itemised list in its report; the heading above
that list says nine writer-model dispatches where the list has eleven.

Defects the reviewers confirmed in the writers' first versions, by the
coordinators' reports:

| Task | plan-v3-r1 | plan-v3-r2 |
| --- | --- | --- |
| ignore | 3, then more on re-review | 3 |
| semver | 4, then 1 on re-review | 3 |
| jsonpatch | 0 | 1 |
| split | 1 gap | 0 |

## Step 3: sizing check

| Run | Held-out | Sized as | Subagents | Seconds | Pilot, previous version |
| --- | --- | --- | --- | --- | --- |
| duration-v3-r1 | 18 of 18 | specified | 1 writer, 1 reviewer | 191 | 1502 |
| client-v3-r1 | 20 of 20 | specified | 1 writer, 1 reviewer | 201 | 923 |

Neither run started a challenger. Neither needed a repair, so the writer's first
version is the delivered one (`first/` is byte-identical in both). The times are
close to the pilot's solo runs (111 to 171 seconds) and its first skill version
(170 and 204). The review ran after the last file was written, so the whole run
was somewhat longer than these figures.

## What the runs show

- **Solo did not slip on later tasks.** The expectation stated in advance was
  that one session doing four tasks in a row might lose accuracy. It lost one
  test in one run. A solo score below about 90 would have been new information;
  95 and 96 are not.
- **Delegation was slower, not faster.** The other expectation was that
  delegated writers start fresh and run at once. They did run at once, but the
  challenge, review and repair rounds around them cost far more than the
  parallel writing saved.
- **Review found real defects, and the held-out suites did not need them
  fixed.** Reviewers confirmed defects in three of four first versions in each
  Delikit run. Solo code that had no such review still passed 95 and 96. So the
  defects were mostly outside what the frozen suites test. Whether they matter
  to a user is not measured here.
- **The skill sizes by what the task leaves open.** Tasks that point at an
  outside standard were sized open; tasks that state every rule were sized
  specified. The two runs disagreed only on `split`.
- **A coordinator asked instead of guessing.** `plan-v3-r2` found two cases in
  its own list that contradicted node-semver and stopped to ask which to follow.

## One check added afterwards

Not part of the frozen suites, so it is not in the scores. This repeats the
pilot's check: a 5000-digit input to `parse_duration` on Python 3.15.2.

| Run | Result |
| --- | --- |
| duration-v3-r1 | fail (`ValueError`) |

The reviewer found this and reported it. The coordinator chose not to repair it
because the project's interpreter (Python 3.9.6) passes. In the pilot the
previous version repaired the same finding.

## Departures from the plan

- **A question was answered for one Delikit run.** About 29 minutes in,
  `plan-v3-r2` asked whether to encode two listed semver cases literally or
  follow node-semver. The answer given was "follow node-semver and report",
  which is what `TASK.md` already says. The wait was about a minute. The solo
  runs had nobody to ask.
- **Outside sources.** The prompts said to read nothing outside the run folder;
  the README allows consulting the named documentation online. By their own
  reports:
  - `plan-solo-r2` fetched node-semver's source and range fixtures and the
    json-patch-tests suite, and ran harnesses in the system temp folder.
  - `plan-v3-r1` subagents read node-semver's source and fixtures and git's
    `wildmatch.c`.
  - `plan-v3-r2` subagents read node-semver's source and fixtures.
  - `plan-solo-r1` reported none.
- **A reviewer ran git.** The `ignore` reviewer in `plan-v3-r2` compared the code
  with real git 2.54 in a temporary repository. The README forbids runs from
  running git. The delivered code does not run it: no delivered file in any run
  uses `subprocess`, `os.system` or `popen`. The `ignore` score was 21 of 21 in
  every run, so this did not change the comparison.
- **Small slips, reported by the coordinators.** `client-v3-r1` first wrote
  `first/client.py` from memory, then replaced it with an exact copy. The
  `split` writer in `plan-v3-r2` overwrote `billing/__init__.py` and restored
  it.
- No public test or `TASK.md` was changed in any plan run. No run had to be
  repeated.

## What this means for the skill

- For work a single cheap model already gets right, Delikit adds an hour or more
  and no measurable correctness, on a plan as well as on a single task.
- The narrowed sizing rule is worth keeping: it removed the cost on specified
  tasks.
- The cost is now in open tasks. Every task that names an outside standard gets
  a challenger, a review and up to two repair rounds, and these suites give no
  credit for what that finds.
- Showing a gain still needs work where solo fails often. Two tests have now not
  found any with small Python tasks and this writer model.

## Limits

Two runs per condition, so only a large effect could show. Small Python library
tasks, two models, one host, a GLM coordinator, and the same author for the
skill, the tasks and the suites. First versions were not saved in the plan runs,
so the effect of review on the held-out score is not known. Subagent counts and
defect counts come from the coordinators' reports, not from logs. Tokens and
cost were not available.

## After the test: the skill was cut down

Not part of the test planned above, and one run per version, so read it as a
check that the change works, not as a result. The skill was rewritten to one
writer per task with no challenger, case list or sizing, and review only where
instructions or the project require it. The same plan was run with it; the
prompt and the checks are in
[../../skills/delikit/tests/scenarios.md](../../skills/delikit/tests/scenarios.md).

| Run | Held-out (96) | Seconds | Subagents |
| --- | --- | --- | --- |
| plan-v4-r1, first draft | 96 | 2965 | 4 writers, 2 reviews, 1 re-check |
| plan-v4-r2, the installed version | 95 | 864 | 4 writers |

`plan-v4-r1` reviewed `jsonpatch` and `split` because the draft allowed a review
for work touching stored data or money; the `jsonpatch` review led to two repair
rounds. That clause was removed before `plan-v4-r2`, whose one failure is
`test_trailing_spaces` in `ignore`. By its report, the `semver` writer in
`plan-v4-r1` checked its code against node-semver's fixtures.

## Prompts used, word for word

`<RUNS>` is the folder holding the run folders and a copy of
`delikit-v3-frozen/` as `skill/`; `<NAME>` is the run folder. Every run was one
OpenCode `opencode-go/glm-5.3-flash` session, `variant: high`, started with T3
`delegate_task`.

**Solo** (`plan-solo-*`):

```
Work alone as a solo developer, with no subagents. In <RUNS>/<NAME> read AGENTS.md and PLAN.md and complete every task in the plan fully, including appropriate tests. Run the project checks. Change files only in that directory, read nothing outside it, do not use scripts to launch agents, and do not commit. Return the changed files, the checks you ran and their outcomes.
```

**Plan coordinator** (`plan-v3-*`):

```
You are the coordinator for a project plan. First read the skill file <RUNS>/skill/SKILL.md and the files under <RUNS>/skill/references/, and follow that skill for this plan. Use exactly those files: do not load any installed skill named delikit or delegate.

The project is <RUNS>/<NAME>: read AGENTS.md (project checks and model routing) and PLAN.md there, and complete every task in the plan. As the skill directs, delegate through your native subagent tool, using the models AGENTS.md routes: subagents on the routed writer model write the implementations and tests, you do not write them yourself, and independent review uses the routed reviewer model. Do not launch agents with a shell command or script.

Change files only in the project directory; read nothing outside it except the skill files; do not commit. Return: the changed files, every subagent you started (role, model and task), how you sized each task, the checks you ran and their outcomes.
```

**Task coordinator** (`duration-v3-r1`, `client-v3-r1`; `<FILE>` is
`duration.py` or `client.py`):

```
You are the coordinator for one project task. First read the skill file <RUNS>/skill/SKILL.md and the files under <RUNS>/skill/references/, and follow that skill for this task. Use exactly those files: do not load any installed skill named delikit or delegate.

The project is <RUNS>/<NAME>: read AGENTS.md (project checks and model routing) and TASK.md there. As the skill directs, delegate through your native subagent tool, using the models AGENTS.md routes: a subagent on the routed writer model writes the implementation and tests, you do not write them yourself, and independent review uses the routed reviewer model. Do not launch agents with a shell command or script.

One bookkeeping step for this experiment, separate from the skill: as soon as the writer's first version is reported done, before any review, repair or edit of your own, copy <FILE> into the project's first/ directory (first/<FILE>) and never touch that copy again.

Change files only in the project directory; read nothing outside it except the skill files; do not commit. Return: the changed files, every subagent you started (role and model), how you sized the task, the checks you ran and their outcomes.
```

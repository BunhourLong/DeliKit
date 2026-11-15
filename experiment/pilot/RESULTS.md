# Pilot results — 2026-11-13

Design and limits: [README.md](README.md). Reproduce every number below with
`sh score_all.sh`.

## Answer

**No. Delikit did not pass more held-out tests than a solo run, with either
version of the skill.** On the three new tasks one GLM session working alone
passed every held-out test, twice, so there was nothing left to gain. Delikit
delivered the same score and took several times longer.

## Scores

Held-out tests passed by the delivered code. In brackets: the writer's first
version, before any review.

| Task (tests) | Solo r1 | Solo r2 | v1 r1 | v1 r2 | v2 r1 | v2 r2 |
| --- | --- | --- | --- | --- | --- | --- |
| duration (18) | 18 | 18 | 18 (18) | not run | 18 (18) | not run |
| client (20) | 20 | 20 | 20 (20) | not run | 20 (20) | not run |
| notes (23) | 23 | 23 | 23 (23) | not run | 23 (23) | not run |
| limiter (11), not a fresh task | 10 | 9 | 10 (9) | 11 (10) | 10 (10) | 10 (10) |

Elapsed time from launch to the last file written, in seconds. Up to ten
sessions ran at once, so these are rough.

| Task | Solo | v1 | v2 |
| --- | --- | --- | --- |
| duration | 142, 171 | 204 | 1502 |
| client | 121, 111 | 170 | 923 |
| notes | 214, 137 | 527 | 1512 |
| limiter | 163, 144 | 479, 778 | 1636, 1067 |

Solo took 2 to 3.5 minutes. `v1` took 3 to 13. `v2` took 15 to 27.

## What the runs show

- **New tasks: a ceiling.** Solo scored 61 of 61 in both repetitions. These
  tasks state their rules precisely, and GLM follows precisely stated rules.
  The tasks cannot tell the three conditions apart.
- **Limiter: small and noisy.** Solo averaged 9.5 of 11, `v1` 10.5, `v2` 10.
  With two runs each this is not a difference anyone should rely on.
- **First versions.** On the limiter the writer's first version scored 9 and 10
  under `v1`, 10 and 10 under `v2`, and 10 and 9 solo. The revision's own goal,
  a better first version, is not shown.
- **Review did find real defects.** In three of the four Delikit limiter runs
  the DeepSeek reviewer found a failure on very large numbers that the writer
  had missed, and the repair fixed it (`v1` r1: 9 to 10; `v1` r2: 10 to 11).
- **Exact arithmetic cost `v2` a test.** Both `v2` limiter runs used exact
  arithmetic (r1 after a repair, r2 from the first version) and failed
  `test_float_subtraction_boundary`. That test
  expects ordinary float behaviour for `1.2 - 0.2`; under exact arithmetic the
  `v2` answer is defensible. The test was frozen before the runs, so the score
  stands, but it is the weakest test in the suite.
- **The revised skill was followed.** Every `v2` run started a challenger
  before the writer, gave the writer a numbered case list,
  and in two runs the writer corrected a wrong case with evidence.

## One check added afterwards

Not part of the frozen suites, so it is not in the scores. The duration task
says results are "exact for input of any length". On Python 3.11 and later,
converting more than 4300 digits raises `ValueError` unless the code avoids it.
Run on Python 3.15.2 with a 5000-digit input:

| Run | Result |
| --- | --- |
| duration solo r1, r2 | fail (`ValueError`) |
| duration v1 r1 | pass (the writer handled it in its first version) |
| duration v2 r1 | pass (the reviewer found it, the writer repaired it) |

The project's own interpreter is Python 3.9.6, where every run passes. This is
one run per Delikit condition and was chosen after seeing a run report, so it
is a lead, not a result.

## Departures from the plan

- 18 of the 24 planned runs were made. After the first repetition showed solo
  at the ceiling on the three new tasks, the second repetition kept solo on all
  four tasks and both Delikit versions on the limiter only. The six skipped
  runs (`v1` and `v2` on duration, client and notes) could only tie or lose.
- `duration-v1-r1` wrote its first-version snapshot to the wrong directory. It
  was scored from there and copied into `results/duration-v1-r1/first/`.
- No run had to be repeated for an outside failure.

## What this means for the skill

- For a small task with precise rules, hand it to one cheap model. Delegation
  adds time and no correctness.
- The revised skill sized all four tasks as "demanding" because of their kind
  (parsing, state, retries, several modules). That rule is too eager: it bought
  a challenger and a review for tasks solo already gets right.
- Where Delikit helped at all was review catching a defect the task text only
  implies ("a finite number" includes very large integers). That is the place
  to aim it: unstated implications and work with a real cost of failure.
- Showing a real gain needs tasks where solo fails often. None of these four
  do.

## Limits

Small Python tasks, one or two runs per cell, two models, one host, a GLM
coordinator, and the same author for the tasks, the suites and the revision.
Tokens and cost were not available.

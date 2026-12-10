# Experiments

The evidence behind the design of [Delikit](../README.md). Nothing here is
needed to use the skill.

- [pilot/](pilot/RESULTS.md): three small tasks plus a rate limiter, solo
  against two earlier versions of the skill.
- [hard/](hard/RESULTS.md): four tasks that leave rules to an outside standard,
  then the same four as one plan; the current skill's check run is at the end.

Each folder holds the task fixtures, the hidden suites and reference solutions
(`heldout/`), the scoring scripts, every run's output (`results/`) and the
skill versions that were measured. In those folders "the current skill" means
the version at the time of the test, kept as `pilot/skills/delikit-v1/` and
`hard/delikit-v3-frozen/`; their frontmatter names were changed afterwards so
skill tools do not load them as `delikit`. The live skill is in
[../skills/delikit/](../skills/delikit/SKILL.md).

The `AGENTS.md` files inside these folders are fixtures given to the test runs.
They apply only to those runs, not to work on this repository.

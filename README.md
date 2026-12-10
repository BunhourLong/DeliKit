<p align="center">
  <img src="assets/delikit-banner.png" alt="Delikit — One ticket, one cook. A deli clerk holding ticket number one." width="1200">
</p>

<p align="center">
  <strong>One writer per task. Your main agent checks the result.</strong><br>
  A pure Markdown skill pack from project kickoff and task specs through verified execution.
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#use">Use</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#settings-optional">Settings</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="skills/delikit/SKILL.md">Read the skills</a>
</p>

---

DeliKit is a three-skill pure Markdown pack — no runtime, background service, or
dependencies — covering [`kickoff`](skills/kickoff/SKILL.md),
[`new-task`](skills/new-task/SKILL.md), and [`delikit`](skills/delikit/SKILL.md).
Your main model plans and verifies while routed worker models write code in
parallel, closing every task through your project's real checks and Git rules.
Bring a `PLAN.md`, `TODO.md`, `docs/tasks/`, state file, or start fresh with
`kickoff`.

<p align="center">
  <img src="assets/delikit-flow.svg" alt="Delikit workflow: main agent scopes and routes tasks to parallel isolated workers, then checks the full diff, runs gates, and closes each task." width="960">
</p>

## Install

```sh
npx skills add BunhourLong/DeliKit
```

Pass `--skill delikit` (or `kickoff`, `new-task`) to install a single skill, or
clone and run `install.sh`:

```sh
git clone https://github.com/BunhourLong/DeliKit.git
cd DeliKit
sh install.sh
```

`install.sh` symlinks every skill under `skills/` (`delikit`, `kickoff`,
`new-task`) into each host folder it finds (`~/.claude/skills`,
`~/.codex/skills`, `~/.config/opencode/skills`, `~/.agents/skills`,
`~/.gemini/skills`, and T3 Code Antigravity) without overwriting existing
skills, and updates legacy top-level `delikit/` links cleanly so `git pull`
updates every host at once. Start a new session after installing. On Windows, or
without the script, copy `skills/*` into your host's skills folder.

## Use

### Included skills

| Skill | Purpose |
| --- | --- |
| [`kickoff`](skills/kickoff/SKILL.md) | Turn a rough idea into `AGENTS.md`, `CLAUDE.md`, `plan/spec.md`, `plan/PLAN.md`, and detailed `plan/tasks/` files. |
| [`new-task`](skills/new-task/SKILL.md) | Turn a feature idea or UI request into a goal-driven, research-backed task file in an existing plan. |
| [`delikit`](skills/delikit/SKILL.md) | Execute tasks from the plan with routed workers, full diff inspection, gates, and fresh-context review. |

Type these to your agent, not a shell (`/delikit ...` in Claude Code,
`$delikit ...` in Codex, or plain English such as *"use Delikit to do the next
task in the plan"*):

| Command | What happens |
| --- | --- |
| `delikit run-task` | Completes the next unblocked task from your plan or state file. |
| `delikit run-task <task...>` | Completes one or more named tasks (ids, headings, or descriptions). |
| `delikit split <task>` | Proposes smaller independently verifiable steps, then stops. |
| `delikit resume` | Picks up an interrupted or blocked task from recorded state. |
| `delikit init` | Scaffolds per-project `.claude/run-task.md` overrides (after approval). |
| `delikit init --global` | Scaffolds `~/.agents/routing.md` once for all projects. |

### Optional companion skills

DeliKit works standalone with zero required third-party skills. Some skills
automatically pair with an optional companion skill if it is already installed
in your host — for example, `kickoff` uses an interactive interview or grilling
skill such as [`grilling` / `grill-me`](https://github.com/mattpocock/skills)
when already present in your loaded skill list, and falls back to its built-in
grilling loop without probing disk or wasting tokens when none is installed.

DeliKit skills never install third-party skills without asking. To add an
optional companion skill yourself, install it explicitly:

```sh
npx skills add mattpocock/skills --skill grilling
```

For example:

> Use Delikit to do the next unblocked task in PLAN.md. Follow this project's
> model routing and run its checks before marking the task done.

<details>
<summary><strong>Flags &amp; options</strong></summary>

| Flag | Effect |
| --- | --- |
| `--tier low\|med\|high` | Select writer/reviewer tier from tiered routing (default: task/project label → high-risk list → `medium`). |
| `--review` / `--no-review` | Force or skip Step 6 fresh-context review for this run. |
| `--writer <model\|self>` / `--reviewer <model>` | One-off model override (`self` runs in the main session). |
| `--dry-run` | Run Discover, Scope, and Route; print the dispatch plan and stop before starting workers. |
| `--max-workers <N>` | Cap parallel writers (`1` forces sequential execution). |
| `--worktree` / `--shared` | Override checkout isolation for writers. |
| `--fresh` / `--reuse` | Force a fresh writer session, or reuse a warm writer on the same model and files (reviews always stay fresh). |

</details>

## How it works

- **One ticket, one cook** — one writer completes the whole task; disjoint
  tasks run in parallel worktrees; trivial edits stay in the main session.
- **Main agent verifies everything** — reads the full diff against the starting
  baseline (including new untracked files), inspects test changes, and runs
  your gates itself instead of trusting `"all tests pass"`.
- **Set routing once, override anywhere** — tiers (`low` / `medium` / `high`)
  live in `~/.agents/routing.md`; override per project in `.claude/run-task.md`
  or per run via flags.
- **Lean by default** — no challengers or repair churn; fresh-context review
  runs when required by routing, project high-risk lists, or `--review`, while
  warm writers can be reused on directly related sequential follow-ups.

<details>
<summary><strong>The seven steps, from scope to close</strong></summary>

1. **Scope.** Load named task(s) or the next unblocked one, and record the
   starting `HEAD` SHA and `git status`.
2. **Choose workers.** One writer per task; parallelize only disjoint tasks with
   settled interfaces; reuse warm writers only on related sequential follow-ups
   on the same model and files.
3. **Route.** Resolve roles and tiers using the precedence below, ask
   once for missing roles, and verify host support without silently swapping
   unavailable models (`--dry-run` stops here).
4. **Dispatch.** Start workers via the host's native subagent tool with a
   standalone brief (no inherited history/global rules, owned files only,
   existing tests protected).
5. **Check.** Integrate worktrees, read the complete diff including new files,
   reject weakened tests, run every gate and exercise the changed behavior.
6. **Review.** Only when required by `--review`, user/global/project rules, or
   the high-risk list: one fresh-context reviewer on the frozen diff including
   new files.
7. **Close.** Update task/state/notes files, follow Git policy (never stage or
   commit unasked), and stop.

</details>

## Settings (optional)

Apply the user's instructions and flags for this run. When present, the user's global `~/.agents/AGENTS.md` defines which project overrides are allowed. Within those limits, project settings take precedence over routing defaults and skill defaults.

Run `delikit init --global` once to create `~/.agents/routing.md` so every repo
inherits your default models and tiers without committing or `.gitignore`-ing
routing config in every project. Run `delikit init` inside a repo only when you
need project-specific gates, high-risk rules, or model overrides in
`.claude/run-task.md`.

<details>
<summary><strong>Example <code>.claude/run-task.md</code></strong></summary>

```markdown
# Task configuration

- Plan and next task: PLAN.md, section "Next"
- Notes: NOTES.md
- Gates: npm test && npm run lint && npm run build
- Focused test: npm test -- <file>
- Constraints: AGENTS.md
- High risk: auth, payments, database migrations
- Review: one reviewer for high-risk tasks
- Git: commit each finished task on its own branch; never push
- Close: tick the task in PLAN.md, append to NOTES.md; stop after one task

## Worker routing

Inherits `~/.agents/routing.md` when present. List only project-specific overrides below, or omit this table when none apply:

| Job | Provider and model | Options |
| --- | --- | --- |
| Implementation, tests, fixes | opencode / opencode-go/glm-5.3-flash | variant: high |
| Review | opencode / opencode-go/deepseek-v4.1-flash | variant: high |
```

</details>

<details>
<summary><strong>Host compatibility</strong></summary>

Delikit requires an agent host whose main session can launch subagents and
select their model. It has been tested on [T3 Code](https://github.com/pingdotgg/t3code)
with OpenCode workers; on Claude Code, Codex, and OpenCode it uses the host's
native subagent tool (untested cross-host — reports welcome). If your host
cannot run a requested model, Delikit reports it and asks instead of silently
substituting another model.

</details>

## Benchmarks

Skip Delikit for a single small change — just ask your agent directly. Delikit
trades a thin coordination step for model-cost division, parallel execution on
independent tasks, and uniform gate verification across multi-task plans.

| 4-task plan, 96 hidden tests (GLM 5.3 Flash writers) | Passed | Minutes |
| --- | --- | --- |
| One session working alone (two runs) | 95, 96 | 19, 26 |
| Earlier Delikit with challengers & repair rounds (two runs) | 96, 96 | 104, 95 |
| Lean Delikit — one writer per task (one run) | 95 | 14 |

- Extra challengers and repair rounds cost 4–5x the runtime for at most 1 extra
  pass in 96, so they were cut; optional fresh-context review stays available
  for high-risk work or strict projects.
- Full suites, logs, and scores: [pilot](experiment/pilot/RESULTS.md) and
  [second test](experiment/hard/RESULTS.md) (`sh experiment/hard/score.sh <run-folder>`).

<details>
<summary><strong>Repository</strong></summary>

| Path | Contents |
| --- | --- |
| [`skills/delikit/SKILL.md`](skills/delikit/SKILL.md) | The task execution skill (`run-task`, `split`, `resume`, `init`). |
| [`skills/delikit/references/`](skills/delikit/references/) | `run-task`, `split`, `resume`, `init --global`, and host execution notes. |
| [`skills/delikit/tests/scenarios.md`](skills/delikit/tests/scenarios.md) | Baseline and trigger check scenarios. |
| [`skills/kickoff/`](skills/kickoff/) | New-project grilling, spec, plan, and initial task files. |
| [`skills/new-task/`](skills/new-task/) | Goal-driven, research-backed task writer for existing plans. |
| [`install.sh`](install.sh) | Links `skills/*` into every host found. |
| [`experiment/`](experiment/) | Historical benchmarks, tasks, hidden suites, and scoring scripts. |
| [`assets/`](assets/) | Mascot banner, logo, social preview, and animated [`delikit-flow.svg`](assets/delikit-flow.svg). |

</details>

## Contributing & License

Issues and PRs are welcome — especially compatibility reports from hosts beyond
T3 Code. If you edit the skill, run the scenario in
[`skills/delikit/tests/scenarios.md`](skills/delikit/tests/scenarios.md) (scoring requires
Python 3) and include your results; any change adding another agent needs a
measured gain. Released under the [MIT License](LICENSE).

---

<p align="center">
  <sub>One ticket, one cook. Every result checked.</sub>
</p>

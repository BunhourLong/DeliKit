<p align="center">
  <img src="assets/delikit-banner.png" alt="Delikit — One ticket, one cook. A deli clerk holding ticket number one." width="1200">
</p>

<p align="center">
  <strong>One writer per task. Your main agent checks the result.</strong><br>
  An agent skill for turning your project's task list into finished, verified work.
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#use">Use it</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#what-the-tests-show">Test results</a> ·
  <a href="delikit/SKILL.md">Read the skill</a>
</p>

---

Delikit reads your project, gives each task to a worker on a model you choose,
checks the result in the main session, and closes the task according to your
project's rules. Independent tasks can run at the same time.

The skill is Markdown: no runtime, service or dependencies. Bring a `PLAN.md`,
a `TODO.md`, a `docs/tasks/` folder, a state file, or just a task you type.

## Install

```sh
git clone https://github.com/BunhourLong/DeliKit.git
cd DeliKit
sh install.sh
```

`install.sh` links the `delikit/` folder into the skills folder of every host it
finds (`~/.claude/skills`, `~/.codex/skills`, `~/.config/opencode/skills`,
`~/.agents/skills`), and never replaces anything already there. Because these
are links, `git pull` updates the skill everywhere; keep the clone where it is,
because moving or deleting it breaks the links. Start a new session so the host
loads it.

Without the script, or on Windows, copy the `delikit/` folder into your host's
skills folder.

## Use

In any project, type these to your agent, not to a shell. In Claude Code they
start with `/` (`/delikit run-task`), in Codex with `$` (`$delikit run-task`).
Plain words work too, for example "do the next task in the plan".

| Command | What happens |
| --- | --- |
| `delikit run-task` | Does the next unblocked task from your plan or state file. |
| `delikit run-task <task>` | Does the task you name: an id, a heading, or a description. |
| `delikit split <task>` | Proposes smaller steps for a task that is too big, then stops. |
| `delikit resume` | Picks up a task that was interrupted or blocked. |
| `delikit init` | Saves your project's settings so it stops asking (see below). |

For example:

> Use Delikit to do the next unblocked task in PLAN.md. Follow this project's
> model routing and run its checks before marking the task done.

A first run in a project with no settings usually asks one question: which model
should write the code. Everything else comes from what the project already has.

## Is it for you?

Use it when:

- you keep a plan or task list and want an agent to work through it one task, or
  one batch of independent tasks, at a time;
- you want your main model to plan and check while a cheaper model writes
  the code;
- you want every task to end the same way: your tests, lint and build run by the
  main agent, your state file updated, your Git rules followed.

Skip it for a single small change. Ask your agent directly; a coordinator adds
nothing there.

What you gain is a division of work: the strong model plans and checks, cheaper
models write, independent tasks run side by side, and every task closes the same
way. Do not expect more correct code. In the tests below, one cheap model working
alone came within one hidden test of every multi-agent set-up, so Delikit uses
one writer per task and adds reviewers where you or your project require them,
or for tasks on your project's high-risk list. Savings in cost and in the main
model's context are the intent; they were not measured.

## How it works

| Your main agent | One worker per task | Your main agent |
| :--- | :--- | :--- |
| Reads the plan, rules and model routing. | Writes the code and tests from a complete brief. | Reads the diff, runs the checks and updates the task. |

Independent tasks can run side by side. Trivial edits stay in the main session.

<details>
<summary><strong>The seven steps, from scope to close</strong></summary>

For each task:

1. **Scope.** It reads `AGENTS.md`, `CLAUDE.md`, your plan or state file and
   your test commands, then picks the task you named or the next unblocked one.
2. **Assign.** One writer per task, given the whole task. Tasks that touch no
   common files run in parallel; trivial edits stay in the main session.
3. **Route.** It uses the models your project names. If none are named, it asks
   you once which model writes, and does not guess.
4. **Dispatch.** It starts workers with your agent host's own subagent tool,
   never a shell script, and gives each a self-contained brief.
5. **Check.** The main agent reads the whole diff and runs your checks itself.
   It does not trust "all tests pass" from a worker.
6. **Review**, only where you or your project require it, or the task is on your
   project's high-risk list.
7. **Close.** It updates your task and state files and follows your Git policy.
   It never commits or pushes unless your project or you allow it, then stops.

</details>

## Requirements

An agent host whose main agent can start subagents and choose their model.
Delikit was tested on [T3 Code](https://github.com/pingdotgg/t3code) with
OpenCode workers, and its host notes cover T3 Code. On Claude Code, Codex or
OpenCode it follows the general rule "start workers with the host's own subagent
tool"; that has not been tested yet, and reports are welcome. Hosts differ in
which models a subagent can use: Claude Code subagents run Claude models, for
example. If your host cannot start a worker on the model you chose, Delikit says
so and asks; it does not switch models on its own.

## Project settings (optional)

`delikit init` proposes a `.claude/run-task.md` from what it finds in your
project and writes it only after you agree. You can also write it by hand. The
file name is the same on every host.

<details>
<summary><strong>Example project configuration</strong></summary>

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

| Job | Provider and model | Options |
| --- | --- | --- |
| Implementation, tests, fixes | opencode / opencode-go/glm-5.3-flash | variant: high |
| Review | opencode / opencode-go/deepseek-v4.1-flash | variant: high |
```

</details>

Use whatever provider and model names your host lists; on Claude Code that could
be `sonnet` for implementation and `opus` for review.

This file is where project-specific rules belong: required reviewers, file
owners, isolation rules, extra steps. It overrides the skill, so you never need
your own copy of Delikit.

## What the tests show

Two tests compared Delikit with one cheap model working alone, scored by hidden
test suites the workers did not see during the runs. The suites are published
now, so new runs on these same tasks are no longer blind. The tasks were small Python libraries:
`.gitignore` matching, npm version ranges, JSON Patch and weighted bill
splitting. The workers were GLM 5.3 Flash, with DeepSeek V4.1 Flash as the
reviewer.

| A plan of four tasks, 96 hidden tests | Passed | Minutes |
| --- | --- | --- |
| One session working alone, two runs | 95, 96 | 19, 26 |
| Earlier Delikit, with a challenger and review rounds, two runs | 96, 96 | 104, 95 |
| Delikit as it is now, one run | 95 | 14 |

- The extra checking in earlier versions bought at most one extra pass in 96
  and took four to five times as long, so it was removed. Review did catch real
  defects on one earlier task, which is why it stays available when you or your
  project ask for it.
- The current version finished fastest. That is a single run; treat it as a
  sign, not a guarantee.
- These are small tasks, one or two runs per condition, two models and one host.

Details, task files, hidden suites and every run's output:
[pilot](experiment/pilot/RESULTS.md) and [second test](experiment/hard/RESULTS.md).
Re-score any run with `sh experiment/hard/score.sh <run-folder>`.

## Repository

<details>
<summary><strong>Find your way around the repository</strong></summary>

| Path | Contents |
| --- | --- |
| [`delikit/SKILL.md`](delikit/SKILL.md) | The skill. |
| [`delikit/references/`](delikit/references/) | Run-task, split, resume and init details, and host notes. |
| [`delikit/tests/scenarios.md`](delikit/tests/scenarios.md) | A scenario to re-test the skill after a change. |
| [`install.sh`](install.sh) | Links the skill into every host found. |
| [`experiment/`](experiment/) | The two tests: tasks, hidden suites, scoring scripts, results, and the older skill versions they measured. Not needed to use the skill. |
| [`assets/`](assets/) | Mascot, README banner and social preview, with SVG sources and PNG exports. |

</details>

## Contributing

Issues and pull requests are welcome, especially reports from hosts other than
T3 Code. If you change the skill, run the scenario in
`delikit/tests/scenarios.md` and include the result. Scoring needs Python 3. The
recorded baselines used T3 Code with GLM 5.3 Flash workers; other hosts and
models can run the scenario, but their numbers are not comparable with those
baselines. A change that adds an agent needs a measured reason.

## License

[MIT](LICENSE).

---

<p align="center">
  <sub>One ticket, one cook. Every result checked.</sub>
</p>

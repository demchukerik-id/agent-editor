# agent-trio: specification

The intended behaviour of everything in this folder. A failing test and this file say what the code should do. Update it in the same change as the code. The build history is in `docs/history/`.

## 1. What it is

Three agent sessions work on one project, each on its own model, and none ever switches model (a prompt cache is per model, so a switch makes the next turn re-read the whole chat uncached).

| Role | Default model | Does |
|---|---|---|
| planner | Fable | researches, decides, splits the work into tasks, verifies, reports to the user |
| opus | Opus | hard parts, reviews sonnet's work |
| sonnet | Sonnet | bulk parts |

They never read each other's chats. They share one board in the project folder, and messages between them are one line that points at the board.

A small task that one cheap agent can do does not go through the trio: one lean agent does it.

## 2. Files

| Path | What |
|---|---|
| `bin/agent-trio` | the board and the three roles |
| `bin/trio-watch` | time-boxed watch: finds faults and improvements, tickets, fixers, cleanup |
| `bin/trio-watch-report` | benchmarks and the report page |
| `bin/trio-bench` | controlled comparison of setups on fixed tasks |
| `bench/arms.json`, `bench/tasks/`, `bench/results/`, `bench/cache/` | setups, tasks with hidden tests, round results, cached runs |
| `tests/test-*.sh` | one dry-mode suite per command |
| `skill/agent-trio/SKILL.md` | how an agent uses all this |
| `<project>/.trio/board.json`, `brief-<role>.md`, `lock` | per project: the board, the builders' briefs, the write lock |

All four commands are Python 3, standard library only. Errors are one line on stderr starting with the command's name. Exit 0 done, 2 wrong use or not allowed, 1 anything else. Each has a dry mode (`AGENT_TRIO_DRY=1`, `TRIO_WATCH_DRY=1`, `TRIO_BENCH_DRY=1`) that runs nothing external and prints `DRY: <command line>`.

## 3. The board (`agent-trio`)

`board.json` holds `name`, `mascot`, `plan`, `roles` (per role: pane, model, label, version, color), `tasks` and `log`. It is found by walking up from the current directory or from `$TRIO_DIR`. Every write takes a lock, re-reads, changes and replaces the file. The caller's role is the one whose pane is `$TMUX_PANE` (`$TRIO_ROLE` overrides).

Task status: `todo` -> `review` (a finished sonnet task) -> `done`. Other tasks go straight to `done`.

| Command | Who | Does |
|---|---|---|
| `start [dir] [--name N] [--mascot M]` | planner | creates the board and the plan file when missing; spawns a lean builder for each role whose pane is not alive; takes over the planner role when the old planner pane is gone; prints the planner's pin line. Running it twice changes nothing |
| `task <role> "<title>" --files a,b [--detail T] [--plan F] [--force]` | planner | adds `T<n>` and messages the owner. Refuses a file that another open task of a different owner lists. An idle owner's context is cleared first (`/clear`, only when its input line is empty; `AGENT_TRIO_NO_CLEAR=1` switches it off) |
| `show [T<n>]` | anyone | one task in full (for its owner: the worker rules above it), or all tasks and the last 15 log lines |
| `done T<n> "<summary>" [--files a,b]` | owner | sonnet's task goes to `review` and opus is told; any other becomes `done`; the planner is told |
| `review T<n> pass\|fixed "<notes>" [--files a,b]` | opus or planner | closes a task in review; `fixed` means the reviewer improved it. A planner review tells opus to skip it |
| `log "<text>" [--files a,b] [--task T<n>]` | anyone | adds a log line |
| `idea "<text>" [--big]` | anyone, any project | records an improvement to agent-trio itself for the watch |
| `stop` | planner | closes the builders' sessions; the board stays |

A message is tried 3 times, 5 s apart (a pane showing a prompt refuses typing for a while). One that still cannot be sent warns and does not fail the command: the board is already written.

Every command except `show` appends one line to the event log (`~/.local/state/agent-trio/events.jsonl` or `$AGENT_TRIO_EVENTS`): time, project, role, pane, command, task, owner, verdict, exit code, milliseconds, error text, each send (with its tries, and the reason when it failed) and spawn with its result, `cleared`. Past 2 MB the log is cut to its last 8000 lines. A logging failure never changes a command's result.

Builders start lean (`agent-spawn --lean`): no MCP servers, no skills, no user settings or global instructions, six file and shell tools, the pin plugin and the brief hook. A builder knows only its brief, the plan file and its task, so a task must be complete on its own.

## 4. The watch (`trio-watch`)

State in `~/.local/state/trio-watch/` (`$TRIO_WATCH_HOME`): `config.json` (started, expires, target, state), `tickets/`, `snapshots/`, `runs/`, `briefs/`, `watch.log`, `seen.json`. The target is the agent-trio folder being watched.

`install [--days N]` writes the config and three cron lines tagged `# trio-watch`: `check` every 15 minutes, and a bench round every third night. `uninstall` removes them. `status` shows config, cron and tickets.

Each `check` runs the detectors, opens one ticket per new fingerprint, dispatches one attempt, tidies, and writes the report. While the target's board has an open task with a log entry under 2 hours old, the code detectors and the dispatch are skipped (a builder is mid-edit).

| Detector | Finds | Severity |
|---|---|---|
| D1 | a failing check of `tests/test-agent-trio.sh` | minor for 1-3, major for more or when the suite cannot run |
| D2 | a command that does not compile; `agent-spawn` without `--model` | major |
| D3 | an event with exit code 1 | minor, major at 3 of the same |
| D4 | a failed send or spawn | minor, major for spawn |
| D5 | a board that is not valid JSON | major, needs the user |
| D6 | a task waiting over 2 hours whose owner's pane is gone | minor, needs the user |
| D7 | the skill fails its structure check | minor |
| D8 | the same refusal (exit 2) 5 times in 24 hours | improvement |
| D9 | an `idea` | improvement, major with `--big` |
| D10 | a benchmark under target on two days | improvement |
| D11 | a file in `bin/` 25% longer than its recorded size; once a size ticket is fixed, the recorded size of every `bin/` file moves to its current size; the same happens to a file that a finished board task lists, once the task ended after the size was recorded (planned growth) | improvement |

Ticket: `K<n>`, kind (bug, improvement), severity, fingerprint, title, evidence, status (`open` -> `assigned` -> `fixed` or `failed` ... -> `needs-user`), attempts.

Routing by class: `fable` takes major tickets, ideas, hand-filed tickets, benchmark and size findings, and anything unclassified; `opus` takes runtime faults (D3, D4); `sonnet` takes a few failing tests, the skill check and refusals. A failed attempt goes one model up, and after the last model the ticket needs the user. At most 6 attempts a day (the environment variable `TRIO_WATCH_CAP` overrides the 6), one at a time.

An attempt snapshots `bin/`, `tests/` and `skill/`, then tries in order: (1) the live pane of that role on the target's board gets a one-line message; (2) a new lean session opens in an editor tab with the ticket as its brief; (3) a headless lean run. Ways 1 and 2 end with `trio-watch resolve <id> "<note>"`; without it after 60 minutes the session is closed and way 3 runs.

A fix counts when the suite, the compile check and the skill check are clean and the ticket's own detector no longer reports it. For a failing-test ticket the test file from the snapshot must pass against the new code, so editing the test does not count. A headless fix that fails, or that changed nothing where no detector can re-check, is undone from the snapshot. Each fixed ticket adds a line to `CHANGELOG.md`.

Fixers may edit only the target's `bin/`, `tests/`, `skill/`, `SPEC.md` and `CHANGELOG.md`.

At expiry the watch writes the final report, stops dispatching, and opens a planner session that asks the user to extend (`extend --to-days N`) or stop (`uninstall`). No answer in 3 days: it stops.

`tidy` (in every check): fixer sessions closed 2 hours after their attempt ended, at most 3 open; snapshots packed when an attempt ends and deleted after 30 days; runs and briefs deleted after 30 days; `watch.log` trimmed past 512 KB; closed tickets archived after 30 days.

## 5. Benchmarks and report (`trio-watch-report`)

| Code | Name | Measure | Target |
|---|---|---|---|
| B1 | Handoff reliability | commands, sends and spawns that worked / all (exit 2 not counted) | 98% or more |
| B2 | Cycle time | median minutes from a task added to done, review included | 20 or less |
| B3 | First-pass rate | sonnet tasks reviewed `pass` / all reviewed | 70% or more |

`trio-watch-report [--json] [--html <path>] [--days N]` prints them with tickets and usage numbers, and the bench sections: every setup per round, the gain of `trio` against `single`, which setup is most efficient (highest mean quality, ties within one point to the lowest cost), and the cost share of each step of a multi-step setup. Dry and unfinished rounds are left out. Under three rounds the trend is "not known yet".

## 6. Comparing setups (`trio-bench`)

A setup ("arm") is data in `bench/arms.json`: a profile (`full` = an ordinary session, `lean` = the builder profile) and steps. A step has a model (or `owner`), a prompt, optionally `each: "task"` (once per entry of the plan step's `tasks.json`, opus-owned and sonnet-owned in two parallel threads), `writes` (`tasks` or `notes`: the product it must leave) and `when`.

A task is a folder in `bench/tasks/` with `TASK.md` (a full specification) or `BRIEF.md` (a short request that leaves the rules open), `start/`, and `hidden/test.sh`, which the agents never see and which prints `SCORE <passed>/<total>`. A brief task also has `hidden/CHECKS.md` (why each check is fair) and a naive reference that must score 30-70%.

`run [--tasks a,b] [--arms x,y] [--round name] [--fresh] [--keep]` gives each task to each arm in a fresh folder, alternating which arm goes first, scores it from outside the folder, and saves the round after every run. Per run: quality, cost, wall time, tokens, and every step with its model, cost and time. A finished run is cached under a hash of the task, the arm definition and its prompts; a later round reuses it unless `--fresh`. `show` lists rounds, `arms` lists setups.

The loop: run a round, find the costliest step that does not raise quality, change or remove it as a new arm, run again. Stop when two rounds give no better winner. The winner's rules go into the skill.

## 7. Measured so far

- A session loads about 45,000 tokens before it reads its task; the lean profile loads 7,000-10,000. Start-up context was 70% of a multi-agent run's cost before lean.
- On fully specified tasks every setup scores the same, and one lean Sonnet agent is the cheapest by about twelve times.
- A planner that restates the task wrote three times the output of an agent doing the task. The planner passes only what the task does not already say: the split, the owners, the interfaces, the open decisions.

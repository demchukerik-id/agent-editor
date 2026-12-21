---
name: agent-trio
description: Plan with one model and build with two others. A planner session (Fable) decides and hands out tasks, an Opus session builds the hard parts and reviews, a Sonnet session builds the bulk parts, and all three share one task board. Use when the user says "agent trio", "plan with Fable and build with Opus and Sonnet", "split this build across models", "spawn the trio", "hand out tasks to builders", or when a build has hard parts and bulk parts that can run side by side on different models. Not for a small task one agent can do, and not for one-off helper agents that need no shared board (use agent-spawn).
---

# Agent trio

A planner, an Opus builder and a Sonnet builder work on one project, each in its own session on its own model. No session ever switches model. They never read each other's chats: one board in the project (`.trio/board.json`) holds the tasks and a change log, and messages are one line that points at it.

The full behaviour of every command is in `SPEC.md` in the agent-trio folder (the folder that holds `bin/agent-trio`).

## Size the work first

A small task that one cheap agent can do goes to one lean agent (`agent-spawn claude <dir> --lean --model <model> "<brief>"`), not through the trio. On fully specified tasks one lean Sonnet agent scored the same as every other setup for about a twelfth of the cost. The trio is for work with open decisions and parts that can run in parallel.

## Planner steps

1. Research and decide. Write the plan file in the project folder: goal, pieces, which files each piece owns, how each is checked. Do not restate what the request already says. Write what it leaves open: the split, the owners, the interfaces between pieces, the decisions.
2. `agent-trio start [dir]` creates the board and opens the two builders. Pin yourself with the values it prints.
3. One `agent-trio task <opus|sonnet> "<title>" --files a,b --detail "<text>"` per piece. Hard pieces to opus, bulk pieces to sonnet.
4. Wait. Done and review messages arrive in your pane. Do not poll the builders.
5. Verify yourself: run the tests, read the changed files. Review a sonnet task yourself (`agent-trio review`) when opus is busy.
6. Report to the user. `agent-trio stop` closes the builders. The board stays for the next session.

## A good task

- Complete on its own. A builder starts lean (no skills, no global instructions) and its context is cleared before each new task, so it knows only its brief, the plan file and the task.
- Names its files. Two open tasks of different owners cannot list the same file.
- Says how to check it: a test command, an expected output or a checklist.

## Builder rules

Each builder gets these in its brief, and `agent-trio show T<n>` prints them above its task:

1. Wait for a task message. Read it with `agent-trio show T<n>`. Read the plan file it names once.
2. Touch only the files listed in your task. If you need another file, ask the planner in one line. A trio-watch ticket sent to you counts as a task for the target's `bin/`, `tests/` and `skill/`.
3. Never read another agent's pane or transcript. `agent-trio show` is how you see what the others changed.
4. When finished and tested: `agent-trio done T<n> "<one line: what changed and how you checked it>"`.
5. The planner reports to the user. You do not.
6. Opus only: on a review message, read the changed files, fix what is wrong yourself, then `agent-trio review T<n> pass|fixed "<notes>"`.

## Commands

| Command | Who | Does |
|---|---|---|
| `agent-trio start [dir] [--name N] [--mascot M]` | planner | Create the board and plan file, open missing builders. Safe to run twice. |
| `agent-trio task <role> "<title>" --files a,b [--detail T] [--plan F] [--force]` | planner | Add a task and message its owner. |
| `agent-trio show [T<n>]` | anyone | One task in full, or all tasks and the last 15 log lines. |
| `agent-trio done T<n> "<summary>" [--files a,b]` | owner | Finish a task. A sonnet task goes to review. |
| `agent-trio review T<n> pass\|fixed "<notes>" [--files a,b]` | opus or planner | Close a task in review. |
| `agent-trio log "<text>" [--files a,b] [--task T<n>]` | anyone | Add a change-log line. |
| `agent-trio idea "<text>" [--big]` | anyone, any project | Report an improvement to agent-trio itself. |
| `agent-trio stop` | planner | Close the builders. |

Task flow: `todo`, then `review` for a finished sonnet task, then `done`.

## The watch

If you notice something that would make agent-trio better, run `agent-trio idea "<text>"` from any project and keep working.

`trio-watch` checks agent-trio every 15 minutes through cron for a set number of days: it runs the test suite, reads the command log and the boards, files each fault or improvement as a ticket, and hands it to a fixer on the right model (a live session of that role, else a new session in an editor tab, else a headless run). Every fix is verified by the tests and logged in `CHANGELOG.md`. `trio-watch status` shows its state and tickets. The report page is `report/trio-watch.html` in the agent-trio folder, with three benchmarks: handoff reliability, cycle time and first-pass rate.

## Comparing setups

`trio-bench run` gives fixed tasks with hidden tests to each setup in `bench/arms.json` (one agent, the trio, a planner writing notes for one builder, and others) and records quality, cost, time and the cost of each step. Finished runs are cached, so a later round pays only for what changed. Only the planner starts a round: every call costs real usage.

## Verify

```
bash tests/test-agent-trio.sh
```

Run in the agent-trio folder. Everything runs in dry mode and touches no session. PASS is a final `N/N passed`.

## Gotchas

- A session can only pin itself, so `start` pins nobody: each builder pins itself from its brief, the planner from the printed line.
- A failed message send warns and the command still succeeds, because the board is already written. Check `agent-trio show` if a builder seems idle.
- Start a headless `claude` run from an agent's shell with `env -u TMUX_PANE`, or its end is taken for the end of that agent's own session.

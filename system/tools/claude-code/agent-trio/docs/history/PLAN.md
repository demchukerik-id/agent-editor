# agent-trio: plan with one model, build with two others

Planner: Tallis v1 [Fable 5.2]. Builders: Tallis v2 [Opus 5.5] (hard parts, reviews), Tallis v3 [Sonnet 5.5] (bulk parts).
Project folder: `/mnt/c/Users/demch/OneDrive/Desktop/claude code/agent-trio/` (call it `$P`). All work stays inside `$P`. The planner installs it afterwards.

## What it is

Three agent panes, each on its own model, none ever switching model. The planner writes a plan and hands out tasks. Workers get only the plan and their task, never another agent's chat. All three stay aware through one small board: tasks (owner, files, status) and a change log.

`agent-spawn` already has `--model <model>` (done by the planner). Everything else is the `agent-trio` command and its skill.

## Files and owners

| File | Owner | Task |
|---|---|---|
| `$P/bin/agent-trio` | v2 Opus | T1 |
| `$P/tests/test-agent-trio.sh` | v3 Sonnet | T2 |
| `$P/skill/agent-trio/SKILL.md` | v3 Sonnet | T3 |
| review of T2 and T3, fix in place | v2 Opus | T4 |

Never edit a file you do not own. If the spec is unclear, message the planner (one line), do not guess.

## Spec: `bin/agent-trio`

One Python 3 file, standard library only, executable, `#!/usr/bin/env python3`. Aim for under 350 lines. No classes unless needed.

State: `<project>/.trio/board.json`. Found by walking up from the current directory, or from `$TRIO_DIR` (the project directory) when set. Every write takes an exclusive `flock` on `<project>/.trio/lock`, re-reads the board, changes it, writes a temp file and renames it.

```json
{"name": "Tallis", "mascot": "morel", "plan": "PLAN.md",
 "roles": {"planner": {"pane": "%1", "model": "claude-fable-5-2", "label": "Fable 5.2", "version": "v1", "color": "steel"},
           "opus":    {"pane": "%2", "model": "claude-opus-5-5",  "label": "Opus 5.5",  "version": "v2", "color": "amber"},
           "sonnet":  {"pane": "%3", "model": "claude-sonnet-5-5","label": "Sonnet 5.5","version": "v3", "color": "cherry"}},
 "tasks": [{"id": "T1", "owner": "opus", "title": "...", "detail": "...", "files": ["a"], "status": "todo", "changed": [], "summary": "", "review": ""}],
 "log": [{"t": "2026-11-13T10:00:00", "who": "opus", "task": "T1", "text": "...", "files": ["a"]}]}
```

Task status: `todo` -> `review` (a sonnet task that is finished) -> `done`. Opus and planner tasks go straight from `todo` to `done`.

Who am I: the role whose `pane` equals `$TMUX_PANE`. `$TRIO_ROLE` overrides it (used by tests). Unknown caller: writing commands exit 2 with a clear message; `show` still works.

Commands:

- `agent-trio start [dir] [--name NAME] [--mascot M]`
  Run by the planner in its own pane. Default dir is the current directory, name `Tallis`, mascot `morel`. Creates `.trio/board.json` if missing, with planner pane = `$TMUX_PANE`. Creates `PLAN.md` from a short template if missing. For `opus` and `sonnet`: if the role has a pane that is still alive (`tmux display-message -p -t <pane> '#{pane_id}'` succeeds), keep it. Otherwise write the role brief to `.trio/brief-<role>.md` and run
  `agent-spawn claude <dir> --model <model> --extend --context-file <brief>`,
  read the new pane id from the output line `     peer: <session> = %N ...`, and store it.
  Pins: a Claude chat can only pin itself (the `pinned-buddy-pin` command is for Codex chats and fails in a Claude chat). So `start` runs no pin command. Each worker's brief carries its pin values and tells it to set them with its pin tool, and `start` prints one line for the planner: `pin yourself: name <NAME>, version "<version> [<label>]", mascot <mascot>, color <color>, subline "<role line>"`.
  Role lines: `plans and hands out tasks`, `hard parts and review`, `bulk parts`. Running `start` twice changes nothing that already exists. Prints one line per role: role, pane, model.
- `agent-trio task <opus|sonnet|planner> "<title>" --files a,b [--detail "<text>"]`
  Planner only. Adds the next `T<n>`. Refuses (exit 2, names the clashing task) when any file is also listed by another task that is not `done` and has a different owner, unless `--force`. `--files` is required. Then sends the owner the message `T<n> is yours: <title>. Run: agent-trio show T<n>`.
- `agent-trio show [T<n>]`
  With an id: that task in full (owner, status, files, detail, summary, review) and the plan path. Without: plan path, one line per task (`T1  opus    done    title`), then the last 15 log lines.
- `agent-trio done T<n> "<summary>" [--files a,b]`
  Task owner only. `changed` = `--files` when given, else the task's `files`. A sonnet task becomes `review` and opus gets `Review T<n> (sonnet): <title>. Run: agent-trio show T<n>`. Any other task becomes `done`. Adds a log line. The planner gets `T<n> <status> by <role>: <summary>`.
- `agent-trio review T<n> pass|fixed "<notes>" [--files a,b]`
  Opus or the planner, task must be in `review`. Sets `done`, stores the notes in `review`, adds `--files` to `changed`, adds a log line, tells the planner `T<n> reviewed (<pass|fixed>): <notes>`. `fixed` means opus already improved the code itself.
- `agent-trio log "<text>" [--files a,b] [--task T<n>]`
  Any role. Adds a log line. Sends nothing.
- `agent-trio stop`
  Planner only. Runs `agent-close <pane>` for the opus and sonnet panes that are alive and clears their `pane`. The board stays.

Sending a message to a pane: `tmux-bridge read <pane>` (output discarded), then `tmux-bridge message <pane> "<text>"`. A send that fails prints a warning to stderr and does not fail the command, because the board is already written. Never send to your own pane.

Dry mode: with `AGENT_TRIO_DRY=1`, nothing external runs (`agent-spawn`, `tmux`, `tmux-bridge`, `agent-close`). Each skipped call prints `DRY: <command line>` to stdout. A spawn in dry mode gets the fake pane ids `%9002` (opus) and `%9003` (sonnet), a missing `$TMUX_PANE` becomes `%9001`, and every pane counts as alive.

Exit codes: 0 ok, 2 wrong use or not allowed, 1 anything else. Errors are one line on stderr starting with `agent-trio:`.

Role brief template (inside the script; `{...}` filled in). Keep this wording:

```
You are {name} {version} [{label}], the {role} builder in an agent trio. Planner: pane {planner_pane}.
First, pin yourself with your pin tool, exactly: name {name}, version "{version} [{label}]", mascot {mascot}, color {color}, subline "{role_line}". Do not pick another name.
Rules:
1. Wait for a task message. Read it with: agent-trio show T<n>. Read the plan file it names once.
2. Touch only the files listed in your task. If you need another file, ask the planner in one line.
3. Never read another agent's pane or transcript. `agent-trio show` is how you see what the others changed.
4. When finished and tested: agent-trio done T<n> "<one line: what changed and how you checked it>".
5. The planner reports to Erik. You do not. End every reply with the line: VOICE: -
{role_extra}
```

`role_extra` for opus: `6. On a review message, read the changed files (not the other agent's chat), fix what is wrong yourself, then: agent-trio review T<n> pass|fixed "<notes>".` For sonnet it is empty.

## Spec: `tests/test-agent-trio.sh` (T2)

Bash, runs `bin/agent-trio` with `AGENT_TRIO_DRY=1` in a `mktemp -d` project, switching roles with `TRIO_ROLE`. Prints `ok <n> <name>` or `FAIL <n> <name>` per check and exits non-zero on any failure. It can be written from this spec before T1 is finished. Cover at least: start creates the board and PLAN.md, prints two DRY spawn lines and one `pin yourself:` line, and writes `.trio/brief-opus.md` and `.trio/brief-sonnet.md` holding the pin values; start twice does not spawn again; task without `--files` exits 2; task by a non-planner exits 2; file clash exits 2 and `--force` passes; sonnet `done` gives `review` and a DRY message to the opus pane; `done` by the wrong role exits 2; `review` by sonnet exits 2; opus `review ... fixed` gives `done` with notes stored; opus task `done` goes straight to `done`; `log` adds a line and `show` prints it; `show T1` prints the detail; 20 parallel `log` calls leave valid JSON with 20 new lines; `stop` prints two DRY agent-close lines.

## Spec: `skill/agent-trio/SKILL.md` (T3)

Read `/home/demch/agent-editor/tools/skills/skill-structure/SKILL.md` first and follow it (frontmatter `name: agent-trio` and a `description` that says when to use it; small body). Content: what the trio is and why no pane ever switches model (the prompt cache is per model, so a switch makes the next turn re-read the whole chat uncached); the planner's steps (write PLAN.md, `agent-trio start`, one `agent-trio task` per piece with its files, hard pieces to opus and bulk pieces to sonnet, wait for the done messages without polling, check the result, `agent-trio stop`); what makes a good task (complete on its own, names its files, says how to check it); the worker rules from the brief; the command list. Under 120 lines. Plain language, no emoji.

## Change log

Until `agent-trio` exists, add a line here when you finish: `- <who> T<n>: <files> - <what changed>`.

- v3 Sonnet T2: tests/test-agent-trio.sh - 50 dry-mode checks written from the spec (pin-yourself version); not yet run, bin/agent-trio did not exist
- v3 Sonnet T3: skill/agent-trio/SKILL.md - 71 lines, check_skill.py PASS
- v2 Opus T1: bin/agent-trio - written to spec (start/task/show/done/review/log/stop, flock board, dry mode, no pin command); all spec checks pass in dry mode
- v2 Opus T4: tests/test-agent-trio.sh, bin/agent-trio - fixed: test hard-coded T4 for the bulk task (refused tasks get no id, it is T3), now reads the id from output; script stored "verdict: notes" in review, now notes only per spec; SKILL.md accurate, unchanged; 46/46 pass
- v3 Sonnet T2: tests/test-agent-trio.sh, skill/agent-trio/SKILL.md - 5 planner re-claim checks added, absolute test path and takeover line in skill; 50/51 pass, "dead planner pane is re-claimed" fails until AGENT_TRIO_DEAD exists in bin/agent-trio; check_skill PASS (path WARN is intended)
- v3 Sonnet T5: bin/trio-watch-report - W3 report (B1/B2/B3, per day, extras, --json/--html/--days), checked on fixture events and board
- v3 Sonnet T6: tests/test-trio-watch.sh, skill/agent-trio/SKILL.md - 35 sandbox checks (13 pass: report and no-data; 22 need bin/trio-watch), skill has idea command and The watch section, 78 lines, check_skill PASS
- v2 Opus W1 (T3): bin/agent-trio - one event per command (not show) to the event log under flock, sends/spawns/rc/ms/err; `agent-trio idea [--big]`; tests 51/51
- v2 Opus W2 (T4): bin/trio-watch - install/uninstall/check/dispatch/resolve/status/ticket, D1-D10, routing, snapshot restore, cap, expiry; TRIO_WATCH_SKILL_DEST overrides the skill copy target; test-trio-watch.sh 35/35
- v2 Opus review T5 pass, T6 pass (no edits to their files)
- v3 Sonnet T8: tests/test-trio-watch.sh - 15 guard checks (busy board, old/all-done board, BUSY=0, fixer changed nothing, stale needs-erik); suite 49/49 against current bin/trio-watch
- v2 Opus W5 (T7): bin/trio-watch - busy guard (skip D1/D2/D7 and dispatch while the target board has an open task with a log entry under 2h old; TRIO_WATCH_BUSY=0 turns it off), no-change rule for event-based tickets, D5/D6 open as needs-erik with one planner message; suites 51/51 and 49/49
- v2 Opus review T8 pass
- v2 Opus W7 (T9): bin/trio-watch, tests/test-trio-watch.sh - tests: tickets verify against the first snapshot's test-agent-trio.sh with the fixed bin/ (note "test was changed instead of the code"); fixer prompt names PLAN.md/WATCH-PLAN.md and says fix the code not the test; failed notes now lead with the verdict; suite fake fixes use a seeded code bug; suites 53/53 and 51/51
- v2 Opus W8 (T10): bin/trio-watch, tests/test-trio-watch.sh - with no TMUX_PANE (cron) a live pane gets the ticket through agent-spawn composer (must be empty) + tmux send-keys -l "[trio-watch] ..." + a separate Enter; headless claude runs with stdin /dev/null, note from stdout only, stderr kept in the runs file; 7 suite checks; suites 60/60 and 53/53
- v3 Sonnet K2: bin/agent-trio, tests/test-agent-trio.sh, skill/agent-trio/SKILL.md - task --plan <file> stores a per-task spec file, show T<n> prints it; 4 new checks, 57/57 and 60/60 pass
- v3 Sonnet T12: bin/trio-bench, tests/test-trio-bench.sh - runner (single and trio arms, scoring, gain numbers, show), 29 dry-mode checks pass; TRIO_BENCH_ROOT env added so tests use a sandbox
- v3 Sonnet T13: bench/tasks/{ledger,logparse,scheduler,converters} - TASK.md, start/, hidden/test.sh and hidden/reference each; reference scores 21/21, 22/22, 27/27, 27/27; empty start 0/21, 2/22, 0/27, 1/27
- v3 Sonnet T14: bin/trio-watch-report, skill/agent-trio/SKILL.md - section "Trio against one agent" (round table, quality and cost charts, latest-round tasks, trend, overlap note, limits; text and --json too), skill lines for trio-bench, visible fixers and worker rule 6; checked on fixture rounds incl. a dry round skipped, screenshot read
- v3 Sonnet T16: tests/test-trio-bench.sh, bin/trio-watch-report - 21 report-section checks on fixture rounds in a sandbox root (gain numbers, trend unknown/rising/falling, overlap note, dry and incomplete rounds skipped, html); load_bench now skips complete=false rounds; 50/50
- v2 Opus X1 (T11): bin/trio-watch, bin/agent-trio, tests/test-trio-watch.sh - class routing (fable/opus/sonnet, ladder up, ticket --class), visible fixer sessions via agent-spawn --fresh (brief per spec, no tab -> close + headless, 60 min timeout -> close + headless), pane message grants edits (K3), CHANGELOG line on fixed, tidy C1-C5, D11 size, C6 cap in agent-trio (2 MB -> 8000 lines) and trimmed-log handling; brief rule 2 line; suites 91/91 and 57/57
- v2 Opus X5 (T15): bin/trio-watch, tests/test-trio-watch.sh - day-10 question: expiry -> state asking + Fable question session (retries until a tab opens), no dispatch while asking, extend --to-days, 3 days no answer -> uninstall (state stopped), hidden bench-due, third cron line (bench-due && trio-bench run); status shows state; suite 112/112
- v2 Opus review T14 pass (no edits)
- v3 Sonnet T17: bin/trio-bench, tests/test-trio-bench.sh, bin/trio-watch-report - LEAN flags on every arm except single, thin trio (tasks.json {interfaces,tasks}, no PLAN.md, Opus review last, no check step), arms solo-sonnet and solo-opus, default 4 arms with rotating order; report shows all arms (table, charts); 72/72
- v3 Sonnet T18: bench/tasks/{billing,tinykv} - two large multi-file tasks (5 modules each, cross-file rules), 70 and 69 hidden checks, references prove 70/70 and 69/69, empty start 1/70 and 2/69; a rounding mutant and two tinykv mutants lose 3, 2 and 7 checks
- v2 Opus Y3 (T19): bin/trio-watch, tests/test-trio-watch.sh, browser-claude-bridge/scripts/agent-spawn (+agent-spawn-lean.json) - LEAN headless fixer (F1); agent-spawn --lean (plugin-dir pinned-buddy + settings file with peer-intro hook and auto-mode skip); watch sessions spawn --lean; one real lean pane: pin ok, brief ok, tmux-bridge ok, ~10k start-up tokens vs ~45k; suite 114/114
- v2 Opus Y4 (T20): bin/agent-trio, tests/test-agent-trio.sh - F5: owner's show T<n> prints the worker rules first; task to an idle owner sends /clear (only into an empty composer, waits up to 20 s) before the task message; AGENT_TRIO_NO_CLEAR=1 off; event field cleared; F6: start spawns builders --lean; suites 75/75 and 114/114
- v2 Opus T21 follow-up: SKILL.md 3 facts fixed after the planner closed it

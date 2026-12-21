# agent-trio operations: visible fixers, cleanup, efficiency experiment

Planner: Tallis v1 [Fable 5.2]. Project folder `$P` = `/mnt/c/Users/demch/OneDrive/Desktop/claude code/agent-trio/`.
Read `WATCH-PLAN.md` first for the watch as it is. This plan changes and extends it.

## Part V: fixers open as visible Tallis sessions

Erik wants to see a Tallis tab open when the watch found something, also when every chat is closed.

Routing by class (replaces the severity-only routing). First match wins:

| Class | Tickets | First fixer |
|---|---|---|
| `fable` | severity major; `idea:` and `manual:` fingerprints; `bench:` (benchmark under target); `size:` (see Part C); anything no other row matches | Tallis v1 [Fable 5.2] `claude-fable-5-2` |
| `opus` | runtime faults: `rc1:`, `send:`, `spawn:` | Tallis v2 [Opus 5.5] `claude-opus-5-5` |
| `sonnet` | `tests:` with 1-3 failing checks, `skill:`, `refusal:` | Tallis v3 [Sonnet 5.5] `claude-sonnet-5-5` |

After a failed attempt the next model up takes it: sonnet -> opus -> fable -> `needs-erik`. `trio-watch ticket` gets an optional `--class fable|opus|sonnet`.

An attempt now tries three ways in this order:
1. Live pane for that role on the target board: message it (as today).
2. Open a session: write a brief to `<home>/briefs/<id>-<n>.md` and run `agent-spawn claude <target> --model <model> --fresh --context-file <brief>`. agent-spawn prints `[ok] ... tab open` on success and exits 3 with `[warn]` when no editor tab opened. Record the pane in the attempt (`via: "session"`, `pane`). The ticket is `assigned`; the session finishes with `trio-watch resolve`. No resolve after 60 minutes: close that session (`agent-close <pane>`) and go to step 3 on the same model.
3. Headless `claude -p` (as today), used when step 2 gave no tab (editor closed) or timed out.

Session brief (keep the wording, fill the braces):

```
You are {name} {version} [{label}], opened by trio-watch to fix one ticket. No planner is waiting for you.
First, pin yourself with your pin tool, exactly: name {name}, version "{version} [{label}]", mascot {mascot}, color {color}, subline "fixing {id}: {short title}".
Ticket {id} ({severity} {kind}): {title}
Evidence: {evidence}
Ticket file: {path}
Rules:
1. This ticket is your permission to edit {target}/bin, {target}/tests, {target}/skill and {target}/CHANGELOG.md. Touch nothing else: no cron, no settings, no other project.
2. A failing test states the intended behaviour: fix the code. Change a test only when PLAN.md, WATCH-PLAN.md or OPS-PLAN.md in the target shows the test is wrong, and say so.
3. For an improvement, add or change a test that covers it. Keep the change small.
4. Run bash tests/test-agent-trio.sh and bash tests/test-trio-watch.sh.
5. Finish with: trio-watch resolve {id} "<one line: what you changed>". If it prints failed, fix and resolve again (at most 3 times).
6. Then tell Erik in two lines what was wrong and what you changed. End with a VOICE line saying the same in one sentence.
```

Name, mascot and the version, label and color of each model come from the target board when it exists, else Tallis, morel, v1 steel / v2 amber / v3 cherry.

The pane message of step 1 ends with: `This ticket is your permission to edit bin/, tests/ and skill/ there.` (this closes ticket K3; also add the matching line to BRIEF rule 2 in `bin/agent-trio` and to the skill's worker rules: `A trio-watch ticket sent to you counts as a task for the target's bin/, tests/ and skill/.`).

`resolve` on a `fixed` result appends one line to `<target>/CHANGELOG.md`: `- <date> <id> (<kind>, <model>, <via>): <note>`. The headless path does the same.

## Part C: cleanup and upkeep

`trio-watch tidy`, run at the end of every check and usable alone. Each rule prints what it removed to `watch.log` only when it removed something.

| Code | What | Rule |
|---|---|---|
| C1 | fixer sessions the watch opened (`via: "session"`) | closed with `agent-close <pane>` 2 hours after their attempt ended; at most 3 open at once (oldest ended one closes first); a session whose attempt is still running is never closed before the 60-minute timeout |
| C2 | `snapshots/<id>-<n>/` | on attempt end, packed to `snapshots/<id>-<n>.tar.gz` and the folder removed; archives deleted after 30 days |
| C3 | `runs/*.txt`, `briefs/*.md` | deleted after 30 days |
| C4 | `watch.log` | trimmed to its last 2000 lines past 512 KB |
| C5 | tickets | `fixed` or `needs-erik` tickets older than 30 days move as one line each into `tickets-archive.jsonl`; their files are removed |
| C6 | event log | handled in `bin/agent-trio`: past 2 MB, trimmed to its last 8000 lines under the same lock; `seen.json` copes with a shorter log (already does: count above length resets to 0, change that to "treat only lines newer than last_check as new") |
| C7 | bench work folders | see Part E: removed after each run, results kept |

New detector D11 (improvement, class fable, fingerprint `size:<file>`): a file in `bin/` is more than 25% longer than its line count stored in `seen.json` (`sizes`, set on the first check and after each `size:` ticket is fixed). Title: `<file> grew from <a> to <b> lines: simplify without changing behaviour`. This keeps unattended fixes from bloating the code.

After expiry the watch still removes its cron lines and writes the final report. State is small and stops growing then, except the event log, which C6 caps without cron.

## Part E: controlled experiment, trio against one agent

Question: for the same task, does plan-with-Fable / build-with-Opus-and-Sonnet / review-by-Opus give better work per unit of cost than one Fable agent doing everything, and is that gain rising or falling over time?

`bin/trio-bench` (Python 3, standard library):

- `trio-bench run [--tasks a,b] [--arms single,trio] [--round <name>]`: for each task and arm, a fresh work folder under `<home>/bench-work/<round>/<task>-<arm>/` with a copy of the task's `start/`. Arm order alternates per task (task 1 single first, task 2 trio first, ...). Writes `$P/bench/results/<round>.json`. Default round name is today's date; a second round on the same day gets `-2`.
- `trio-bench show`: the rounds as a text table.
- Every model call is `claude -p --model <model> --permission-mode auto --no-session-persistence --output-format json "<prompt>"` with stdin from `/dev/null`, cwd = the work folder, a 20-minute timeout, and a clean environment (no TRIO_* or AGENT_TRIO_* variables, no TMUX_PANE). From the JSON keep `total_cost_usd`, `duration_ms`, `num_turns` and `modelUsage` (per model: inputTokens, outputTokens, cacheReadInputTokens, cacheCreationInputTokens).
- Arm `single`: one call on `claude-fable-5-2`: "Do the task in TASK.md in this folder. Work only in this folder. Stop when it is done and checked."
- Arm `trio` (same roles and information flow as agent-trio, without panes):
  1. Planner, `claude-fable-5-2`: "Read TASK.md. Write PLAN.md (the full spec a builder needs) and tasks.json: a list of {id, owner: opus|sonnet, title, files, detail}. Hard pieces to opus, bulk pieces to sonnet, no file in two tasks. Write no other file."
  2. Builders: one call per task on the owner's model: "Read PLAN.md. Do only this task: <task json>. Touch only its files." Opus tasks and sonnet tasks run at the same time (two worker threads, one per owner; each owner's tasks in order).
  3. Review, `claude-opus-5-5`, only when there were sonnet tasks: "Read PLAN.md. Review these files written by another builder: <files>. Fix what is wrong yourself. Do not rewrite what works."
  4. Planner check, `claude-fable-5-2`: "Read TASK.md and PLAN.md. Check the result in this folder against TASK.md, run what can be run, and fix what is still missing."
  Wall time of the arm = planner + max(opus builder total, sonnet builder total) + review + check. A missing or invalid tasks.json: the arm scores 0 quality with `error` set, cost still counted.
- Scoring: after the arm ends, copy the task's `hidden/` next to the work folder (never inside it before or during the run) and run `bash hidden/test.sh <work folder>`, which prints `SCORE <passed>/<total>` as its last line. Quality = passed/total. Timeout 5 minutes; no SCORE line = 0.
- Result per run: task, arm, quality, passed, total, cost_usd, wall_s, tokens per model, calls, error. Per round: for each arm the mean quality, total cost, total wall time; then `gain`: `quality_points` = trio mean quality - single mean quality (in percentage points), `cost_ratio` = trio cost / single cost, `time_ratio`, and `value_ratio` = (trio quality / trio cost) / (single quality / single cost). Null when a divisor is 0.
- Dry mode `TRIO_BENCH_DRY=1`: no claude call; each prints `DRY: ...` and `$TRIO_BENCH_FAKE` (a shell command, run in the work folder with `ARM` and `STEP` in its environment) stands in for the model; a fixed fake usage record is used.
- Work folders are deleted after scoring unless `--keep` (C7).

Tasks: `$P/bench/tasks/<name>/` with `TASK.md` (requirements a user would give, including the exact file names and interfaces to produce, with no hint about tests), `start/` (starter files, may be empty), `hidden/test.sh` (acceptance tests the agents never see, 10-20 checks, standard tools and Python 3 standard library only, deterministic, no network). Four tasks, each sized for 5 to 10 minutes of agent work:

| Name | Shape | Content |
|---|---|---|
| `ledger` | hard core plus bulk | a small Python library with one tricky algorithm (interval or money rounding logic) plus a CLI, input validation and help text |
| `logparse` | hard core plus bulk | a log parser with a tricky multi-line and timezone rule plus five plain report commands |
| `scheduler` | mostly hard | a dependency-ordering scheduler with cycle detection and stable ordering |
| `converters` | mostly bulk | eight small, independent format converters with a shared CLI |

Each hidden test file must first be proven against a reference solution written by the task author and kept in `hidden/reference/` (the reference scores full marks; the empty `start/` scores under 20%).

Schedule: `trio-watch install` adds a third tagged cron line, `30 3 */3 * *`, running `trio-bench run` (log to `<home>/bench.log`), so it ends with the watch. The planner starts round 1 by hand.

Report: `trio-watch-report` gets a section "Trio against one agent": per round the four gain numbers with n, a line per round for quality (both arms) and cost (both arms), and the per-task table of the latest round. With fewer than 3 rounds it says the trend is not known yet. When the two arms' quality ranges overlap in a round it says "no clear difference this round".

Known limits, to be printed under the section: the trio arm is a headless stand-in for the three panes; 4 tasks per round is a small sample, so one round is an indication and the trend needs several rounds; every headless call carries about 47,000 tokens of fixed start-up context, which the trio pays once per call.

## Tasks

| Id | Owner | Files | What |
|---|---|---|---|
| X1 | opus | `bin/trio-watch`, `bin/agent-trio`, `tests/test-trio-watch.sh` | Part V and Part C, with suite checks |
| X2 | sonnet | `bin/trio-bench`, `tests/test-trio-bench.sh` | Part E runner, with a dry-mode suite |
| X3 | sonnet | `bench/tasks/**` | the four tasks with hidden tests and references |
| X4 | sonnet | `bin/trio-watch-report`, `skill/agent-trio/SKILL.md` | report section, skill lines for `trio-bench`, visible fixers and the worker rule from Part V |

X1's change to `tests/test-agent-trio.sh` is not needed: if a brief text check there must change, opus asks the planner.

## Part D: day 10 question (Erik, 2026-11-13)

The watch stays at 10 days. At expiry it does not remove itself at once. It asks Erik.

- First check past `expires`: write the final report, set `config.state = "asking"` and `config.asked = <now>`, and open the question session: `agent-spawn claude <target> --model claude-fable-5-2 --fresh --context-file <home>/briefs/day10.md`. No tab (`[warn]`, exit 3): close that session with `agent-close`, leave `config.question_pane` empty, and try again on the next check until a tab opens.
- While `asking`: checks still run detectors and open tickets, but nothing is dispatched (`watch.log` says `asking Erik`). The `trio-bench` cron line does nothing in this state (trio-watch gets a hidden command `bench-due` that exits 0 only in state running; the cron line becomes `trio-watch bench-due && trio-bench run`).
- `trio-watch extend [--to-days 30]`: `expires = started + to-days`, state back to `running`, question fields cleared. Prints the new expiry.
- `trio-watch uninstall` clears the state and removes the cron lines (as today).
- No answer 3 days after `asked`: uninstall, log `no answer in 3 days, stopped`.
- `status` shows the state.

Question session brief (keep the wording, fill the braces):

```
You are {name} v1 [Fable 5.2], opened by trio-watch because the 10-day watch on agent-trio has reached its end.
First, pin yourself with your pin tool: name {name}, version "v1 [Fable 5.2]", mascot {mascot}, color steel, subline "watch day 10: extend or stop?",
note "The 10-day watch is over. Extend it to 30 days or stop it now?", note_status "waiting on you", note_id "day10",
note_buttons [{"label": "Extend to 30 days", "run": "trio-watch extend --to-days 30"}, {"label": "Stop now", "run": "trio-watch uninstall"}].
Then run: trio-watch status, and trio-watch-report (text). Tell Erik in at most six lines: the three benchmarks, tickets opened and fixed, the latest trio-against-one-agent result, and the report page path {report}.
Ask him: extend the watch to 30 days, or stop it now? Do nothing else until he answers.
When he answers, run trio-watch extend --to-days 30 or trio-watch uninstall, confirm with trio-watch status, and set the note's status to "done" (same note_id).
End with a VOICE line that asks the question in one sentence.
```

## Part F: efficiency (Erik, 2026-11-13)

Measured on round 1 (list prices: Fable $8 in / $40 out, Opus $4 / $20, Sonnet $2 / $10 per million tokens; cache write 2x input, cache read 0.025x Fable, 0.05x Opus and Sonnet):

- A fresh agent call loads about 45,000 tokens before it reads the task (system prompt, tool list, MCP servers, skills, global instructions). Writing that to the cache is 70% of a trio run's cost and 76% of a single run's. The trio makes 5 or 6 calls, so it pays this 5 or 6 times.
- With `--strict-mcp-config --disable-slash-commands --tools "Bash,Read,Edit,Write,Grep,Glob" --setting-sources project` the same call loads 7,100 tokens (measured, Sonnet). This is the LEAN profile. It needs `--permission-mode auto` given explicitly, and it has no user hooks, no global instructions, no MCP and no skills.
- In the trio arm Fable wrote 3 times the output tokens a single Fable agent needed for the whole task (15,500-19,000 against 5,000-6,400): the plan document and the final check.
- Live panes today: the builders' turns each re-read about 150,000-180,000 tokens of context by the afternoon, because one worker session did every task in a row. Cache reads were about 40% of each builder's cost.

Changes:

| Code | Change | Where |
|---|---|---|
| F1 | LEAN profile for every headless call | `bin/trio-bench` (all arms except `single`), `bin/trio-watch` headless fixer |
| F2 | Thin handoff in the bench trio arm: the planner writes only `tasks.json` (each `detail` is complete on its own and points at the TASK.md sections it covers; shared interfaces go in a top-level `"interfaces"` text field; so the file becomes `{"interfaces": "...", "tasks": [...]}`); no PLAN.md. Builders get TASK.md, the interfaces text and their task. The Fable check step is dropped: the Opus review becomes the final step and covers all files against TASK.md ("fix what is wrong or missing, run what can be run"), also when there are no sonnet tasks | `bin/trio-bench` |
| F3 | Two more arms, both one LEAN call: `solo-sonnet` and `solo-opus` ("Do the task in TASK.md ..."), to show which tasks need no trio at all. Arms default: `single,trio,solo-sonnet,solo-opus`. The report shows all arms; the gain numbers stay trio against single | `bin/trio-bench`, `bin/trio-watch-report` |
| F4 | Two large tasks where one agent is likely to slip: several files, 40 or more hidden checks, cross-file rules, sized for 30-45 minutes of single-agent work | `bench/tasks/` |
| F5 | Stateless pane workers: `agent-trio show T<n>` run by the task's owner prints the worker rules (the BRIEF rules) above the task, and `agent-trio task` to an owner with no other open task first clears that worker's context: only when `agent-spawn composer <pane>` says `empty`, send `/clear` and Enter with plain tmux, wait until the composer is `empty` again (up to 20 s), then send the task message. Not empty: skip the clear, send the task as today. Env `AGENT_TRIO_NO_CLEAR=1` switches it off. The event gets `"cleared": true/false` | `bin/agent-trio` |
| F6 | LEAN pane workers: find out whether a pane agent started with the LEAN flags can still pin itself (pinned-buddy pin tool), get its brief (SessionStart peer-intro hook) and use `tmux-bridge`. If yes with a small addition (for example `--plugin-dir` or `--settings` with only those hooks), add `agent-spawn --lean` and use it in `agent-trio start` and the watch's visible sessions. If not, report what blocks it; do not ship a worker without its pin | `agent-spawn` (`/home/demch/agent-editor/tools/bridge/scripts/agent-spawn`), `bin/agent-trio`, `bin/trio-watch` |

Round 1 (`bench/results/2026-11-13.json`) stays as the baseline. After F1-F4 the planner runs round 2 and compares.

## Part G: find the most efficient setup (Erik, 2026-11-13)

Goal: the highest hidden-check score for the least compute. Fable plans. Optimize what is passed between agents, remove duplicate work, cache results, repeat until no setup beats the best one.

What the rounds so far show: every setup scores 100% on all six tasks, also the two large ones. So quality cannot separate them yet, and the cheapest setup wins by default (one lean Sonnet agent). Reason: each TASK.md is already a complete spec, which is the planner's product. A planner can only add value where the request leaves decisions open.

### G1 `bin/trio-bench`: setups as data, per-step records, result cache

- Setups ("arms") come from `bench/arms.json`, not from code:
  ```json
  {"prompts": {"<name>": "<text with {task_json} {interfaces} {files} {notes_file}>"},
   "arms": {"<arm>": {"profile": "lean" | "full",
                      "steps": [{"id": "plan", "model": "claude-fable-5-2", "prompt": "<name>", "writes": "tasks" | "notes" | null},
                                {"id": "build", "model": "owner" | "<model id>", "prompt": "<name>", "each": "task" | null},
                                {"id": "review", "model": "claude-opus-5-5", "prompt": "<name>", "when": "always" | "sonnet-tasks"}]}}}
  ```
  A step with `each: "task"` runs once per entry of tasks.json, opus-owned and sonnet-owned tasks in two parallel threads (as now); `model: "owner"` picks the model from the task's owner. `writes: "tasks"` means the step must leave a valid tasks.json; `writes: "notes"` means it must leave NOTES.md. A missing product ends the arm with quality 0 and `error` set. Steps run in order; wall time adds up, parallel threads count as the longer one.
- Every run records `steps`: id, model, cost_usd, wall_s, turns, tokens (in, out, cache write, cache read).
- Cache: key = sha256 of (TASK.md, every file under start/ and hidden/, the arm's definition with its prompt texts, the profile flags). A finished run is stored in `bench/cache/<key>.json`. `run` reuses a cached run (marked `"cached": true`, costs nothing) unless `--fresh`. So a round only pays for setups or tasks that changed.
- `run` default: all arms in arms.json, all tasks. `--arms`, `--tasks` as now. Old result files stay readable.
- The task file given to agents is `TASK.md`, or `BRIEF.md` when the task has one (copied into the work folder as TASK.md).

### G2 `bench/arms.json`: the setups to compare

| Arm | Profile | Steps |
|---|---|---|
| `single` | full | Fable does everything (today's way of working; baseline) |
| `solo-fable` | lean | Fable does everything |
| `solo-opus` | lean | Opus does everything |
| `solo-sonnet` | lean | Sonnet does everything |
| `trio` | lean | Fable writes tasks.json (split, owners, interfaces) -> owners build in parallel -> Opus final review |
| `trio-noreview` | lean | same without the review |
| `notes-sonnet` | lean | Fable writes NOTES.md only (at most 60 lines: decisions the task leaves open, edge cases and failure cases to handle, interfaces; no code, nothing restated from the task) -> Sonnet builds everything from TASK.md + NOTES.md |
| `notes-sonnet-review` | lean | same -> Opus final review |
| `notes-opus` | lean | Fable writes NOTES.md -> Opus builds everything |

### G3 two brief-style tasks: `inventory` and `booking`

Each has `BRIEF.md` in place of TASK.md: what a user would type, 10-20 lines. It fixes only what a hidden test needs to call the result (file name, command names and argument order, exit status 0 for done and non-zero for refused, one machine-readable output such as `show --json` with its shape). It does not list the rules. The hidden checks (40 or more) test what a careful engineer would insist on without being told: invalid input refused with the state unchanged, impossible operations refused (more stock removed than there is, overlapping bookings), a refused operation leaves the data file byte-identical, a missing data file means empty, a corrupt data file is reported and not overwritten, boundary values, repeated runs give the same result. No check may depend on taste or on a choice the brief leaves open with two reasonable answers. `hidden/CHECKS.md` lists every check with one line of why any careful engineer would require it; the planner reviews that list. Reference proves full marks, and a second "naive" reference (happy path only) in `hidden/naive/` must score between 30% and 70%, which proves the checks measure care, not just function.

### G4 report: the frontier

Section "Which setup is most efficient": per arm over all tasks of the latest round: mean quality, total cost, total time, and the same for the brief-style tasks alone. The winner is the arm with the highest mean quality; ties (within 1 point) go to the lowest cost. A table of the steps of each multi-step arm with their share of that arm's cost (what each hand-off costs). Gain numbers stay `trio` against `single`, and a second line gives winner against `single`.

### Loop

The planner runs a full round, reads the step table, removes or changes the costliest step that does not raise quality, adds the changed setup as a new arm, and runs again (the cache makes that cheap). Stop when two rounds in a row produce no better winner. After each change to the live tools: all three suites, and B1-B3 on the report must still meet target. The winner's rules then go into the skill as the planner's default.

### Tasks

| Id | Owner | Files |
|---|---|---|
| G1 | opus | `bin/trio-bench`, `tests/test-trio-bench.sh` |
| G2 | sonnet | `bench/arms.json` (after G1's format above; write it now, test when G1 lands) |
| G3 | opus | `bench/tasks/inventory`, `bench/tasks/booking` (after G1) |
| G4 | sonnet | `bin/trio-watch-report`, `tests/test-trio-bench.sh` report checks only after G1 is done |

# trio-watch: a 10-day watch on agent-trio

Planner: Tallis v1 [Fable 5.2]. Project folder `$P` = `/mnt/c/Users/demch/OneDrive/Desktop/claude code/agent-trio/`.
Watch runs 2026-11-13 to 2026-11-23, then removes itself.

## What it does

1. Records every `agent-trio` command in one event log, across all projects.
2. Every 15 minutes (cron, no chat needed) checks agent-trio for bugs and for improvements, and files each new one as a ticket.
3. Hands each ticket to a fixer on the right model. Minor: Sonnet first, then Opus. Major: Fable. A live Tallis pane gets it as a message. With no live pane, a headless `claude -p` run does it, so it works with every chat closed.
4. Verifies every fix with the test suite and undoes a headless fix that breaks it.
5. Reports three benchmarks on one HTML page.

## The three benchmarks

| Code | Name | How it is measured | Target |
|---|---|---|---|
| B1 | Handoff reliability | steps that worked / all steps. A step is one agent-trio command (exit 2 = caller misuse, not counted), one message send, one spawn | >= 98% |
| B2 | Cycle time | median minutes from a task being added to it being `done` (review included), over finished tasks | <= 20 min |
| B3 | First-pass rate | sonnet tasks reviewed `pass` / all reviewed sonnet tasks | >= 70% |

Also shown, not benchmarks: tasks finished per day, projects using the trio, share of tasks done by sonnet, refusals (exit 2) per day, tickets opened and fixed.

## Shared formats (both builders rely on these)

Event log: `~/.local/state/agent-trio/events.jsonl`, or the path in `$AGENT_TRIO_EVENTS`. One JSON object per line:

```json
{"t": "2026-11-13T12:00:00", "project": "/abs/path", "role": "opus", "pane": "%1984", "cmd": "done",
 "task": "T3", "owner": "opus", "verdict": "", "rc": 0, "ms": 41, "err": "",
 "sends": [{"to": "planner", "ok": true}], "spawns": [{"role": "opus", "ok": true}]}
```

`role` is `""` when unknown. `err` is the one-line error text when rc is not 0. `task`, `owner`, `verdict` are `""` when the command has none. `show` is not logged. In dry mode nothing is logged unless `$AGENT_TRIO_EVENTS` is set.

Watch state: `~/.local/state/trio-watch/`, or `$TRIO_WATCH_HOME`. Holds `config.json` (`{"started": iso, "expires": iso, "target": "<$P>"}`), `tickets/<id>.json`, `snapshots/`, `runs/` (fixer output), `watch.log`, `seen.json`.
Watched code: `$TRIO_WATCH_TARGET` or `config.target`, default `$P`. Tests and the end-to-end trial point both variables at a sandbox copy.

Ticket:

```json
{"id": "K7", "kind": "bug", "severity": "minor", "fingerprint": "tests:review fixed gives done",
 "title": "...", "evidence": "...", "status": "open", "created": iso, "project": "/abs/path or ''",
 "attempts": [{"model": "claude-sonnet-5-5", "via": "headless", "started": iso, "ended": iso, "result": "fixed", "note": "..."}]}
```

`kind`: bug | improvement. `status`: open -> assigned -> fixed | failed -> (next attempt) ... -> needs-erik. Ids are `K<n>`.

## Task W1 (opus): event log and `idea` in `bin/agent-trio`

- Write one event per command (not `show`) in a `finally` path: rc, duration, error text, every send and spawn with its result. Appending takes a flock on the log file. A logging failure never changes the command's result.
- New command `agent-trio idea "<text>" [--big]`: any caller, a board is not required. Writes an event with `cmd: "idea"` and the text in an extra field `"text"` (only `idea` events have it). `--big` sets `"verdict": "big"`. Prints `idea recorded`. This is how any agent in any project reports an improvement to agent-trio.
- Check: existing tests pass; with `AGENT_TRIO_EVENTS` set in dry mode each command adds exactly one valid line.

## Task W2 (opus): `bin/trio-watch`

One Python 3 file, standard library only. Commands:

- `trio-watch install [--days 10]`: writes config (expires = now + days), adds two cron lines tagged `# trio-watch` (existing ones are replaced, other cron lines untouched): `*/15 * * * *` running `flock -n <home>/cron.lock trio-watch check >> <home>/watch.log 2>&1` with `PATH=$HOME/.local/bin:$HOME/.smux/bin:/usr/local/bin:/usr/bin:/bin`. Prints the expiry date.
- `trio-watch uninstall`: removes the tagged cron lines. State stays.
- `trio-watch check`: if past `expires`: write the final report, uninstall, exit. Otherwise run the detectors, open tickets for new findings (a fingerprint with a ticket that is not `fixed` is not opened again; a `fixed` one reopens as a new ticket), run `dispatch`, then `trio-watch-report --html <target>/report/trio-watch.html`. One line per run in `watch.log`.
- `trio-watch dispatch`: picks the oldest ticket that is `open` or `failed` and starts one attempt. One attempt at a time (lock). At most 6 attempts per calendar day; past that tickets wait.
- `trio-watch resolve <id> "<note>"`: for a fixer in a live pane. Runs verification, sets `fixed` or `failed`.
- `trio-watch status`: config, cron present or not, tickets by status, last check time.
- `trio-watch ticket <bug|improvement> <minor|major> "<title>" --evidence "<text>"`: file one by hand.

Detectors (each returns findings: kind, severity, fingerprint, title, evidence):

| Code | Detects | Severity |
|---|---|---|
| D1 | `tests/test-agent-trio.sh` fails. One finding per failing check name | minor for 1-3 failing checks, major for more or when the script cannot run |
| D2 | `python3 -m py_compile` fails on `bin/agent-trio` or `bin/trio-watch`, or `agent-spawn --help` lacks `--model` | major |
| D3 | events since the last check with rc 1. Fingerprint = cmd + error text with digits and paths removed | minor, major when the same fingerprint occurs 3+ times |
| D4 | a send or spawn with `ok: false` since the last check | minor, major for spawn |
| D5 | a board named by any event in the last 10 days is not valid JSON | major |
| D6 | a task `todo` or `review` for over 2 hours whose owner pane (reviewer pane for `review`) is dead | minor |
| D7 | `check_skill.py` fails on `skill/agent-trio` | minor |
| D8 | improvement: the same exit-2 error text 5+ times in 24 hours | minor |
| D9 | improvement: an `idea` event | minor, major with `--big` |
| D10 | improvement: a benchmark below target in two reports on different days (`trio-watch-report --json`) | minor |

`seen.json` holds the event-log line count already handled, so each event is judged once.

Routing: minor -> `claude-sonnet-5-5`, then `claude-opus-5-5`, then `claude-fable-5-2`. Major -> `claude-fable-5-2`. After the last model fails: `needs-erik`, and a one-line message to the planner pane if one is alive.

An attempt:
1. Snapshot `bin/`, `tests/`, `skill/` of the target to `snapshots/<id>-<n>/`.
2. Find the role pane for the model on the target's board (`.trio/board.json`: sonnet, opus, planner). If it is alive: status `assigned`, send it one line: `trio-watch ticket <id> (<severity> <kind>): <title>. Read <ticket path>, fix it in <target>, then run: trio-watch resolve <id> "<note>"`. An `assigned` ticket with no resolve after 60 minutes gets a headless attempt on the same model.
3. Otherwise headless, in the target directory: `timeout 1500 claude -p --model <model> --permission-mode auto --no-session-persistence "<fixer prompt>"`, output saved to `runs/<id>-<n>.txt`. Then verify.
4. Verification: D1, D2, D7 all clean, and for a bug the ticket's own detector no longer reports its fingerprint. Pass: `fixed`; if `skill/agent-trio` differs from `~/agent-editor/tools/skills/agent-trio`, copy it over. Fail on a headless attempt: restore the snapshot, status `failed`. Fail from `resolve`: status `failed`, nothing restored.

Fixer prompt (keep the limits): the ticket text and path; "Fix only this. Edit only files under <target>/bin, <target>/tests, <target>/skill. Do not touch cron, other projects or any settings file. Run bash tests/test-agent-trio.sh and bash tests/test-trio-watch.sh before you finish. For an improvement, add or change a test that covers it. End with one line saying what you changed."

Dry mode `TRIO_WATCH_DRY=1`: no cron change, no message, no `claude` run; each prints `DRY: <command line>`. A dry headless attempt reads its outcome from `$TRIO_WATCH_FAKE_FIX`: a shell command run in the target in place of claude (tests use it to apply or not apply a fix).

Exit codes and error style as in agent-trio.

## Task W3 (sonnet): `bin/trio-watch-report`

Python 3, standard library only. `trio-watch-report [--json] [--html <path>] [--days N]`. Reads the event log, every board named in it, and the tickets. Computes B1, B2, B3 overall and per day, plus the extra numbers above. `--json` prints `{"b1": {"value": 0.99, "target": 0.98, "n": 120, "ok": true}, "b2": {...}, "b3": {...}, "per_day": [...], "extras": {...}}` with `value: null` when there is no data. Without flags prints a short text table. `--html` writes one self-contained page. Read `/home/demch/agent-editor/tools/skills/html-file/SKILL.md` first and follow its design rules: three benchmark tiles with value, target and a per-day line, then the ticket list (id, kind, severity, status, model that fixed it), then the extras. B2 uses board log entries: the `added for` line and the `done:` or `reviewed (` line of the same task.

## Task W4 (sonnet): `tests/test-trio-watch.sh` and the skill

- Tests in the style of `tests/test-agent-trio.sh`, all in a sandbox (`TRIO_WATCH_HOME`, `TRIO_WATCH_TARGET` = a copy of `$P` made with `cp -r bin tests skill`, `AGENT_TRIO_EVENTS`, `TRIO_WATCH_DRY=1`). Cover: install prints an expiry 10 days out and one DRY cron line; check on a clean copy opens no ticket; a broken test in the copy opens a minor ticket and a second check does not duplicate it; a syntax error in the copy's `bin/agent-trio` opens a major ticket routed to fable; an rc-1 event opens a ticket and three of them make it major; an `idea` event opens an improvement ticket; a fake fix that repairs the copy ends `fixed`; a fake fix that does nothing ends `failed`, the snapshot is restored and the next attempt uses opus; the daily cap of 6 holds; a check past `expires` prints a DRY uninstall; the report gives B1, B2, B3 from a fixture and `null` with no data.
- `skill/agent-trio/SKILL.md`: add `agent-trio idea` to the commands, one short section "The watch" (what it checks, where the report is, `trio-watch status`), and one line telling any agent that notices an improvement to agent-trio to run `agent-trio idea "<text>"`. Stay under 120 lines, keep `check_skill.py` passing.

## Order

W1 and W3 start together. W2 follows W1 (same builder). W4 follows W3. Opus reviews W3 and W4 through the board. The planner then reads everything, runs both test suites, runs one real end-to-end trial in a sandbox (a seeded bug, a real headless Sonnet fixer), and only then installs the cron.

## Acceptance checks

| Code | Check | How it is verified |
|---|---|---|
| A1 | both test suites pass | planner runs them |
| A2 | a seeded bug is found, fixed by a headless run and verified, with no chat involved | sandbox trial started from `env -i` like cron |
| A3 | a fix that fails is undone | test in the suite, plus reading the snapshot code |
| A4 | cron lines present, tagged, and gone after expiry | `crontab -l`, and a check run with a past expiry in the sandbox |
| A5 | the report page shows B1, B2, B3 from real events of this build | planner opens the page |
| A6 | nothing outside `$P/bin`, `$P/tests`, `$P/skill`, the state folders and the installed skill is written by a fixer | fixer prompt, and the trial's file list |

## Notes on the trio from this build

The planner writes here what went wrong or slow while using agent-trio for this build. Each becomes a ticket.


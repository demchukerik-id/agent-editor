# Colony: plan

Lead: Guts v1 (Fable 5.2). Builders: Guts v2 (Opus 5.5, hard parts and review), Guts v3 (GPT-6.1-Sol, bulk parts).
Started 2026-11-14. Folder: `colony/` in the pinned-buddy repo (it shares the mascots, pins and the editor install with `agent-files/`).

## Goal

The approved mockup `docs/mockups/colony/colony-flow.html` becomes a real editor tab that shows the user's scheduled agents: what is getting ready, what is next, what is at work and on which step, what stopped and why, what is done. Behind it, a small system that starts each agent at its time and records what it did. Light, minimal, exact.

## What exists today (researched 2026-11-14)

- No scheduled-agent system exists. The crontab holds system jobs only (reaper, audit, trio-watch). So the tab needs a store, a runner and run records.
- Editor tabs are built-in extensions in `$EDITOR_EXT_DIR/local.<name>` (`~/.config/pc-link/editor.env`): `extension.js` opens a webview panel, an HTML page draws it, a Python script run through `wsl.exe` supplies data when the tab opens or is shown, never while idle. Reference: `local.agent-roster` (the Agents tab).
- Agents are started with `agent-spawn claude|codex <dir> --no-tab --lean --model M --context-file F`; `agent-spawn retab <session>` opens a tab for a running session.

## Architecture

Three parts, one direction of data: definitions -> runner -> events -> view.

1. **Store** (plain files, no daemon, no database)
   - Definition, one file per agent: `~/.config/colony/agents/<id>.json`.
   - Events, append-only, one file per day: `~/.local/state/colony/runs/<YYYY-MM-DD>.jsonl`. State is always derived by folding the events, never stored twice.
   - View snapshot: `<Windows profile>/.claude/colony/view.json`, rewritten (atomic) by the engine after every event of today. The tab reads this file directly, so showing today costs no `wsl.exe` call.
2. **Engine**: one Python file, standard library only, `colony/bin/colony`, linked to `~/.local/bin/colony`.
3. **Tab**: extension `local.colony` (`colony/extension/`): `extension.js`, `colony.html`, `package.json`.

Other options and why they lost: a long-running daemon (idle cost, one more thing to die); SQLite (nothing here needs a query, and JSONL is greppable and append-safe); systemd timers per agent (one unit per agent to install and clean, no seat limit); polling `wsl.exe` from the tab (150 ms+ per call, forever).

## Contract

### Definition `~/.config/colony/agents/<id>.json`

```json
{ "id": "tarn", "name": "Tarn", "mascot": "morel", "color": "cherry",
  "job": "Morning brief", "skill": "morning-brief", "prompt": "Write today's brief ...",
  "dir": "/path/the/agent/works/in", "agent": "claude", "model": "sonnet",
  "schedule": { "at": ["07:00"], "days": [1,2,3,4,5] },
  "you": "", "steps": ["Read the news and the calendar", "Write the brief"],
  "est_min": 12, "max_min": 60, "paused": false }
```

- `schedule` is one of: `{"at": ["HH:MM", ...], "days": [0-6]}` (days optional, 0 Sunday) or `{"every_min": 30, "from": "08:00", "to": "18:00", "days": [...]}`. Local time.
- `you`: empty means it runs on its own; text says what the user does for it (it then sits in the "with you" lane).
- `skill` is optional. An agent that names a skill starts on the full profile (the lean profile has no skills); one without a skill starts lean. The brief says "Use the <skill> skill" only when one is named.
- `id` is `[a-z0-9-]+`, unique. `mascot` is never `sakura`.

### Events `runs/<day>.jsonl`, one JSON object per line

`{"t": "<ISO local>", "run": "<id>@<HH:MM of the slot>", "agent": "<id>", "ev": "...", ...}`

| ev | extra fields | written by |
|---|---|---|
| `start` | - (written before the session is spawned) | runner |
| `session` | `session` (the tmux session name `agent-spawn` reported), `server` (pid of its tmux server) | runner, right after the spawn and the tag |
| `release` | - | runner, when it has verified the session is untagged or closed. A tick retries the release of an ended run that has none |
| `step` | `n` (1-based step now being worked on) | the agent: `colony step N` |
| `ask` | `text` | the agent: `colony ask "<what it needs>"` |
| `stop` | `why`, `short`, `fix` (button word) | the agent: `colony stop "<why>"`, or the runner's watchdog |
| `done` | `tokens` (optional) | the agent: `colony done`, or the runner when the session ended cleanly |
| `skip` | `why` | runner (missed slot, paused, no free seat past the grace) |

The agent's own commands name their run with `COLONY_RUN=<day>/<id>@HH:MM`, which the brief puts in front of every report command. Without it a report command fails (exit 2).

### View `colony data [YYYY-MM-DD]` (and `view.json` for today)

```json
{ "day": "2026-11-12", "today": true, "now": 14.33, "seats": 4,
  "agents": [ { "id": "rudius", "name": "Rudius", "mascot": "parasol", "color": "straw",
    "job": "Order sync", "every": "Every 30 min, 08:00 to 18:00", "you": "", "skill": "order-sync",
    "where": "work", "at": 14.0, "len": 0.5, "ended": null,
    "steps": ["Pull new orders", "Match each order to stock", "Write the sync report"],
    "step": 2, "failStep": null, "why": "", "short": "", "fix": "", "ask": "",
    "tokens": 67, "last14": [1,1,0,1,1,1,1,1,1,1,1,1,1,1], "skipped": [13.0], "paused": false, "session": "claude-pane-2217" } ] }
```

- Hours are decimal local hours (`14.5` = 14:30); a time tomorrow is 24 + hour. `len` is the median length of the last runs, else `est_min`.
- `where` for the shown day: `work` (a run is on), `stopped` (its last run stopped and was not run again), `next` (the two soonest waiting runs per lane), `prep` (waiting, later), `done` (no more runs that day). An agent with several runs a day appears once, by its current or next run.
- `step` is the 0-based index of the step being worked on (`steps.length` when all are finished). `last14`: 1 worked, 0 stopped, newest last, shorter when fewer runs exist.
- `skipped`: the slots of the shown day that were skipped, as hours, oldest first (empty when none). The page lists them in the side panel ("Skipped 13:00").
- A past day is folded from its events; a coming day is computed from the schedules.

### Engine commands

| Command | Who | Does |
|---|---|---|
| `colony add <file.json>` / `remove <id>` / `list` | user or any agent | validate and store a definition, remove it, list them |
| `colony pause <id>` / `resume <id>` | tab, user | set `paused` |
| `colony tick` | cron, every minute | start due runs into free seats, watch running ones, write `view.json`, daily cleanup |
| `colony run <id>` | tab ("Run now" / "Run again") | start that agent now if a seat is free |
| `colony step N` / `ask "<text>"` / `stop "<why>" [--short S] [--fix W]` / `done [--tokens N]` | the running agent | record its progress |
| `colony data [day]` | tab | print the view JSON |
| `colony open <id>` | the stopped card's button in the tab, or the command line | `agent-spawn retab <session>`; `agent-resume` when the session is gone |

Errors: one line on stderr starting `colony:`. Exit 0 done, 2 wrong use, 1 anything else. `COLONY_DRY=1` runs nothing external and prints `DRY: <command line>`. `COLONY_HOME` moves both store roots under one folder (tests).

### Runner rules

- **Seats:** at most 4 runs at once (`seats` in `~/.config/colony/config.json`). A due run with no free seat waits; it is skipped when its grace ends.
- **Grace (missed slots, PC off, WSL down):** a slot is started late when it is under 60 minutes late and its next slot has not come yet; otherwise it is recorded as `skip`.
- **Start:** the `start` event first, then `agent-spawn <agent> <dir> --no-tab [--lean] --model <model> --context-file <brief>`, then the `session` event. The definition is re-read right before each start: a paused or removed agent does not start. The brief names the skill, the prompt, the numbered steps and the four report commands. The tab is opened only on "Open chat".
- **Watchdog (in `tick`):** a run whose session is gone without `done` or `stop` gets `stop` ("ended without reporting"); a run past `max_min` gets `stop` ("ran over its limit") and its session is closed with `agent-close`.
- **One runner at a time:** `tick` and `run` share one lock on `~/.local/state/colony/lock` (`run` waits up to 15 s).  A tick with nothing due does no subprocess call and no Windows-side write.
- **Session life:** `agent-reaper` (cron, every 5 min) closes any claude/codex tmux session that has had no editor tab for 10 minutes. It skips a session that carries the tmux session option `@reaper-keep`. The runner sets `@reaper-keep` to the run id (`<day>/<id>@HH:MM`) on the session right after the spawn and unsets it when the run is done or stopped; the reaper then closes the session (graceful, transcript kept). The protection is a property of the session itself: it dies with the session and cannot land on another one. The engine does not read or write the reaper's keep file. The engine closes a session itself only when a run goes over `max_min`. `colony open` on a session that is gone reopens that conversation with `agent-resume`.
- **Session identity:** the engine never renames a session and never guesses one by name, timing or any file. The `@reaper-keep` tag it set is the proof (next line). It closes or untags only a session that carries the run's tag.
- **Three answers, not two:** the tag is also the identity. The `session` event records the session name and the pid of its tmux server. Asking about a run gives *ours* (the recorded server answered and a session there carries `@reaper-keep` equal to this run id), *gone* (the recorded server answered and no session carries it, or the recorded server process no longer exists) or *unknown* (anything else). Error wording is never used to decide. Only *ours* is ever closed or untagged. On *unknown* nothing is changed and the run stays open, holding its seat, until a later tick gets an answer. A spawn whose session could not be tagged is an unconfirmed launch.
- **Unconfirmed launch:** a run with a `start` and no `session` event stays open for 20 minutes from its start: it holds its seat, the agent cannot be started again, and its own reports still count. Nothing is closed (it is not on the keep list, so the reaper closes it within 15 minutes). After 20 minutes without `done` or `stop` it is stopped with why "could not confirm its session". Reason: freeing it at once could put a second copy of the same job to work beside an unseen first one.
- **A close that fails:** ending a run verifies its session is gone. If it is still there the run stays open and its seat stays taken; the next tick tries again.
- **Definitions change under a run:** `remove` refuses while that agent has an open run. `tick` and `run` re-read the definition after taking the lock and right before each start; a slot that is no longer in the schedule, or a paused or removed agent, does not start.
- **Quiet:** the runner never notifies the user about a stop or a skip. Only `colony ask` speaks (D8): the first `ask` of a run calls `agent-voice say "<Name> needs you: <text>"`, later ones in the same run do not.
- **Cleanup:** run files older than 90 days and briefs of finished runs are deleted by the first tick of a day.

### Tab rules

- The page is the mockup with its sample data and clock replaced by the view JSON. Layout, colors, square corners and the side panel stay as approved.
- Today: the extension reads `view.json` on open, on show, and every 2 s while the tab is visible (one small file read, no process). The page redraws only when the content changed. The clock in the page runs client-side between reads.
- Another day: one `wsl.exe ... colony data <day>` call when the day is picked.
- The only button is on a stopped agent's card ("Sign in", "Look"): it opens that agent's chat (`colony open <id>` through `wsl.exe`). Run now, pause and resume have no control in the tab (Erik removed the side panel's buttons); they are commands.
- The page takes every color and the font from the editor theme (`--vscode-*`) and draws no title bar or tab strip of its own. For today it shows the real clock, because the snapshot is rewritten only when something happened.
- It opens from its own activity bar icon and fills the window as one of the editor's page tabs.
- No agents defined: an empty state that says how to add one.

## Budget (measured before it is called done)

| Number | Target | How measured |
|---|---|---|
| Idle tick (nothing due) | 60 ms wall, 20 MB peak or less | `project-run/scripts/measure.sh -- colony tick`, 20 runs |
| Tab open to drawn | 300 ms or less | timestamps in the extension log |
| Cost while the tab shows today | 0 processes started | process list during 60 s |
| Start delay | a run starts within 60 s of its slot | end-to-end run |

## Tests

1. Engine, isolated `COLONY_HOME`, dry mode: schedule math (weekdays, `every_min` windows, midnight, a slot tomorrow), folding events into each `where`, seats, grace and skip, watchdog, pause, bad definitions rejected, cleanup age. `colony/tests/test-colony.sh`, PASS is `N/N passed`.
2. Page, headless Chrome with fixtures (`colony/tests/fixtures/*.json`): today with every state, a past day, a coming day, no agents; no script errors; screenshots read.
3. Extension smoke test in the style of `agent-files/extension/smoke-ext.js`.
4. End to end, real: one harmless agent scheduled two minutes ahead starts, reports its steps, finishes, and the real tab shows each state (screenshots of the editor).

## Decisions

- D1 A scheduled agent is a real session (tmux, lean profile) that runs without a tab; its chat opens on demand (`colony open <id>`, or the button on a stopped card). Reason: nothing pops up over the user's work.
- D2 Agents are created with `colony add`, which any agent can run when the user says "do this every day at 7". A form in the tab can come later.
- D3 "With you": the agent calls `colony ask`, the tab shows what it needs, the user answers in its chat.
- D4 A missed slot runs late inside 60 minutes, else it is skipped and shown as skipped.
- D5 Code lives in `colony/` inside this repo. State lives in WSL (fast), only `view.json` on the Windows side.
- D6 Default model for a scheduled agent: `sonnet`. Lean profile when it needs no skill, full profile when it names one.
- D7 (Erik, 2026-11-14) A run that stops (a bug, something did not work) stops quietly: no voice, no popup, no retry. It only shows as stopped in the tab. No retry also keeps a job that files or sends something from doing it twice.
- D8 An agent that needs the user (`colony ask`) is the one case that speaks: once per run, one short line through `agent-voice say`, best effort (a failure is ignored), and the tab shows what it needs. Reason: that run is blocked on the user and would otherwise sit until its time limit.
- D9 (Erik, 2026-11-14) The first real scheduled agent will be the FedEx dispute bot. It is not scheduled or tested yet: Erik may add another feature first.

- D10 Review rounds 1-8 (independent, read-only, by the Codex builder) drove these rules, all in "Runner rules": one lock for `tick` and `run`; the `start` event before the spawn; the definition re-read before each start; `remove` refused during a run; one end path that verifies the close; three answers (ours, gone, unknown) with nothing done on unknown; an unconfirmed launch holds its seat for 20 minutes.
- D11 Protection from the reaper and the session's identity are one tmux session option, `@reaper-keep`, set to the run id. The shared keep file is not used: a name-keyed shared file kept producing defects when names were reused.
- D12 The tab is built into Agent Editor: listed in the editor's `build/config.json` and in the page list of `source-build/patches/96-maximize-pages.patch`.

## Files outside this folder

| Path | What |
|---|---|
| `~/.local/bin/colony` | link to `colony/bin/colony` |
| `~/.config/colony/agents/` | definitions (empty) |
| `~/.local/state/colony/` | run events, briefs, locks (no run data) |
| `<Windows profile>/.claude/colony/view.json` | today's snapshot, read by the tab |
| `<Agent Editor>/resources/app/extensions/local.colony/` | installed copy of `colony/extension/` |
| `agent-editor/build/config.json`, `agent-editor/source-build/patches/96-maximize-pages.patch` | the tab as a built-in extension and a full-window page |
| `~/agent-editor/tools/bridge/scripts/agent-reaper`, `tests/test_agent_reaper.py` | the reaper skips a session tagged `@reaper-keep` |
| `~/agent-editor/tools/pc-link/memory/auto-cleanup-systems.md` row C22 | what Colony cleans |

## Tasks

| # | Owner | Piece | Files |
|---|---|---|---|
| T4 | opus | Engine: store, schedule math, fold, runner, watchdog, cleanup, tests | done |
| T5 | codex | Tab: page from the mockup on the view JSON, extension, page and smoke tests | done |
| T6 | codex | Install and open: installer, cron block, open control, README | done |
| T7-T15 | opus | Fixes from review rounds 1-8 | done |
| - | planner | End-to-end runs, theme, icon, full-window page, editor build | done, see Status |

Planner owns this file and `colony/tests/fixtures/`.

## Known limits

- R3 The 20-minute hold of an unconfirmed launch assumes `agent-reaper` runs within 15 minutes. A suspend longer than 20 minutes right after such a launch, before the reaper ran, can let a replacement start beside the unseen first session.

## Status: paused 2026-11-14 (Erik: "we are done for now, we will move on with it later")

Built and installed: the engine (`colony/bin/colony`, linked at `~/.local/bin/colony`), the tab (built into Agent Editor: theme colors from the editor, full-window page, activity bar icon), the installer and README. Tests: engine 70, extension 19, page 11, installer 22. Nine real runs of two test agents (normal, and over its time limit) passed; all test data is removed.

Open, in order:
1. The cron line is NOT installed (`colony/install.sh` adds it): nothing runs on a schedule. Needs Erik's go-ahead.
2. Review round 9 of the engine (the `@reaper-keep` tag design, T15) was lost in a PC restart and never reported. Rounds 1-8 found 7, 6, 8, 3, 2, 2, 1, 1 defects, all fixed. Run it before any agent that files or sends something is scheduled.
3. Not proven in a real run: a run longer than 10 minutes (the reaper window the tag exists for), the reaper skipping a live tagged session, an agent that uses a skill (full profile), `ask`, `skip`, cron driving the tick.
4. Erik removed the Run now / Pause / Open chat buttons from the side panel; run, pause and resume work from the command line only. Asked, not answered.
5. First real agent: the FedEx dispute bot (D9). Not scheduled. Erik may add a feature first.
6. `agent-reaper` in browser-claude-bridge carries the `@reaper-keep` change, uncommitted, live.
7. Board task T3 (strip-update checks in `plugin/bin/test-pin.sh` depend on the window width) is still todo; not part of Colony.

## Change log

- 2026-11-14 Mockups, plan, engine, tab, installer; review rounds 1-8 and their fixes (T4-T15); tab installed in Agent Editor; paused.

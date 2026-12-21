# Colony

Colony schedules agents and shows their preparation, next runs, work, stopped runs and results in an editor tab. Runs use local time and share four seats by default. An agent runs without a tab; its chat opens with `colony open <id>` or from the button on a stopped agent's card. While it runs, its tmux session carries the option `@reaper-keep`, which `agent-reaper` skips; the option is removed when the run ends.

Its three parts are plain JSON definitions, a Python runner that records events and writes a view, and the `local.colony` editor extension. There is no daemon or database. Cron runs `colony tick` each minute.

## Install and remove

From the repository root in WSL:

```sh
COLONY_INSTALL_DRY=1 sh colony/install.sh
sh colony/install.sh
```

Installation links `~/.local/bin/colony`, copies and verifies the Colony extension, retires older copies with the same extension ID, and replaces only the `# colony begin` / `# colony end` crontab block. The editor profile is `~/.config/pc-link/editor.env`: Agent Editor uses `local.colony`, VS Code uses `local.colony-<version>`. Without a profile, the extension goes into the Windows profile’s `.vscode/extensions` folder.

Run **Developer: Reload Window** afterward. A changed extension manifest can require a second reload. Colony has its own icon on the activity bar (the left edge); clicking it opens the tab and the side bar returns to Agent Sessions. In Agent Editor the extension is also listed in the editor's build (`build/config.json`, `builtin_extensions`) and the tab is one of the editor's full-window pages (`source-build/patches/96-maximize-pages.patch`), so a rebuild of the editor keeps both. You can also use **Colony: Open / Close** in the command palette.

```sh
COLONY_INSTALL_DRY=1 sh colony/install.sh --uninstall
sh colony/install.sh --uninstall
```

Removal deletes the command link, the Colony extension and its cron block. Definitions and run history remain. Reload the editor window afterward.

For isolated installs, set `HOME`, `EDITOR_EXT_DIR`, `EDITOR_EXT_VERSIONED=0|1` and `COLONY_CRONTAB`. The latter names one executable supporting `-l` and a crontab filename. `PC_LINK_EDITOR_ENV` overrides the profile path. Explicit extension-folder and versioning variables take precedence over the profile.

## Add an agent

Save this as `daily-note.json`, replacing `dir` with an existing workspace:

```json
{
  "id": "daily-note",
  "name": "Daily note",
  "mascot": "enoki",
  "color": "steel",
  "job": "Workspace note",
  "skill": "",
  "prompt": "Read the workspace notes and write a short daily summary in daily-note.md. Report each step, then completion.",
  "dir": "/path/to/workspace",
  "agent": "claude",
  "model": "sonnet",
  "schedule": { "at": ["07:00"], "days": [1, 2, 3, 4, 5] },
  "you": "",
  "steps": ["Read the workspace notes", "Write the summary"],
  "est_min": 5,
  "max_min": 20,
  "paused": false
}
```

```sh
colony add daily-note.json
colony list
colony run daily-note
colony pause daily-note
colony resume daily-note
```

An empty `skill` uses the prompt alone. To use an installed skill, put its name in `skill`. For an interval schedule, replace `schedule` with `{"every_min":30,"from":"08:00","to":"18:00"}`. Days use `0` for Sunday through `6` for Saturday. Put a short instruction in `you` to use the “with you” lane.

The runner tells each agent its steps and these four report commands:

```sh
colony step 1
colony ask "Confirm the totals in the chat"
colony stop "The source did not answer" --short "Source unavailable" --fix "Look"
colony done
```

`step` is one-based. `ask` displays the request and speaks once per run. The runner identifies the current run through `COLONY_RUN` or its Colony tmux session. Stopped runs wait for a manual retry. Slots less than 60 minutes late can run late; older slots are recorded as skipped.

## The tab and state

Select an agent for its schedule, skill, recent runs, steps and controls. Requests appear in the status area, skipped slots appear below it, and paused agents offer Resume. The day picker reads past runs or coming schedules. With no definitions, the tab explains how to add one.

| State | Location |
|---|---|
| Definitions | `~/.config/colony/agents/<id>.json` |
| Seat setting | `~/.config/colony/config.json`, for example `{"seats":4}` |
| Daily events | `~/.local/state/colony/runs/<day>.jsonl` |
| Run briefs and locks | `~/.local/state/colony/` |
| Today’s editor view | `<Windows profile>/.claude/colony/view.json` |

The first tick of each day deletes run files older than 90 days and briefs belonging to finished runs. The cron entry uses a nonblocking lock, `nice -n19`, a 50-second limit and a 2,000,000 KiB virtual-memory cap. It discards output. Running sessions are kept out of the agent reaper until they finish or stop.

Budget targets from the plan, subject to end-to-end measurement:

| Measure | Target |
|---|---|
| Idle tick | At most 60 ms and 20 MB peak |
| Tab open to drawn | At most 300 ms |
| Showing today | Zero processes started; one file read every 2 seconds while visible |
| Scheduled start | Within 60 seconds of its slot |

Historical days use one `colony data <day>` call when selected. The clock advances in the page between snapshots. `COLONY_HOME` moves definitions, events and the view under one test folder; `COLONY_DRY=1` prevents external run actions.

## Tests

From the repository root:

```sh
bash colony/tests/test-colony.sh
bash colony/tests/test-page.sh
node colony/tests/smoke-ext.js
bash colony/tests/test-install.sh
```

The engine and installer use isolated state. Page tests use Windows Chrome and local fixtures, produce temporary PNGs at 1500×900, and check script errors, controls and overflow. The extension smoke test stubs the editor and WSL. Successful suites finish with `N/N passed`.

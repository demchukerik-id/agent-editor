# agent-lifecycle

Agent: Keeper v1.0 · Started: 2026-11-07 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/claude code/agent-lifecycle`

## Goal

An agent whose editor tab Erik closed stops running in the background by itself (no leftover Claude or Codex processes eating memory), while sessions he only hid on purpose (work groups, editor restarts) are kept; fully automatic and light.

Erik, 2026-11-07: "this issue of the agents being closed on my screen but not actually closed in the background. That should be maintained by itself, by the system, and make sure this is fully optimized."

## How it works

Nothing new was built. `~/agent-editor/tools/bridge/scripts/agent-reaper` (Erik's 2026-10-25 rule) already does the job: every 5 min it closes a claude/codex tmux session that has had no editor tab for 10 min, through `agent-close` (graceful `/exit`, transcript kept, `agent-resume` reopens it). It skips hidden work-group sessions (`agent-workgroups.json` `hiddenSessions`), the keep file `~/.config/agent-reaper/keep`, tabs of a window closed in the last 24 h, and everything while the editor is closed. Each run also calls `agent-freeze tick` (pauses idle hidden work-group agents). Logs: `~/.local/state/agent-reaper/run.log` (wait/close rows, capped 512 KB) and `closed.log`.

To reopen a closed tab inside the 10 min: `agent-spawn retab <session>` (attaches a new tab to the live session, no second process).

## Decisions

- D1: root cause. The reaper's `*/5` cron line lived inside the pc-link cron block. pc-link was frozen 2026-11-06 17:12 and the whole block was removed, so the reaper (and `agent-freeze tick`) stopped. The reaper itself worked unchanged under Agent Editor.
- D2: fix = the same line in its own `# agent-reaper begin/end` crontab block, plus `flock -n`. Installed by `install-cron.sh` (idempotent). Erik ran it: agent crontab edits are blocked by the auto-mode classifier.
- D3: grace stays 10 min (Erik, Q1). Closed agents stay resumable.

## Budget

One run: 0.28 s, 15 MB peak RSS, every 5 min, no Windows calls. Idle cost between runs: none.

## Files outside this folder

- crontab: `# agent-reaper begin/end` block (from `install-cron.sh`). To remove: `crontab -l | sed '/# agent-reaper begin/,/# agent-reaper end/d' | crontab -`.

## Test results

| Test | Result | Numbers |
| --- | --- | --- |
| Dry run 13:01 | 7 tab-less sessions WAIT, tabbed SKIP | 0.28 s, 15 MB |
| Cron fires | 13:05, 13:10 ... in syslog, on time | - |
| Leftover closes 13:15 | Desktop, Oliver v5, Oliver v6, claude-pane-127, claude-pane-147 closed, rc=0, processes gone | claude RSS 5160 -> 3779 MB (17 -> 12 procs); WSL used 5456 -> 4044 MB |
| Hidden work group | session `93` (no tab, hidden group) SKIP | - |
| Editor window restart 13:40, 13:42 | all tabs unattached for seconds; grace kept them, all reattached | 7 tabs back in 1.5 s |
| Reopen in grace | Erik closed Snapper 13:40; `agent-spawn retab Snapper` 13:41, attached, SKIP | - |
| Live end-to-end | Erik closed Rudius ~13:42; first seen 13:45; closed 13:55:05; process and session gone | 11 procs, 3646 MB |

## Open items

- Not tested: crontab block surviving a WSL restart (crontab is a file, cron starts at boot, so expected yes).
- Not committed (Erik has not asked).
- Two old `<defunct>` claude zombies (children of nested `bash --norc -i`, 0 MB) left alone: not the reaper's job.

## Log

- 2026-11-07 12:47: Snapper measured 0.7 GB free Windows RAM, 15 claude procs ~4.9 GB, 5 tab-less agents; asked for this project.
- 2026-11-07 13:01: root cause found (D1). Rudius confirmed his freeze-test panes are disposable.
- 2026-11-07 13:04: Erik approved; cron restored.
- 2026-11-07 13:15-13:55: live tests above, all passed.
- 2026-12-06 Finch v1.0 (Erik: before restarting the editor, ask the running agents; restart only when they confirm; all continue afterwards; efficient): `bin/editor-restart` (on PATH via ~/.local/bin). Asks WORKING agents over tmux-bridge, answers go to ~/.local/state/editor-restart/<id>.json by command (`editor-restart ok|wait <id>`), restarts via package.py's close_erik/reopen_erik, then messages the asked agents that the editor is back. `--ask-only` for installs, `--all` asks idle agents too (silent idle = ok after 60 s). First live run r1206-010609: Delta and Rook ok, Cairn's guard blocked its answer (idle, counted after 60 s); the reopen failed because Windows programs started from WSL inherited ELECTRON_RUN_AS_NODE=1 from the extension host (AgentEditor.exe ran as Node and exited). Fixed in package.py reopen_erik (clears ELECTRON_RUN_AS_NODE and VSCODE_*) and editor-restart now waits for all app processes and only says "back" when the window is up. Editor reopened by hand, all 4 tabs back, agents answered. Rule: pc-link memory check-busy-before-restart.md + tool map line (agent-orient).
- 2026-12-06 Finch v1.0 (Erik: Hopper's "write this to Delta, don't press Enter" took 5 unclear shell commands; make it faster and the command names say the action): `bin/agent-draft <name> "<text>" [--image <png>]` (on PATH): finds the agent by board name, pane or tmux session, types into its input box without Enter (keeps what is already there), optionally pastes a picture via the screen helper's clipboard, and prints the box's content. 0.6 s text, ~1 s with a picture, tested on a hidden agent. Tool map line added (agent-orient).

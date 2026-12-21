# Work groups and persistent agent tabs

Agent: Rudius v1.0 · Started: 2026-11-01 · Folder: `/home/demch/agent-editor/tools/bridge/docs/work-groups`

## Start here (for the project agent)

You are Rudius v1.0, the agent for this project only. Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

1. Work groups (2026-11-01): one VS Code window, several tab workspaces. `/create-work-group` makes `group-NN` and switches to it; a click on a row in the sidebar's Groups section switches the whole editor area; hidden groups keep running.
2. Persistent tabs (2026-11-02, Erik: "I want to be able to close VS Code" and keep every tab): agent sessions survive closing a window or all of VS Code, and come back in their columns when a window opens again, fast and with no gaps.

## Decisions

- D1 Work groups are separate from projects (outlines, `agent-project`); a group can hold several projects. Group names `group-01`, `group-02` (Erik). Groups rows are flat, no expand (Erik).
- D2 Switching: agent tabs close (detach from tmux) and reattach; plain terminals move to the bottom panel and back, found by pid; file tabs close and reopen. An agent belongs to the group it was last seen in.
- D3 agent-reaper skips hidden groups' sessions (`hiddenSessions` in `agent-workgroups.json`), and setup-restore opens tabs only for the shown group (Oliver v4.1, cld-commands).
- D4 Agent tabs are transient (`isTransient`): VS Code never revives them, because a revived tab was half connected (no mouse mode, no title, no resizes). A starting window opens its tabs itself.
- D5 A closing window stamps its own `layout-<pid>.json` "closed" (no extra state file). A starting window takes the newest closed record with its key (folder, or `empty`), skips sessions another live window lists in its `tabs-<pid>.json` and sessions in hidden groups, and opens the rest at once with `openSessions`, the one opener that reload, setup-restore and group switches share. Records with no tabs are never taken.
- D6 No fixed sleeps on the open path: wait on `onDidChangeTabs` with a 3 s cap. In a new window the first tab opens alone (it starts the terminal backend), then the rest; a blank tab gets one retry.
- D7 After a reboot or WSL restart (none of the record's sessions run), the first window runs `all setup-restore` once, under a lock.
- D8 agent-reaper closes nothing while VS Code is closed (no `tabs-<pid>.json` touched in 150 s) and resets the 10 min grace; keeps a closed window's sessions 24 h. No Windows call: reads agent-tabs' files.
- D9 WSL stops about 15 s after its last `wsl.exe` exits (systemd on), and VS Code held every one. `windows/install-wsl-keepalive.ps1` registers a task running a hidden `wsl.exe -e sleep infinity`. Erik installed it (an agent may not: persistence).
- D10 Rejected: activating at `*` (Twin): 1.7 s earlier but tabs opened before VS Code restored the groups, merged columns, 2.3-3.4 s total. tmux `session_attached` as "shown elsewhere": on reload the old window's client was still attached and `castor-codex` stayed closed.

## Budget (measured on desktop-fpco25a)

- Reload of the main window: 7-9 agent tabs back 0.7-1.85 s after activate (was about 9 s: a fixed 5 s wait plus 0.4 s per tab).
- New empty window: 2 tabs back 0.65-0.8 s.
- agent-reaper run 0.27 s (was 0.55 s with `tasklist.exe`); cron log only gets wait/close rows and is capped at 512 KB.
- Idle: one `utimes` per window per minute; keep-alive about 10 MB Windows, 1.5 MB WSL.

## Files outside this folder

- `windows/agent-tabs/core.js`, `workgroups.js`, tests; installed in `%USERPROFILE%\.vscode\extensions\local.agent-tabs-0.0.1\`
- `scripts/agent-workgroup` (linked in `~/.local/bin`), `commands/create-work-group.md` (linked in `~/.claude/commands`), `scripts/agent-reaper`, `install.sh`
- `windows/install-wsl-keepalive.ps1`; Windows task `WslKeepAlive`, script `%LOCALAPPDATA%\bridge\wsl-keepalive.vbs`
- State: `%USERPROFILE%\.claude\agent-workgroups.json`; `%USERPROFILE%\.claude\agent-tabs\state\layout-<pid>.json`, `tabs-<pid>.json`, `setup-restore.lock`
- cld-commands `setup-restore/setup.py` prune keeps closed windows' layouts for a day (73962ee)
- Co-test specs `~/agent-editor/tools/pc-link/parity/work-groups-outlines.md`, `~/agent-editor/tools/pc-link/parity/vscode-close-reopen.md`

## Tests

| Rung | Result |
| --- | --- |
| Unit | test-core 13/13, test-workgroups 9/9, test-borders 8/8, test_agent_reaper incl. closed windows and log trim, test_setup 13/13 |
| Live, desktop | create and switch groups; close a window and reopen; reload with 9 tabs; reaper dry runs |
| Co-test `work-groups-outlines` | desktop Claude PASS, mmh-012 Claude PASS, desktop Codex PARTIAL (held before step 6), mmh-012 Codex not run |
| Co-test `vscode-close-reopen` | desktop Claude PASS 6/6, desktop Codex PASS 6/6 on 7432324; mmh-012 not run |

## Open items

- mmh-012 runs of both co-tests: waiting for mmh-012 to be back on (Erik).
- Desktop Codex step 6 of `work-groups-outlines` (switches Erik's window): waiting for Erik's yes.
- Not tested: a full VS Code close (every window) and a PC reboot with the new startup path.
- Proposed, not approved: `agent-workgroup remove <name>`.

## Log

- 2026-11-01: work groups built, co-tested on both PCs (Claude); reattach after reload fixed the mmh-012 redraw stacking.
- 2026-11-02: persistent tabs built (G1-G4), keep-alive installed, window test passed.
- 2026-11-03: faster reopen (one opener, transient tabs, no sleeps); fixes from the co-test: Codex env in a test (0c3bfa9), tabless record (3f1f4ec), still-attached session on reload (7432324). Desktop co-test PASS.
- 2026-11-03 cleanup: reaper log capped; review fixes (1926882, cld 054eb3a): open or closed by heartbeat not pid, a crashed window ages from its last heartbeat, one record per new window, no double open after setup-restore, hot reload not recorded as a close. Not live-tested yet: needs one Reload Window (extension.js changed).

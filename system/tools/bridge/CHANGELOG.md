# Changelog

Detailed fix notes are in [notes/patch-notes.md](notes/patch-notes.md).

## 2026-11-07

- Work groups pause their hidden agents. Putting a group away freezes the cgroup of each agent pane that is idle (`scripts/agent-freeze`); showing it again resumes them before the tabs attach. A test agent went from 28-69 wakeups/s to 0, resumed in 39-69 ms, and answered normally after a 17-minute pause. A busy agent, one with a background shell, tool process or subagent, the caller of the switch and any pane whose cgroup also holds an unrelated daemon stay running (pending); agent-reaper's 5-minute run pauses pending ones once idle. tmux-bridge and remote-bridge resume a paused agent before typing to it (3 s wait), and window start resumes every session that is not hidden. Not SIGSTOP: an interactive bash takes the terminal back from a stopped job, and the next message ran as a bash command.

## 2026-11-02

- Agent sessions survive closing VS Code, and come back faster. Agent tabs are transient (VS Code never revives a half-connected tab); when a window starts it opens the tabs of the closed window with the same folder (`layout-<pid>.json`, stamped `closed`), all at once, waiting on tab events instead of fixed sleeps: 9 tabs back 0.7 s after the window starts, was about 9 s. Reload, closed-window reopen, setup-restore and work group switches share one opener (`openSessions`).
- The extension opens tabs before patching the workbench. In a new window the first tab opens alone (it starts VS Code's terminal backend; tabs opened with it stayed blank), then the rest at once; a tab that stays blank gets one retry. Activating at `*` instead of `onStartupFinished` was tried and reverted: tabs opened before VS Code restored the editor groups, which merged columns and took 2.3-3.4 s instead of 0.7 s.
- After a reboot or WSL restart, the first window runs `all setup-restore` once by itself.
- agent-reaper closes nothing while VS Code is closed and keeps a closed window's sessions for 24 h. It reads this from agent-tabs' state files (a heartbeat on `tabs-<pid>.json`), with no Windows call: a run takes 0.27 s, was 0.55 s.
- `windows/install-wsl-keepalive.ps1`: a scheduled task keeps one idle `wsl.exe`, so WSL and tmux keep running after the last VS Code window closes.

## 2026-11-01

- agent-project: `main <project> --pane <pane|session>` crowns another session and `end <project>` ends any project, so an agent can give or take the ♛ on Erik's word from any session. A Codex chat is found by its pinned window (`@chat`), not by `$TMUX_PANE`, which in Codex can be the pane that started its shared server.

- Project outlines: agents in the same project get a 2 px outline in the project's color around their VS Code panes. A main session manages the project with the new `agent-project` command. The agent-tabs extension installs the drawing script into VS Code and patches it again after VS Code updates.
- agent-tabs: after Reload Window, every agent tab is reopened fresh. Revived tabs lost tmux's mouse mode (mouse moves arrived as text), their title (a tab came back as "wsl") and stopped passing size changes (a narrowed tab redrew one line lower each time, seen on mmh-012).
- Project outlines are light and safe: a window with no projects does no work, the page reads the projects file every 2 s and not at all while hidden, and the extension copies the file only after it changes. `workbench.html`, `product.json` and the projects file are written to a temp file and renamed, by one window at a time. `agent-project` takes a lock, drops sessions that ended, finds members by name after a tmux restart, and `agent-rename` updates the project names.
- `/claim-group` flips every project outline on or off (`on` and `off` set it); the projects stay saved (`agent-project lines on|off`).
- Work groups: `/create-work-group` (`agent-workgroup create`) makes `group-NN` and switches the window to it; switching puts the shown tabs away (agent tabs detach, plain shells move to the panel) and brings the other group back in its layout. agent-reaper leaves hidden groups' sessions alone.
- Tests: `node test-workgroups.js`, `node test-borders.js` and `python3 tests/test_agent_project.py`.

## 2026-10-30

- agent-tabs restore: a session gets its own tab even when the tab the restore runs in has its name (a revived tab whose attach failed), and that tab closes after. A tab that ended up in the wrong column moves back to its saved column. `node test-core.js` covers both.

## 2026-10-29

- FADE button in the extension popup: videos keep playing at a lower volume while Chrome is in the background. Switching it off takes effect in open tabs at once.
- `open-panel` no longer refuses to start when free memory is low.
- Removed the Skills section from the popup.
- Personal settings moved out of the code: `accounts.json` holds the default account, window titles and aliases, `alert.env` holds the Slack target. `install.sh --uninstall` added.

## 2026-10-26

- Popups for events that need the user, panel names, 5-hour cleanup of idle panels.
- `bridge-login`: signs sites in through 1Password before a browser task.
- `agent-reaper` closes agent sessions that are not open in VS Code.

## 2026-10-24

- `open-panel` reopens a closed bridge window. Added `chatgpt-tabs`.

## 2026-10-04

- Task progress feed (`--task`, `--step`, `GET /tasks`).
- Replies are held while you type and delivered reliably into a busy pane.
- `agent-rename` and the agent-tabs VS Code extension.

## 2026-09-26

- `browser-bridge open-panel`, `close-panel` and `delete-chat`.

## 2026-09-19

- The daemon drives the chat iframe of the current Claude for Chrome.
- The Windows CDP forwarder restarts itself.
- Chrome profile group with fixed window titles.

## 2026-08-30

- First public version: server, CDP daemon, Chrome extension, `browser-bridge` CLI.

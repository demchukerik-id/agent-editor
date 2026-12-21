# Agent Tabs for VS Code and Agent Editor

Give every AI coding agent its own terminal tab. When a script starts an agent in a tmux session, Agent Tabs opens an editor tab attached to it, named after the session, so every agent you run is one click away.

- **A tab for every agent:** drop a small request file and a terminal tab opens, attached to that tmux session in WSL.
- **Arrange tabs from scripts:** focus, rename and move tabs, or open them in a chosen editor group, without the mouse.
- **Rebuild your layout:** the extension records which tab sits in which editor group, so a script can restore the same layout after a restart.
- **Errors stay visible:** if a tab can't attach to its session, it stays open and shows the error instead of closing.
- **Project outlines:** agents that work on the same project get a thin outline in the project's color around their panes.
- **Work groups:** several sets of tabs in one window. Switch between them while every agent keeps running.

## Getting started

1. Install it. Agent Editor has it built in (`resources\app\extensions\local.agent-tabs`); rebuild the app to install a change (`python3 -I build/package.py` in the agent-editor repo). VS Code: copy this folder to `%USERPROFILE%\.vscode\extensions\local.agent-tabs-0.0.1`. This folder is the source either way; never edit an installed copy.
2. Run **Developer: Reload Window** in the editor.
3. Start an agent in a tmux session, then ask for its tab:
   ```bash
   tmux new-session -d -s my-agent claude
   echo '{"session":"my-agent"}' > "/mnt/c/Users/<you>/.claude/agent-tabs/my-agent.json"
   ```

A tab named `my-agent` opens, attached to the session.

## Requests

Write one JSON file per request into `%USERPROFILE%\.claude\agent-tabs\`. Each file is handled once.

| Request | What it does |
|---|---|
| `{"session":"<name>"}` | Open a tab attached to tmux session `<name>`. Add `"column":N` to open it in editor group N. |
| `{"action":"focus","name":"<tab>"}` | Show that tab. |
| `{"action":"rename","from":"<tab>","to":"<new>"}` | Rename a tab. |
| `{"action":"move","name":"<tab>","to":"left\|right\|above\|below"}` | Move a tab next to the others. |
| `{"action":"list"}` | Rewrite the list of open tabs. |
| `{"action":"restore-layout","layout":...,"groups":[...],"replace":[...],"closeCaller":true}` | Rebuild a saved layout: close the tabs named in `replace`, recreate the editor groups, and open each session's tab in its saved group. |

## State files

The extension writes these to `%USERPROFILE%\.claude\agent-tabs\state\` for your scripts to read:

- `tabs.json`: the open terminal tabs in the focused window.
- `layout-<pid>.json`: the editor layout and which tab sits in which group, one file per window, with the window's key (its folder, or `empty`). A closing window stamps it `closed`. See "Closing the editor".
- `tabs-<pid>.json`: the window's terminal tabs. Touched every minute while the window is open and deleted when it closes; agent-reaper reads it to tell whether the editor is open.
- `agent-tabs.log`: one line per action.

## Project outlines

Each pane whose visible tab belongs to a project gets a 2 px outline in the project's color, drawn on the dividers you drag to resize. When two projects meet, each side keeps its own line, so you see two colors next to each other.

A project has one main session, shown with a gold ♛ in its pinned-buddy pin and in Agent Sessions. You make an agent the main session by telling it so, and it runs `agent-project` from its own tmux pane (a Codex chat is found by its pin's window, since its `$TMUX_PANE` can be another chat's). You can also tell any agent to crown or uncrown another session: `--pane` names the session, `end <project>` ends any project.

```bash
agent-project main <project> [--pane <pane|session>] [--color red|blue|green|amber|purple|teal|pink]
agent-project add <pane|session>...      # main only
agent-project remove <pane|session>...   # main only
agent-project color <color>              # main only
agent-project end [<project>]            # delete its project, or the one named (the ♛ goes)
agent-project list
agent-project lines on|off|toggle         # any session: show or hide every outline
```

In Claude Code, `/claim-group` flips every outline on or off, and `/claim-group on` or `/claim-group off` sets it. On shows them again as they were. The projects stay saved either way.

A session belongs to one project at most. Projects are saved in `%USERPROFILE%\.claude\agent-projects.json`, and session names follow `agent-rename`.

How it works: the editor doesn't let extensions draw over the editor area. So on startup the extension copies `borders.js` next to the editor's `workbench.html` as `agent-borders.js` and adds a `<script>` tag for it. The tag carries a hash of the code, because the editor caches scripts by URL. The extension also updates the file's checksum in `product.json`, so the editor doesn't report a corrupt install. After an editor update, the next start patches the new version and asks for one reload. Every second the extension copies the projects file next to the script, where the page reads it.

To remove the outlines, delete the `agent-borders.js` line from `workbench.html` (in `resources\app\out\vs\code\electron-browser\workbench` under the editor's install folder; Agent Editor: `%LOCALAPPDATA%\Programs\AgentEditor`), or reinstall the editor.

## Work groups

A work group is the whole set of tabs in the window with its split layout. One group shows at a time. Make one with `/create-work-group [name]` in Claude Code, or `agent-workgroup create [name]` (default: the next free `group-NN`). The window then shows the new group with one fresh terminal. Switch with the group rows in the Agent Sessions sidebar, **Agent Tabs: Switch Work Group** in the command palette, or `agent-workgroup switch <name>`.

When a group is put away:

- agent tabs close, which only detaches them from tmux. They reattach in the same column when the group comes back. Ended sessions are skipped.
- plain terminals (PowerShell) move to the bottom terminal panel and keep running. They come back in their column.
- file tabs close and reopen.

The groups are saved in `%USERPROFILE%\.claude\agent-workgroups.json`, written only on create and switch. `hiddenSessions` lists the agent sessions of hidden groups, and `agent-reaper` leaves those alone even though they have no tab.

## Closing the editor

Agent sessions keep running when the editor or one of its windows closes, and come back when it opens again:

- Agent tabs are transient: the editor never revives them. When a window starts (a reload, a restart, or a new window), the extension takes the newest closed `layout-<pid>.json` with the same key (the same folder, or any window with no folder) and opens its sessions that still run and that no other window shows, all at once in their columns. Sessions in a hidden work group stay hidden. On desktop-fpco25a 9 tabs are back 0.7 s after the window starts.
- A window is open while it touches its `tabs-<pid>.json` every minute (not by pid: Windows reuses pids). A window that died without closing (crash, reboot) counts as closed at its last heartbeat. Two closed windows with the same key are taken by the next two windows, one each.
- If none of those sessions run (after a reboot or a WSL restart), the first window to start runs `all setup-restore` once, and setup-restore opens the tabs.
- `agent-reaper` closes nothing while the editor is closed, and gives every session the full 10 minutes again when it opens. Sessions of a window closed in the last 24 hours are kept even while other windows are open.
- With systemd on, WSL stops about 15 s after its last `wsl.exe` exits, which kills tmux and every session. On a PC where the editor holds every `wsl.exe`, run `windows/install-wsl-keepalive.ps1` once: a scheduled task keeps one hidden idle `wsl.exe` running.

## Paused hidden groups

When a work group is put away, its idle agent sessions are paused with the cgroup v2 freezer (`scripts/agent-freeze`, run through one `wsl.exe` call); they use no CPU until the group shows again, when they are resumed before their tabs reattach. Paused only: sessions in the hidden group that show in no tab, whose agent is idle (`@tmax-agent` not "working") with nothing running in the background, and whose pane cgroup holds only the pane's processes (a daemon started from an agent's tool keeps that pane running; start daemons with `systemd-run --user --scope`). The session that asked for the switch keeps running. A message through tmux-bridge or remote-bridge resumes a paused agent first. `agent-freeze status` shows what is paused and why the rest is not; `agent-freeze thaw --visible` resumes everything that is not hidden (the extension runs it when a window starts). Memory stays allocated: pausing saves CPU and wakeups.

## Settings

- `agentTabs.queueDir`: the folder watched for requests. Leave it empty to use `%USERPROFILE%\.claude\agent-tabs`.

## Troubleshooting

**A tab opens and closes right away.** WSL can't start programs from Windows. Run `wsl --shutdown` in Windows PowerShell, then start your sessions again.

**An agent tab misbehaves after Reload Window.** A tab the editor revived is only half connected: it loses tmux's mouse mode (mouse moves arrive as text like `9999888::??@@`), its title (the tab is named `wsl`), and stops passing size changes (a narrowed tab redraws one line lower each time). Agent tabs are now transient, so the editor no longer revives them; a revived one left from an older version is replaced when the window starts. To reopen every agent tab fresh by hand, run **Agent Tabs: Reattach Agent Tabs** or drop `{"action":"reattach"}` in the request folder.

**No tab opens.** Make sure the editor is running and the extension is installed, then check that the request file was picked up and removed from the folder.

## Requirements

- VS Code 1.80.0 or higher, or Agent Editor (VSCodium-based), on Windows
- WSL with tmux

## Tests

`node test-workgroups.js` checks create, switch and switch back against a fake VS Code window. `node test-borders.js` checks the outline shapes and the `workbench.html` patch against a fake VS Code install. `python3 tests/test_agent_project.py` (from the repo root) runs `agent-project` against a private tmux server.

`node test-core.js` runs the layout restore against a fake VS Code window: the restore started from a tab with an agent's name, a replaced tab alone in its column, tabs already in place, and no tabs.

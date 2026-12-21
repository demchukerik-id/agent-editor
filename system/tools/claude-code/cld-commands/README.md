# cld-commands

Commands for running Claude Code and Codex agents in tmux, shown as editor tabs (Agent Editor or VS Code, WSL).

## setup-restore

Brings your agent sessions back as they were after the editor closes, WSL shuts down or the PC crashes: the same chats, the same tmux session names, the same tabs in the same editor columns.

```
cld setup-restore             Claude sessions
cdx setup-restore             Codex sessions
all setup-restore             both
cld setup-restore --dry-run   show what would be restored, change nothing
```

After a crash: open the editor, open one plain WSL terminal, run `cld setup-restore`. Do not start `claude` first. The command's own tab closes when every tab is back.

How it works:

- **Saving:** a watcher (`setup-restore watch`) checks once a minute whether anything changed (one tmux call, a few file stats) and only then writes a snapshot to `~/.config/setup-restore/`. tmux starts it through `~/.tmux.conf`; it stops with the tmux server. About 12 MB of memory.
- **Layout:** the [agent-tabs extension](https://github.com/demchukerik-id/browser-claude-bridge/tree/main/windows/agent-tabs) writes each window's columns and tabs when they change, and opens the tabs again on restore.
- **Codex chats:** a pane's chat is the rollout its `codex` holds open; newer Codex keeps rollouts open in its shared app-server instead, so then the window's `@chat` (set by `pinned-buddy-pin`), a thread id in `codex resume <id>`, or the one app-server thread started in the TUI's folder when no other TUI sits there. A Codex chat that never got a message has no rollout and is not saved.
- **Work groups:** with agent-tabs work groups (several sets of tabs, one showing at a time), every group's tmux sessions start again, but tabs open only for the group the window shows (from `%USERPROFILE%\.claude\agent-workgroups.json`, which setup-restore only reads): the snapshot's layout if it was saved in that group, else the columns the group was put away with. A session of a hidden group never gets a tab; switching to its group brings it back. With no tab to open, the tab you ran the command in stays open. `--dry-run` lists the tabs it would open.
- **Which snapshot:** after a crash, the last one saved before it. Chats you open before running the restore do not replace it. Once a restore ran, the newest is used.
- **Kept:** the 20 newest snapshots, plus the newest one from each of the last 3 tmux servers.

Install:

```
setup-restore/install.sh
```

Tests: `python3 setup-restore/test_setup.py` (the restore's tab plan and the saver, on a throwaway work-groups state).

It links `cld`, `cdx`, `all` and `setup-restore` in `~/.local/bin`, adds one line to `~/.tmux.conf`, and starts the watcher. The agent-tabs extension must be installed in the editor (Agent Editor has it built in).

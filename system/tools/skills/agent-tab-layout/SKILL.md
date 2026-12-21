---
name: agent-tab-layout
description: Place Erik's agent terminal tabs in the editor window (Agent Editor; VS Code on mmh-012) - open a new agent tab under another one, move a tab left/right/up/down, make a full-height column, focus, list the layout, and read the step log. Use when Erik asks to "open it under you", "put it below", "move that session to the left", "stack the sessions", or complains a spawned tab landed beside instead of under. Covers the agent-tabs extension queue, the AGENT_TAB_BELOW spawn flag, the grid rules the editor follows, and how to verify.
---

# agent-tab-layout

Every agent tab in Erik's editor window is a terminal editor opened by the local
`agent-tabs` extension. Agents never click the UI. They drop a JSON request file in
the queue and the extension runs editor commands. Naming and closing tabs is the
`agent-rename` skill. Spawning a session is `/create-claude` / `agent-spawn`.

## Pieces

- Extension source: `~/agent-editor/tools/bridge/windows/agent-tabs/`. Edit only the repo, never
  the installed copy. Installed copy: Agent Editor has it built in at
  `/mnt/c/Users/demch/AppData/Local/Programs/AgentEditor/resources/app/extensions/local.agent-tabs/`,
  replaced only by an app rebuild (`python3 -I build/package.py` in
  `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor`); mmh-012 VS Code uses
  `$WSL_USERPROFILE/.vscode/extensions/local.agent-tabs-0.0.1/`. `core.js` hot-reloads from
  the installed folder. Any other change needs Erik to run **Developer: Reload Window**
  (Ctrl+Shift+P) in the editor. Agents keep running through a reload because they live in tmux.
- Queue: `/mnt/c/Users/demch/.claude/agent-tabs/*.json`, polled every second, each file
  consumed once. Files queued before a reload are dropped.
- Step log: `/mnt/c/Users/demch/.claude/agent-tabs/state/agent-tabs.log`. One line per
  step with the extension `VERSION` and every group as `viewColumn:[tab labels]`.
  First line after a reload is `activate`, which proves the new code loaded.
- Tab list: `state/tabs.json`, refreshed on `{"action":"list"}`.

## Requests

| Goal | Request file content |
|---|---|
| Spawn a session with its tab under another tab | `AGENT_TAB_BELOW=<parent tab> agent-spawn claude ...` (agent-spawn writes `"below"` into the open request and prints `[ok]` only when the tab opened in your window) |
| Reopen a session's tab, checked | `agent-spawn retab <session>` |
| Move an open tab under another tab | `{"action":"below","name":"<tab>","parent":"<tab>"}` |
| Move one step, new group at the edge | `{"action":"move","name":"<tab>","to":"left\|right\|above\|below"}` |
| Focus a tab | `{"action":"focus","name":"<tab>"}` |
| Rename a tab | `{"action":"rename","from":"<old>","to":"<new>"}` |
| Refresh the tab list | `{"action":"list"}` |

Write with a unique filename: `echo '<json>' > /mnt/c/Users/demch/.claude/agent-tabs/move-$(date +%s%N).json`.
Tab names are the terminal labels (`4cld-asset-studio-director`, `wsl`), read them from `state/tabs.json`.

## Grid rules learned on 2026-09-29

1. **A full-height column needs a full-height source.** `move left` from a group that
   shares its column with another group (for example the lower half under `wsl`)
   only splits that row. The old group then closes and nothing looks different.
   Move the tab `above` into the group that fills the column first, then `left`.
2. **`move` creates a group when none exists in that direction.** `below` from a lone
   group makes a new row under it, and `left` from the leftmost group makes a new
   leftmost column.
3. **viewColumn numbers shift.** When a group empties it closes and every later
   viewColumn drops by one. Re-read the groups on every step. The first `below` walk
   kept the parent's starting column and overshot into the wrong group.
4. **Group order in the log is not the visual layout.** The log shows which tabs share a
   group and the viewColumn order, not whether a group is above or beside another.
   Take your own screenshot and Read it (see Verify below). Do not ask Erik.
5. **Swap two columns with tab moves.** There is no group-move action. To put column B
   right of column C, move B's tab `right` into C's group, then `right` again to make
   a new column at the edge.
6. **Moves are queued.** The extension runs one request at a time (from `move-6`), and
   a `below` walk that cannot reach the parent aborts and logs `below abort` instead
   of splitting the wrong group.
7. **`createTerminal` with `ViewColumn.Active` did not honour a group made just before it.**
   Opening under a parent works by creating the tab normally, then running the
   `below` move on it.

## Procedure

1. Read `tail -3 state/agent-tabs.log`. If the version is older than the code on
   disk, ask Erik to reload before sending anything.
2. Note the log length (`L=state/agent-tabs.log; n=$(wc -l < $L)`), send the request, then
   wait, with one 30 s deadline, for this action's own completion line among the NEW lines.
   The request file vanishing is not completion: the extension deletes it before the move runs.

   | Request | Completion line (new lines only) |
   |---|---|
   | `below` | `below done <tab>` or `below abort <tab>` |
   | `move` | `move <tab> <direction>` |
   | `rename` | `rename ok <from> -> <to>` or `rename FAIL ...` |
   | `focus` | `focus <tab> matches=N` |

   ```bash
   for i in $(seq 30); do tail -n +$((n+1)) $L | grep -qE "<completion pattern>" && break; sleep 1; done
   tail -n +$((n+1)) $L
   ```
   No completion line after 30 s: if the request file is still there the extension is not running
   (ask Erik to reload the window), otherwise report the step as unconfirmed. `abort` and `FAIL`
   lines are failures, never success. Only after the completion line, go to step 3.
3. Verify on screen: copy `scripts/screenshot.ps1` to
   `/mnt/c/Users/demch/AppData/Local/Temp/`, run
   `cd /mnt/c && powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\Users\demch\AppData\Local\Temp\screenshot.ps1'`,
   then Read `/mnt/c/Users/demch/AppData/Local/Temp/agent-layout.png`. Report the
   layout you see. Never claim a layout from the log alone.

## Worked example (2026-09-29)

Columns were `7cld | wsl | 5cld | 4cld`, goal `wsl | [4cld over 7cld] | 5cld`:
`5cld right`, `5cld right`, `7cld right`, `7cld right`, `7cld below`, 2.5 s apart. Screenshot confirmed.

## Do not

- Do not send Windows keystrokes or click to move tabs. Use the queue.
- Do not touch tabs that are not agent terminals (the log may list other editor tabs).

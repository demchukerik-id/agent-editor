# Agents tab (Agent Roster)

Agent: Roster v1.0 · Started: 2026-11-05 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/roster`

## Goal

An Agent Editor tab that fills the editor area with every pinned agent as a mascot card, in columns by project (like the Dota 2 hero grid). Reference images: `docs/reference/`.

## Current state (2026-11-05)

Built into Agent Editor as `local.agent-roster` (source `extension/`, 28 KB, see its README). Doc Hudson (pane %29) owns the editor build and installs it.

- Tab titled **Agents**. The people icon in the Agent Sessions title bar (or "Agents: Open / Close") opens it maximized and closes it. Closing by icon or × restores the layout.
- Cards: mascot at its 1:2 pixel shape, name, version. Square corners. Green dot = open, faded = closed. Click: focus its tab (restoring the layout), or reopen a closed chat with `agent-resume`.
- Columns: saved in `C:\Users\demch\.claude\agent-roster.json` by agent name. Drag a card between columns. The "+ New column" box appears only while dragging. Click a name to rename it, × removes an empty column.
- Drag a card: a drop bar lists the editor columns and "+ New panel". Dropping a card there opens that agent in that column.
- Data: `roster.py` in WSL via one `wsl.exe` call, reusing pinned-buddy `sessions.py`. Costs 0.07 s and 13 MB, with a 0.2-0.8 s round trip. Runs on open and re-show only, and the tab draws its last cards at once from saved state. No idle cost.

- **Space view** (Erik, 2026-11-06, reference `docs/reference/treemap-reference.jpg`): treemap, project blocks, box area = log + files from the Agent Sessions day files. Grid / Space switch, last view remembered. Screenshot `docs/agents-space-view.png`.

- **Space interactions** (Erik, 2026-11-06): double-click a project to zoom (260 ms animation), click a box to show the agent's files in Agent Files (writes `agent-files\filter.json`), drag a box to "Here, next to Agents". Projects ordered newest first in both views.

- **Hover sound** (Erik via Snapper, 2026-11-06): six quiet sounds in turn on card/box enter, none while dragging, unlocked by the first click or key in the tab.

## Decisions

- D1 (Erik): V2 look, sprites keep their own shape, editor theme colors (Burgundy Cream), closed agents faded.
- D2: Doc Hudson rebuilds and installs. Roster ships the source folder.
- D3 (Erik): the people icon and × both return to the previous view.
- D4 (Roster, Erik to judge): name "Agents", header and Refresh removed, square cards, new-column box only while dragging.
- D5: drag to a panel uses a drop bar inside the tab. A direct drop on editor columns was dropped: text editors paste the link, terminals would paste it into an agent's prompt, and simulated system drags froze the test editor.

## Files outside this folder

- `~/agent-editor/tools/bridge/scripts/agent-resume`: one line, an exact session id resumes that chat. **Uncommitted** (repo has other uncommitted work), Erik decides.
- `C:\Users\demch\.claude\agent-roster.json`: column config. One small file, rewritten in place, so it needs no cleanup row.
- Installed copy: `AgentEditor\resources\app\extensions\local.agent-roster`, written by the build only.

## Tests

Throwaway Agent Editor (own `--user-data-dir`, `--extensions-dir`, empty temp agent-tabs queue), driven by `tests/drive.js` over CDP. Helpers: `groups.js` (layout), `icon.js`/`closex.js`/`rtab.js` (click targets), `fake.js` (a test card for terminal "powershell"), `dropbar.js`/`dragstart.js`/`dragend.js` (in-tab drags).

| Area | Result |
| --- | --- |
| Data | 20-21 cards, open count matches open agent tabs |
| Open/close | icon and ×, roster sharing a column and alone in one: layout restored in all 4 |
| Click | focuses the agent's tab in another column, layout restored |
| Columns | drag, new, rename, remove, kept after refresh |
| Drop bar | drop on column 3 moved the tab there, and "+ New panel" made a new column |
| Review | 1 reviewer round: 7 fixes (agent-resume not on PATH under wsl.exe, double refresh, maximize guess, gone chats, empty pins, rename during redraw, atomic queue write) |
| Not tested | a real mouse drag in Erik's window, and a real reopen of a closed agent (would start a live chat) |

## Open items

- Erik: judge the Space view. Gordon's 4 GB of files fill about 79% of it. A square-root scale would make the small agents readable, if he prefers that.

- Erik: try a real drag onto the drop bar, and judge the new look and name.
- Erik: commit or drop the `agent-resume` line.

## Log

- 2026-11-06: hover sounds. The editor blocks plays that don't start inside a click, even after an earlier click, so sounds are unlocked muted on the first click and replayed later. Tested in a throwaway: unlocked after one click, each hover played, round-robin advanced. My 20:42 throwaway ran the installed app during Doc Hudson's reinstall, so from now on throwaways run from my own copy (`tests/throwaway.sh`, Doc Hudson's rule).
- 2026-11-06: incident at 18:13. A throwaway editor's extension-host restart made its agent-tabs run the real `all setup-restore` into Erik's window. Doc Hudson fixed it at the source (no restore from a non-default queue) and put the tabs back. Lesson added to project-run. Throwaways now run with `--disable-extension local.agent-tabs`.
- 2026-11-06: zoom, click-for-files, recency order and the Here slot built. Throwaway: zoom 7→1→7 blocks; Here drop with the tab maximized by VS Code's own button moved the agent's tab next to Agents and restored the layout. That needed `reveal()`, which restores a hidden column when a tab does not come up. Unit test `tests/test-files.js` passes. A failed `wsl.exe` start now shows an error instead of a blank tab.
- 2026-11-06: Space view built. roster.py now 0.09 s, 13 MB. Tested in a throwaway: 7 blocks and 24 boxes, view kept after close, reopen and reload, grid no longer shows through. Throwaway deleted.
- 2026-11-05: started, mockup, built, tested, installed. Close fix, look round, drop bar. Cleanup: scratch and test leftovers deleted.

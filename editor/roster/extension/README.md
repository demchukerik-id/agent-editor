# Agents (Agent Roster)

A tab in Agent Editor, titled **Agents**, that shows every pinned agent as a card with its mascot, in columns by project. It works like a game's hero select screen. Click a card to go to that agent.

## Open it

- Click the people icon in the **Agent Sessions** title bar, or run **Agents: Open / Close**. Run it again to close the tab.

The tab maximizes its editor group so it fills the editor area. Closing it, with the icon or the tab's ×, puts your layout back. Clicking an agent also restores the layout and focuses that agent's tab.

## Cards

- One card per agent name and version, taken from the pinned-buddy pins (`~/.local/state/pinned-buddy/*.json` in WSL).
- Mascot sprites come from pinned-buddy's `sprites.ts`, drawn at their terminal shape (each pixel is twice as tall as it is wide).
- A green dot means the agent's chat is running now. Closed agents are faded.
- Click an open agent to show its tab. If its tab is in another window, the click asks agent-tabs to open one here.
- Click a closed agent to reopen its chat in a new tab, with `agent-resume`.
- Hover over a card to see its subline, its folder and what a click does.
- Drag a card: a bar appears at the top with **Here, next to Agents**, your editor columns (named by the agent shown in each) and **+ New panel**. Drop the card there to open that agent in that column. The drag carries no data, so dropping it anywhere else (an agent's terminal) does nothing.

## Space view

The **Grid / Space** switch at the top right changes the view, and the tab reopens in the one used last. Space is a treemap: one block per column (project) and one box per agent. A box's area is the disk space the agent uses: its transcript (log) plus the files it made, the same two numbers the Agent Sessions panel shows. The data comes from the newest day file of the Agent Sessions index. Every agent keeps at least 0.4% of the area so it stays visible and clickable. Hover a box for log, files and total. One click shows that agent's files in the Agent Files sidebar. Double-click a project block to expand it to the whole view (animated), and double-click again to go back. Drag a box to the drop bar to open the agent: **Here, next to Agents** opens it as a tab beside the Agents tab.

Projects are ordered by their most recent activity, newest first, in both views: blocks from the top left, columns from the left. Recency comes from the agent's newest worked minute in the Agent Sessions index.

## Hover sound

Entering a card (Grid) or box (Space) plays a quiet hover sound, the next of six in turn (`media/hover_1-6.mp3`, Dota 2's hero-card hover with the echo removed, about 2 KB each). There is no sound while dragging. The editor lets a tab start a sound only inside a click, so the first click or key press in the tab unlocks the six sounds, and hovers stay silent until then.

## Columns

- Drag a card onto a column to move it there. While you drag, a dashed **+ New column** box appears: drop it there to make a new column.
- Click a column name to rename it. Press **×** on an empty column to remove it.
- An agent with no saved column goes to the column named after its starting folder (for example `pc-link`). If that folder is a general one such as Desktop or the home folder, it goes to **Other**.
- Columns and placements are saved in `%USERPROFILE%\.claude\agent-roster.json`, keyed by agent name, so a new version of an agent stays in its column:

```json
{ "columns": ["Agent Editor", "Other"], "agents": { "Doc Hudson": "Agent Editor" } }
```

## How it works

- `extension.js` runs `roster.py` in WSL (`wsl.exe -e python3 -I roster.py`) when the tab opens or comes back into view. The tab draws its last cards at once and swaps in the fresh list when it arrives. Nothing runs while the tab sits idle.
- `roster.py` reuses pinned-buddy's Agent Sessions indexer (`agent-files/indexer/sessions.py`) for the sprites and the running-chat check. One run takes about 70 ms and 13 MB in WSL. The full round trip from Windows takes 0.2-0.8 s.
- `roster.py resume <id>` reopens a closed chat with `agent-resume`.

## Install

The extension is built into Agent Editor. Its source folder is listed under `builtin_extensions` in `agent-editor/build/config.json`. Run `python3 -I build/package.py` to rebuild. Never edit the installed copy.

To test without rebuilding, start a throwaway editor:

```
AgentEditor.exe --user-data-dir <temp>\data --extensions-dir <temp>\ext --extensionDevelopmentPath=<this folder>
```

Set `agentTabs.queueDir` to a temp folder in that profile. Do not name a test terminal after a live tmux session: agent-tabs re-attaches it on reload.

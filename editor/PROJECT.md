# Agent Editor

Agent: Doc Hudson v2.0 (owner of the app and its installs) · Started: 2026-11-05 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor` · Overview for newcomers: `README.md` (by Forge).

## Goal

Erik's own VS Code-based editor, a separate app that keeps only the features he uses and ships his agent features built in. Later: distributed to many users (Forge's `source-build/`).

## Current state (2026-11-05)

- Installed: Forge's source build at `C:\Users\demch\AppData\Local\Programs\AgentEditor`, exe name and icon "Agent Editor". VSCodium's release zip (`~/agent-editor/build/downloads`, required) supplies Electron and native modules; our compiled workbench replaces its own. Install: `python3 -I build/package.py` (source tree defaults to `~/agent-editor/build/work/vscodium/vscode`). Install: `python3 -I build/package.py --restart` (stages first; only if that passed it closes Erik's window, installs, and reopens it; throwaway copies, which always pass `--user-data-dir`, are ignored). Never while Forge is rebuilding the tree. Agents run throwaways from their own copy of `stage-source`, never the installed exe (2026-11-06: a throwaway from the installed exe made the reopen check think Erik's window was open).
- The repackaged-only mode and the import from VS Code were removed 2026-11-06 (Erik); `package.py` 256 -> 226 lines, staged app byte-identical before/after.
- VS Code is uninstalled on this PC (2026-11-05). Its `%APPDATA%\Code` stays until pc-link stops syncing into it (open item).
- All agent tabs run in Agent Editor through the default queue `%USERPROFILE%\.claude\agent-tabs`; a restart brings them back in ~2 s.

## Built-in extensions and scripts (sources; the build copies them in)

| Piece | Source | Owner |
| --- | --- | --- |
| agent-tabs (+ outline script agent-borders.js) | `~/agent-editor/tools/bridge/windows/agent-tabs` | shared repo |
| agent-files (Agent Files, Agent Sessions) | `claude code/pinned-buddy/agent-files/extension` | shared repo |
| dictations (own dictation: dictd, pop-up, speech server, Dictations page; replaced snap-dictate 2026-11-07) | `agent-editor/dictation/extension` (venv in `%LOCALAPPDATA%\agent-dictation`) | Snapper (%31) |
| agent-roster ("Agents" grid tab) | `agent-editor/roster/extension` | Roster (%59) |
| voice-library (gear menu + speaker button) | `agent-editor/voice-library/extension` | Cadence (%97) |
| renderer/agent-files.js (bold agent-colored names, list zooms with panel width) | `agent-editor/renderer/agent-files.js` | Doc Hudson |
| even-columns title-bar button | Forge's patch (Snapper's code) | Forge (%68) |

## Decisions

- D1 Evidence of what Erik uses = his transcripts (VS Code kept only 2 days of logs).
- D2 Build trees and node_modules live in WSL `~/agent-editor/build/`, never on OneDrive.
- D3 User extensions were copied from VS Code at his exact versions (no store downloads). Claude Code stays user-installed (proprietary), as do unlicensed themes.
- D4 Settings Erik chose: menu bar hidden, title blank, layout buttons off, editor-tab action buttons hidden, telemetry and updates off, transparency extension removed, Ctrl+Alt+R = Reload Window, Explorer unpinned.
- D5 Per-PC editor profile `~/.config/pc-link/editor.env` (hand-written here); scripts fall back to VS Code without it.
- D6 Column drag: the 200-line history trick (debounces terminal re-fits) was built and reverted at Erik's request; a smoother middle option needs a source patch.

## Files outside this folder

- `~/agent-editor/build/`: `downloads/` (VSCodium zip, rollback), `stage-source/`, `work/` (Forge's source tree), backups (see open items).
- `%APPDATA%\Agent Editor\` settings, state, logs; `%USERPROFILE%\.agent-editor\extensions\` user extensions.
- Desktop and Start menu `Agent Editor.lnk` (opens the Desktop folder, which is how tabs restore).
- `~/.config/pc-link/editor.env`.

## Open items

- Next build: Snapper's dictd (refocuses the agent tab where dictation started before pasting); runs from his source folder until then.


- pc-link frozen on this PC 2026-11-06 (Erik): its cron block removed (copy in `~/agent-editor/build/crontab-before-pc-link-stop.txt`); skills/memory no longer sync to mmh-012. Branch `editor-profile` left unmerged. `%APPDATA%\Code` deleted; sweep found 0 VS Code folders, shortcuts, uninstall entries or PATH entries.
- VS Code backups and migration notes deleted 2026-11-06 (Erik). Still kept: `%APPDATA%\Agent Editor\User\*.before-menus` and `globalStorage/state.vscdb.before-explorer-unpin` (backups of Agent Editor changes, not VS Code).
- Potential (not approved): drop unused built-in extensions (Forge's source build already drops 60).
- Next phase: installable for other users (first-run setup of the Ubuntu side, signing, public downloads) — in Forge's plan.
- Dictation project (replace Wispr Flow): built by Snapper, handed back to Doc Hudson 2026-11-07 (Snapper closed). Open items in `dictation/PROJECT.md`: gear-menu entry for dictations.open (source patch), first look at the Dictations page, count snap-guard / quiet-cancel lines in dictd.log after a day, Wispr uninstall on Erik's word.
- Uncommitted: `browser-claude-bridge`, `pinned-buddy`, `cld-commands` edits from the migration (editor-neutral wording, AGENT_TABS_DIR, install targets); pinned-buddy strip without the empty top row.

## Log

- 2026-11-06 21:00: Erik's window closed twice right after Forge's throwaways; agents paused. Erik (relayed by Argus %362) said he closed it himself; throwaways resumed with the safe form (own stage-source copy, fresh --user-data-dir, --disable-extension=local.agent-tabs).

- 2026-11-07: Roster's throwaway ran the real setup-restore into Erik's window; agent-tabs now runs setup-restore only on the default queue (test added, fails on old code). Restart then skipped 3 tabs whose tmux names hold a space (Oliver v5, Oliver v6, Doc Hudson): agent-tabs' name check and liveSessions parsing now accept spaces; tabs reopened. Both fixes in `~/agent-editor/tools/bridge/windows/agent-tabs` (uncommitted), installed. Also: tab moves abort when the tab did not become active (a move of "Doc Hudson" had moved claude-pane-127); `parseSessions` exported and tested. Tabs back in their pre-incident groups.

- 2026-11-05: research, phase 1 (repackaged VSCodium) built and installed; all tabs moved from VS Code; layout migrated; VS Code uninstalled; docs/skills/memory and scripts made editor-neutral; strip top row removed; bold names and width zoom in Agent Files; snapd mic fallback fixed (it muted the Bose headphones); Roster, Forge, Cadence projects started; switched to Forge's source build with own icon; cleanup of Doc Hudson's scratch files.
- 2026-11-23 (Tempo): `build/package.py` for the fast loop (`source-build/tools/fast`): `AGENT_EDITOR_STAGE`/`AGENT_EDITOR_OUT` env (default unchanged: stage-source, out-vscode-min); rcedit result cached in `~/agent-editor/build/rcedit-cache` keyed by input exe + icon + strings (output exe cmp-identical; staging 45 s → 8 s); zip file times kept so a robocopy mirror of the stage copies only changed files.
- 2026-11-23 (Tempo): feature-speed metrics: `speed` tool (~/.claude/scripts/speed); fast-loop records every run, package.py every install (only when `speed` is installed; never fails an install), task-benchmark init/bug/close record feature start, bugs after done and acceptance. Tested: 6 unit tests, bench suite 22/22, loop pass+fail runs, bench end-to-end in a copy.

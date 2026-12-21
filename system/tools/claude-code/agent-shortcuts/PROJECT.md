# Agent shortcuts

Agent: Juniper v1.0 · Started: 2026-12-20 · Folder: `/home/demch/agent-editor/tools/claude-code/agent-shortcuts`

## Start here (for the project agent)

You are Juniper v1.0, the agent for this project only. Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

Standard Windows shortcuts work the same in every agent chat tab in Agent Editor (Claude Code, Codex, and the ChatGPT/browser side): Ctrl+V pastes text or, when the clipboard holds a picture (a screenshot), attaches the image; Ctrl+A selects all of the chat input; Ctrl+C copies a selection, Ctrl+X, Ctrl+Z undo, Ctrl+Backspace/Ctrl+Delete delete a word, Ctrl+Left/Right move by word, Shift+arrows select, Home/End; simple for the user, no special keys to learn.

## Erik's request (2026-12-21, dictated)

"I want the standard shortcuts to work within Codex, ChatGPT, and Claude. Pasting an image, pasting text, and Ctrl+A to select all should all work. So if I've taken a screenshot and want to select it all, Ctrl+A should work. Pasting an image should be Ctrl+V, and pasting text should also be Ctrl+V, to keep it simple for the user. If I forgot to mention any other standard shortcuts, those should work easily too."

Agent Editor is for other people too: no personal paths or names in product code.

## What Wynn found (2026-12-21)

- Agent tabs are editor terminal tabs running `wsl.exe -- bash -lc "tmux attach -t <session>"` (agent-tabs extension, source ~/agent-editor/tools/bridge/windows/agent-tabs/core.js, installed copy in the editor's resources/app/extensions/local.agent-tabs, hot reloads within 2 s). Inside tmux run Claude Code (TUI) or Codex (TUI).
- The editor terminal takes Ctrl+V itself (text paste), so the app inside never sees the key; with only a picture on the clipboard nothing is pasted. Images today: the extension melon-hub.claude-code-image-paste-wsl binds Ctrl+Alt+V (saves the clipboard picture to a file and types its path).
- Claude Code has chat:imagePaste on ctrl+v and alt+v, chat:undo on ctrl+_ / ctrl+-, chat:clearInput ctrl+l, no select-all action (~/.claude/keybindings.json can rebind; see the keybindings-help skill). ctrl+c/ctrl+d are hard-wired; ctrl+z suspends the process in a terminal (dangerous: map Ctrl+Z to undo instead).
- User keybindings: %APPDATA%\Agent Editor\User\keybindings.json (has shift+enter -> sendSequence ESC CR for terminalFocus). Product-level defaults belong in the editor build or the agent-tabs extension, not only in Erik's user file.
- "ChatGPT" likely means the editor's browser page / browser agent windows (agent-browser, owner Drift) and Codex. Clarify by checking what Erik uses; text fields in a web page already follow standard shortcuts.
- Testing: never type into Erik's live editor while he works. The fast-loop throwaway editor (source-build/tools/fast/throwaway.sh, FAST_DESKTOP=<name> runs it on a hidden desktop, CDP port 9399) is shared with other agents (Dune ran it 2026-12-20 and restarted it under Wynn); coordinate or use another PORT/FAST_DATA.

## Suggested direction (decide yourself, report as D#)

- One smart paste command for agent terminals bound to Ctrl+V: clipboard has text -> normal terminal paste; only a picture -> save PNG, send it to the app the way it accepts images (Claude: its own image paste or a bracketed-paste of the file path; Codex: check what it accepts in WSL).
- Ctrl+A in an agent chat: decide what "select all" can mean in a terminal app (e.g. select the input lines so Ctrl+C copies / typing replaces, or select the whole input for delete). Show Erik the behavior in a short clickable mockup or recording before building if it is not obvious.
- Map the rest (Ctrl+Z undo, Ctrl+Backspace, Ctrl+arrows, Shift+arrows) to each app's own keys through editor keybindings with when-clauses for agent terminals only, so plain shell terminals keep normal behavior.
- Report to Erik yourself when done. Heavy builds through heavy-run. No commits without Erik asking.

## Questions and answers

- Q1:

## Decisions

- D1: build it into the editor (a source patch), not a user keybindings file: every user gets it, and only agent tabs are affected.
- D2: pictures go in as a bracketed paste of a saved PNG's path. Both apps turn it into `[Image #N]`; Codex needs quotes around a path with spaces.
- D3: neither app can select text, so the editor draws the selection itself and turns the next key into the right action.

- D4: Ctrl+Z becomes the app's own undo (Claude Ctrl+_, Codex Alt+Z). Raw Ctrl+Z suspends both apps, so it never passes while the draft is on screen. Ctrl+Y / Ctrl+Shift+Z redo in Codex; Claude has no redo.
- D5: Ctrl+C with a selection copies and keeps it; without one it still interrupts. Esc only drops a selection.
- D6: text wins when the clipboard has text and a picture (Excel cells). Copied files paste as quoted WSL paths.
- D7: only acts when the cursor stands in a Claude or Codex draft (rule, prompt sign, rule), so shells, menus and questions keep their keys.

- D8: Shift+Enter is a new line in the editor itself (it was only in one user's keybindings file).
- D9 (2026-12-20, Erik: Codex tag is blue and does not open): the editor remembers the file behind each `[Image #N]` pasted (`agentEditor.pastedPicture`), the File Popup extension asks it first, and `resolve.py` finds sent Codex pictures in the chat's record. The tag's color is replaced by the normal text color in the terminal output.

## Plan

- Architecture: a terminal contribution in the editor (capture-phase keydown), `agentDraft.ts` reads the draft off the screen, `terminal.agentKeys.contribution.ts` handles keys and draws the selection. A keybindings-only answer lost: it cannot select. An extension lost: it cannot see keys or draw over the terminal.
- Budget: nothing runs while idle; one screen read per key press; the selection redraws only while one is shown. Pictures older than 7 days are deleted on the next picture paste.
- Tests (rungs from testing.md):

## Files outside this folder

Anything this project put elsewhere (symlinks, configs, installed copies), so cleanup and other PCs can find it.

- `source-build/patches/99-agent-keys.patch` in the agent-editor project, made by `source/mkpatch.sh <source-build folder>`
- `src/vs/workbench/contrib/terminalContrib/agentKeys/` and one import line in `contrib/terminal/terminal.all.ts` in the editor work tree
- `file-popup/extension/extension.js`, `resolve.py` and `tests/test_resolve.py` in the file-popup project (picture tags in Codex)
- `pasted-pictures/` in the editor's user data folder

## Test results

| Rung | Result | Numbers |
| --- | --- | --- |
| Key probe, Claude 2.1.353 and Codex 0.177.4 (private tmux server) | Home/End, Ctrl+Left/Right, Ctrl+W, Alt+D work in both; Ctrl+A only goes to line start; Shift+arrows never select | 17 keys each |
| Undo | Claude: Ctrl+_ undoes, also after a full wipe. Codex: Ctrl+_ , Ctrl+- and Ctrl+/ do nothing; Ctrl+Z leaves the chat | |
| Final run on the promoted build | pass | 57 key and 16 clipboard checks in Claude and Codex, restart gate, 15 patches; an earlier build once lost a Codex undo, 5 of 5 rounds pass since |
| Clear a draft in one burst (60x Ctrl+U Backspace, 60x Ctrl+K Delete) | Empty in both, cursor at end or in the middle | 9 typed rows, 30 pasted rows |

## Open items

- Codex counts pictures from 1 in every message: a click on an older message's tag opens the newest picture with that number. Deleting one of several pasted pictures renumbers the rest, and a click can then open the wrong one.
- Not covered: several files copied in Windows Explorer (only the first is pasted); Ctrl+A then Ctrl+C on a message longer than its box copies the visible part and says so; IME and AltGr input not tested live; plain terminals not tested by a key run (code passes keys through when no chat draft is on screen).
- The throwaway editor and stage are shared with Dune: one run at a time, agree over tmux-bridge.

## Log

- 2026-12-20: project started.
- 2026-12-20: built, reviewed (10 findings fixed), tested, promoted, installed (installed workbench file = tested build).
- 2026-12-20: Codex picture tags open on click and use the normal text color; tested, promoted, installed and verified (`tests/install.sh`).
- 2026-12-20: Erik confirmed the Codex picture fix in his own editor.

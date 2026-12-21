# File popup

Agent: Gully v1.0 · Started: 2026-11-28 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/claude code/file-popup`

## Start here (for the project agent)

You are Gully v1.0, the agent for this project only. Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

Clicking a file name in an agent's chat opens that file in a small floating window inside Agent Editor that the user can move and close

## The user's request (2026-11-28, verbatim)

"Sometimes when an agent runs, like in this example I took a screenshot of, it reads and opens files and goes over them while it works. [...] Basically, whenever I send a prompt to an agent, it does its work, and while it's working it does a bunch of things. I can see the files it opens and their names, but I can't open them. This is one of the things I want to work on and be able to do. I want to be able to click on a file name and have a separate window open. I want it to be minimized, almost like a pop-up, medium-sized, separate from the main view but still within the app, so I can move it around and close it. If it's an image or a file, the same thing should happen, maybe with a different size. We'll see how I want it to be, but do what you think is best."

## What is known (from Calla v1.0, who set this up)

- The chats are Claude Code and Codex TUIs running in tmux inside Agent Editor's integrated terminal (Agent Editor = the user's VS Code fork, source and build patches in `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/` (`source-build/patches/`, `build/config.json`); it has its own PROJECT.md and agents, do not edit their files without asking them).
- Today a full absolute path printed in the terminal is Ctrl+clickable and opens as a normal editor tab in the main view (shared memory `clickable-file-paths-in-editor.md`). That is what the user does not want: he wants a small floating window inside the app.
- The tool lines Claude Code shows while working ("Read 1 file", "Read(path)", "Update(path)") often carry a short or relative name, or none (collapsed "Read 3 files"). Finding the full path for a shown name (the chat's cwd, its transcript's tool calls) is part of the job.
- Places a click can be caught: VS Code's terminal link provider API (an extension, e.g. the local agent-files extension in pinned-buddy `agent-files/extension/`, which already maps agents to the files they wrote), or a workbench patch. A floating in-app panel (draggable, closable, medium size; images sized to fit) likely needs a workbench patch or an overlay webview; VS Code's own "auxiliary window" is a separate OS window, which the user did not ask for.
- Agent Editor builds only through `heavy-run`, and installs restart the user's editor (see agent-editor PROJECT.md and `~/agent-editor/tools/pc-link/memory/agent-editor-installs-no-ask.md`).
- The product is for other people too (`~/agent-editor/tools/pc-link/memory/agent-editor-is-for-other-people.md`): no personal names or hard-coded paths in shipped code.

## Questions and answers

- Q1-Q5 asked 2026-11-28; Erik: "just make the best decision you can". Defaults taken, see D1-D6.

## Decisions

- D1 Clickable: full paths, relative paths, and short names in tool lines (Claude `Read(x)`/`Update(x)`/`Write(x)`, Codex `Read x`/`Edited x`), resolved against the agent's own cwd and transcript. Collapsed "Read 3 files" has no names: not clickable (expand with Ctrl+O first).
- D2 Gesture: Ctrl+click (as today). Plain click clashes with selection and tmux mouse mode. The window has an "open as tab" action (the modal part already has "move to editor area").
- D3 Content: a real editor (editable, syntax colors); images use the built-in image preview.
- D4 One floating window, several files as tabs inside it, rather than up to 3 windows: VS Code 1.143's modal editor part is single-instance with tabs, so this is the least code. Esc closes it.
- D5 Position and size remembered (the modal part already stores them in `editorparts.modalState`).
- D6 Base: VS Code 1.143's ModalEditorPart (`src/vs/workbench/browser/parts/editor/modalEditorPart.ts`, `MODAL_GROUP = -4`), patched to be non-blocking (no dim, no close on outside click, clicks pass through to the chats), instead of a hand-built floating div.

- D7 Coordination with Forge v2.0 (%1186, owns the work tree): edit `~/agent-editor/build/work/vscodium/vscode` only after Forge pings (it is mid-test); prepare edits on a copy until then. Patch file `agent-editor/source-build/patches/97-floating-files.patch`. Do not touch `agentEditor.contribution.ts` (patch 99's mkpatch filter); register from a file patch 97 owns. Ask Forge before promote/install.
- D9 Forge's pane closed before its ping; Calla (%1148) said go ahead. Forge left an edit to `agentCanvas.ts` (07:24) not in patch 99: left in place; built with `FAST_NO_MKPATCH=1 FAST_NO_PROMOTE=1` so patch 99 is not rewritten and nothing is promoted. Tell the Agent Editor owner before any install.
- D10 Install (Erik 2026-11-28: "Decide... any of my agents should be able to make that kind of decision"): no separate install. Quill (%1229, canvas owner now) has one pending install at the next quiet moment; patch 97 and the config entry ride it, so the editor restarts once. Asked Quill to set Forge's unfinished agentCanvas.ts edit aside if it is not Quill's. Quill messages me after; I verify in Erik's window and tell Erik.
- D11 Quill's install does not compile, so Gully compiled: Forge's unfinished browser+canvas fix (browserEditor.ts 07:17, agentBrowser.ts 07:17, agentCanvas.ts 07:24, patch 98 regenerated 07:20) set aside by applying all patches with Forge's own `98.bak` in the verify worktree and copying those 3 files; verify-patches: 11 apply, 59 files equal; fast loop bundle+stage, manual restart gate OK, click test 15/15; promoted out-fast -> out-vscode-min, stage-fast -> stage-source; Forge's files and patch 98 put back (copies in `~/agent-editor/build/forge-wip-2026-11-28/`).
- D8 No separate HTML mockup: the window is VS Code's own modal editor, so the first look is a screenshot of the real thing in the throwaway editor.

## Plan

- Architecture:
  - Workbench patch 97 (draft `97-floating-files.draft.patch`, edits prepared in `src-copy/`, a scratch git repo with the untouched work-tree copies as its first commit): `IModalEditorPartOptions.floating`; ModalEditorPart in floating mode = transparent backdrop with `pointer-events:none`, no outside-click close, no window dimming, 50%x60% default size, tabs when >1 file; editorGroupFinder keeps a floating part open when other editors open; `TerminalLocalFileLinkOpener` opens into `MODAL_GROUP` with `modal:{floating:true}` (the one openEditor call for terminal file links; images use it too). 41 added lines, 6 files.
  - Short/relative names (agent cwd differs from the terminal's initialCwd inside tmux): extension TerminalLinkProvider (extension links win over built-in on overlap) resolving names to absolute paths, opening via `_workbench.open` with column -4 and `{modal:{floating:true}}`. Pending research on terminal→agent cwd mapping.
  - Lost: hand-built floating div with an embedded CodeEditorWidget (more code, re-implements drag/resize/persist the modal part already has); VS Code auxiliary window (separate OS window, not asked for); `useModal:'all'` (makes every editor modal).
  - Extension `extension/` (local.file-popup, built-in): TerminalLinkProvider scanning each hovered line with one regex (no I/O); on Ctrl+click `wsl.exe -e python3 -I resolve.py <tmux session = terminal.name> <name>`: absolute/~ path as written, else agent cwd (Claude: `~/.claude/sessions/<pid>.json` matched by pane; else `#{pane_current_path}`), else newest matching path in the agent transcript (tail 1/8/64 MB). Opens via `_workbench.open` with column -4 and `{modal:{floating:true}}`; falls back to `vscode.open`.
- Budget: idle 0 (no process, no I/O; regex only on hovered lines). Per click: one wsl.exe call, measured 153-169 ms warm (first cold call 2.5 s incl. PowerShell start), resolver 41-75 ms inside WSL. Memory: one short-lived python process (<20 MB).
- Tests: unit (`extension/test-extension.js`, 11 line cases), resolver on a live chat, throwaway Agent Editor via Forge's fast loop (patch apply, restart test, CDP Ctrl+click and drag, screenshots), Settings-modal regression. Benchmarks in `BENCH.json` (B1-B19, M1).
- Not clickable by design (v1): Claude Code's collapsed "Read 3 files" lines (no names on screen); paths hard-wrapped by the TUI across rows; names with spaces (`claude code/...`).

## Files outside this folder

Anything this project put elsewhere (symlinks, configs, installed copies), so cleanup and other PCs can find it.

- `agent-editor/source-build/patches/97-floating-files.patch` (written 2026-11-28) and its 8 files applied in `~/agent-editor/build/work/vscodium/vscode`; `agent-editor/build/config.json` builtin_extensions entry for `file-popup/extension` (ask Forge/Doc Hudson).
- `~/agent-editor/build/forge-wip-2026-11-28/`: copies of Forge's unfinished browser+canvas fix (3 files, patches 98/99, Forge's 98.bak); keep until the editor owner finishes or drops that fix.

## Test results

| Rung | Result | Numbers |
| --- | --- | --- |
| Unit: line scanner | pass | 11 cases |
| Resolver on live chat | pass | 41-75 ms in WSL, 153-169 ms from Windows |
| Patch 97 apply on base | pass | verify-patches: only Forge's agentCanvas.ts WIP differs (pre-existing) |
| Fast loop restart gate | pass | setup+check OK; first-tab flake on a fresh start also in Forge's runs today |
| Throwaway click test | pass 14/14 | relative, bare, image (238 ms), C:\, /mnt/c, drag, Esc, reopen position, Settings still blocking |

## Open items

- Installed 2026-11-28 08:35 via Quill's install (files and workbench cmp-identical, extension activated). Not yet clicked in Erik's own window (no input in his live window); first real use is his. The work tree also holds Forge's unfinished `agentCanvas.ts` edit (not in patch 99); an install from this tree ships it. Needs Erik's word (or the editor owner's) on that edit first. Then: fast-loop without FAST_NO_PROMOTE, `build/package.py --restart`.
- Go to Definition or a link clicked inside the floating window opens in the main area, under the window (upstream modal behavior; review F4). Left as is.
- Not clickable: paths with spaces, paths wrapped across rows, Claude Code's folded "Read N files" lines.
- `.log`/`.js`-style dotted words (console.log, Next.js) are links that report "no file found" on click.
- Restart gate flake: the first agent-tabs queue request after a fresh throwaway start is sometimes dropped (also in Forge's runs on 2026-11-28); not caused by patch 97. Tell the editor owner.

## Log

- 2026-11-28: project started.
- 2026-11-28 Gully: research (terminal link pipeline; agent output formats and cwd/transcript mapping). Claude Code's fullscreen TUI folds tool calls into "Read N files" with no names; visible names are in messages and running commands (abs WSL paths, relative paths, bare names). Patch 97 draft (46 lines, 6 files), extension (`extension/`: extension.js, resolve.py, test.js 11 cases pass), resolver passes on this live chat (41-75 ms in WSL, 153-169 ms from Windows). Click test written (`tests/click-test.sh` + `.mjs`), waiting for Forge's ping to use the work tree and throwaway.
- 2026-11-28 Gully: built with Calla's go-ahead (Forge closed). Fixed: image preview hidden under the floating window (patch 99 pins webview overlays at z 2): patch 97 lifts a modal's webview layer to 2541. 14/14 click checks pass in the throwaway with the extension built in. Not installed; not promoted.
- 2026-11-28 Gully: review round 1 (independent reviewer): fixed shortcuts blocked inside the window, Ctrl+W/commands acting on the floating file from the main area, empty split left in the floating part, Settings and floating sharing one part and one remembered size/position, focus stolen on close, aria-modal; resolver: stale ~/.claude/sessions files (dead pids), agent under a shell wrapper, any `node` counted as an agent, leading dots stripped, directories accepted, file:// %20, Codex rollout without @chat, tmux target parsing of names; extension: known extensions for bare names, terminal creation name, newest click wins, 20 s timeout, no /mnt assumption, extensionKind ui. Click test 15/15, resolver tests 7/7, scanner 13/13. src-copy removed (patch 97 is the record).
- 2026-11-28 Gully: installed by Quill. The reopen step skipped Erik's window because my throwaway was still open (same start time); Quill reopened it from the Desktop shortcut 08:35, 8 tabs back. Lesson added to project-run lessons.md. Throwaway stopped.
- 2026-12-06 Finch v1.0 (Erik: screenshots and recordings should show in the chat as [Image 1] / [Recording 1]): the scanner also links `[Image N]` and `[Recording N]` (not Claude Code's own `[Image #1]`); resolve.py looks the name up in ~/.local/state/screen/refs/<tmux session>.json, written by the screen tools (~/agent-editor/tools/claude-code/screen). Scanner 15/15, resolver tests pass. Copied into the installed editor's local.file-popup; extension.js is live after the next editor start.
- 2026-12-06 Finch v1.0 (Erik: pasted-picture chips [Image #N] open in the popup; then: open with a plain click, wheel zoom and drag to move, Alt opens a ring of tools to explain or edit, ring styled like Tangerine's file wheel): resolve.py resolves `[Image #N]` to Claude Code's saved paste (/tmp/claude-<uid>/<project>/<chat id>/images/N.png, saved on paste, sent or not); scanner links it (16/16). Installed; editor restarted via editor-restart. Mockup for the next part: docs/mockups/image-viewer.html (src-image-viewer.html, build-image-viewer.sh): plain click open, wheel zoom at pointer, drag pan, double-click fit, Alt ring (Draw, Arrow, Box, Text, Blur, Crop, Copy, Send into the agent's input box), options for trigger, look, hover colour, wheel. Waiting for Erik's picks before building.
- 2026-12-06 Finch v1.0 (Erik: plain click, wheel zoom, drag; then "we don't need the edit part for now"): built without the tool ring. Patch 99 now also carries terminalLinkManager.ts (picture and recording names `[Image #N]`, `[Image N]`, `[Recording N]` open with a plain click) and terminalLink.ts (always drawn as links). filePanel.ts: pictures get their own viewer (PIC_JS/PIC_CSS): wheel zoom at the pointer, drag or wheel-hold to move, double-click to fit, refits on card resize until the user zooms or moves; img max-width:none (the webview's default CSS capped it). Throwaway: opens fitted, wheel → 48% at the pointer, drag moves (pic-*.png). Plain click not proven in the throwaway (CDP clicks did not activate even Ctrl links there); installed 2026-12-06 ~02:30 with package.py --source ... --restart.
- 2026-12-06 ~02:40 Finch v1.0 (Erik: "see every file an agent works with in a window: md, html, pdf, all types"): installed. Every extension-provided terminal link (the file names, pictures and recordings an agent's chat shows) opens with a plain click, tip without "ctrl + click" (terminalLinkManager.ts, terminalLink.ts in patch 99). filePanel.ts: PDFs via pdf.js 4.10.38 (Apache-2.0, extension/pdfjs, loaded as blobs from the extension folder; pages fit the width, draw on scroll, Ctrl/Alt+wheel zoom, double-click fit), CSV/TSV as a table (quotes handled, 5000 rows). Agent Files sidebar clicks open in the file panel first (agentFiles.open). Throwaway: PDF page drawn, CSV table correct, Markdown still renders (a first build had broken VIEW_JS with unescaped newlines; now every page script is parse-checked before a build). Open: Word/Excel/PowerPoint (no converter on this PC); plain click not provable in the throwaway (CDP clicks do not activate links there).
- 2026-12-06 ~03:00 Finch v1.0 (Erik: open at the size he showed, nicer video player, double-click expands smoothly): installed. Every card opens next to the click at the last size the user resized a card to (localStorage agentEditor.filePanel.size, 800 x 520 at first; no more docking under the pin note); expand/restore glides 260 ms (class afc-anim, left/top/width/height transitions); videos get VIDEO_JS/CSS (play, time, seek with buffered part, speed 1/1.5/2/0.5x, sound, the bar fades after 2 s of rest while playing, Space/K, arrows ±5 s, M). Throwaway: md and mp4 opened at 800x520, expand to the editor area and back, glide spread over ~8 frames (frame diffs), player screenshot checked. Test steps: source-build/tools/canvas-test/filewindow-steps.mjs.

## Change by Juniper v1.0 (agent-shortcuts), 2026-12-20

`[Image #N]` in Codex chats opens too: `extension.js` asks the editor first (`agentEditor.pastedPicture`), `resolve.py` finds sent pictures in the Codex chat record (`codex_picture`). Tests: `tests/test_resolve.py`, and the click test in `agent-shortcuts/tests/keys-e2e.mjs`.

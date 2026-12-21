# browser-slots

Agent: Axel v1.0 · Started: 2026-12-20 · Folder: `redesign/mockups/browser-slots`

## Start here (for the project agent)

You are Axel v1.0, the agent for this project only. Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

A BROWSERS section in the Agent Sessions side panel: park a browser window in a numbered slot, expand it back with a smooth animation

## Questions and answers

- Q1:

## Decisions

- D1:

## Plan

- Architecture:
- Budget (time per run, peak memory, idle cost, how often):
- Tests (rungs from testing.md):

## Files outside this folder

Anything this project put elsewhere (symlinks, configs, installed copies), so cleanup and other PCs can find it.

-

## Test results

| Rung | Result | Numbers |
| --- | --- | --- |

## Open items

-

## Log

- 2026-12-20: project started.

## Decisions (2026-12-20)

- Erik's picks, read off his mockup window: slots **small**, opening **glide**, an open browser **keeps its slot**, **one empty slot** waits. "Exactly like the HTML." Also: "separate browsers" = pull one out of the shared window into its own.
- D1 The section lives in the editor's own source, not in the agent-files extension: an extension page cannot draw outside its frame, so the grow animation could not leave it.
- D2 The real window is what moves (transform + clip), with the browser's picture standing in, since a native window cannot scale.
- D3 A slot shows the page without the browser's toolbar, as in the mockup.
- D4 A tab dropped anywhere outside its row becomes a separate window; dropped on the side bar it goes into a slot.

## Files outside this folder

- `~/agent-editor/build/work/vscodium/vscode/src/vs/workbench/contrib/agentEditor/browser/browserSlots.ts` + `media/browserSlots.css` (new), `agentBrowser.ts`; small hooks in `editorParts.ts`, `modalEditorPart.ts`, `editorGroupFinder.ts`, `editorGroupsService.ts`, `platform/editor/common/editor.ts`, `agentEditorBrowser.ts`. All in `source-build/patches/98-agent-browser.patch`.
- `browser/host/ChromeHost.cs`: a picture comes with its page title.
- Tests: `source-build/tools/canvas-test/browser-slots-check.mjs` (real mouse input, parts basic/tabs/windows/edge), `browser-slots-steps.mjs` (motion-check).

## Known limits

- R2 Picture of a real page in a slot: not seen yet; the hidden test desktop draws no pages (visibilityState hidden, 0 frames). Look at it on the live screen.
- R1 After an editor restart the slots start empty: the browser restores its windows on the browser canvas, as before this feature.

## Log

- 2026-12-20 22:05: installed. Tests: basic, tabs, windows, review, edge parts all pass. Independent review: 10 findings, all fixed.
- 2026-12-20 22:28: round 2 installed (Erik): a tab carries the browser itself (was a small label, unlike the mockup), the empty row takes all browsers of the window, the row beside the tabs is see-through.
- 2026-12-20 23:17: round 3 installed (Erik): one outline in one colour (the columns' edge layer only), no lit resize handles, the real page follows a resize, short moves clip the window instead of hiding it (ChromeHost `Veil`), the zoom bubble after a resize is kept away (`ZoomBubble`). Lesson: `classList.remove` of a missing class still fires the overlay watcher: an endless sync loop froze the test editor.
- Open: PowerShell hangs on this PC since about 22:40 (install was done with taskkill + robocopy). Defender quarantined DeskRun.exe (23:15) and earlier a ChromeHost.exe copy (21:20), `Behavior:Win32/DefenseEvasion.A!ml`: not restored, Erik decides. throwaway.sh with FAST_DESKTOP would rebuild DeskRun.exe: do not run it before that.
- 2026-12-20 23:53: plus button fixed and installed (a press on it started a window drag that took its click); a browser out of sight is hidden only after 10 s (a drag over 1.5 s came back blank). Seen on the user's screen: the plus opened a second browser, a real page's picture shows in the slot (closes R2).
- Open: dragging the browser by its own top bar (Chromium's tab strip) shows Windows' white drag frame and the floating window does not follow (`drag`/`dragend` only move canvas cards, not tiles).
- 2026-12-20 23:59: joining installed: a browser window dropped on another one's tab row (by its tab or its empty row) becomes a tab there; a tab-shaped mark shows where, the carried window is see-through. Seen working on the user's screen. The user wants the mark's look closer to the yellow outline of a dragged agent tab (agent-drop.js).
- 2026-12-21 00:05: installed: one folder-tab outline for joining browsers (same as agent tabs), agent tabs keep that shape over the tab row (no-drag while a tab is dragged). Lesson: editor-restart --ask-only skips agents it sees as idle, also one inside a long shell command: message them directly. Edited, not built yet: into another window a browser always lands after the last tab (no slim mark).
- 2026-12-21 (Erik): the slim yellow mark goes (screenshot 00-05-54), carried browser at 50% instead of 35%. Edited, waits for Kestrel's speed runs to build and install.
- 2026-12-21 00:55: installed: no slim mark over another window (always the full tab shape), carried browser at 50%. Not seen in a real drag yet.
- Open: Ash saw the browser window draw wrongly before this restart (picture only in the top left, no address bar). Cause unknown; look at tile picture / native window placement (`veiled`, `live`).
- 2026-12-21 04:42 (Erik: "the browser keeps getting closed, the hitbox is loose"): it was parked, not closed: the whole side bar was the drop area. Now only the slots (`bar` in browserSlots.ts). Escape and a middle click no longer close a browser window; a slot's x needs a full click. Tested live with the real mouse: let go over Sessions = stays, on slot 1 = parked, click = back.
- 2026-12-21 04:58 (Erik, via Velvet): page zoom glides (agent-panel `zoomkeys.js` -> `fitzoom.js`), the zoom box is hidden by its measured size (ChromeHost `IsZoomBubble`: 312 x 65). 37 live pictures: no box; address suggestions still show. Lesson: the browser goes on running an extension's old worker after its files (and version) change: rename `worker-N.js`.

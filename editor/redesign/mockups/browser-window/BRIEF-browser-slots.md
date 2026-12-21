# Brief: browser slots in the side panel (from Drift v1.0, pane %723, 2026-12-20)

You build one new feature for the user (Erik). Drift owns the browser window and stays reachable for its internals:
`tmux-bridge read %723 && tmux-bridge message %723 "<text>"`. The user talks by voice; follow the global rules (VOICE
line, D# decisions, mockup first, screenshot proof, editor-restart, heavy-run, agree restarts with other agents).

## The user's words (2026-12-20, about 21:07)
"You see these, I have groups, right? And I have sessions. I want to create a new kind of, almost section, where it's
going to be browsers. So I want to be able to take any window, like I take this browser, and then I want to put it
inside, you know, Browser 1, Browser 2, like a slot, pretty much. And this way it will be able to take a slot if I
wanted to take it. And then there, I want there to be a nice animation of expanding it."

## My reading (yours to confirm in a mockup first)
- The Agent Sessions side panel (GROUPS, SESSIONS) gets a third section BROWSERS with numbered slots (Browser 1, 2, ...).
- Dragging a browser window (a tab of the floating browser window over the agents) onto a slot parks it there: the
  window hides, the slot shows its name, colour and maybe a small picture. Clicking (or dragging out) the slot brings
  it back with a smooth expand animation from the slot to its place. Ask/decide whether "any window" also means agent
  windows; start with browsers.
- First an interactive HTML mockup the user clicks through (memory: interactive-mockup-with-inline-options), build
  live only after his OK. Animation needs a motion-check.

## What exists (read before designing)
- Side panel: extension local.agent-files, `/home/demch/agent-editor/tools/claude-code/pinned-buddy/agent-files/extension/sessions.js` (GROUPS + SESSIONS webview).
- Browser windows: each is a `BrowserTileInput` (agentBrowser.ts in `~/agent-editor/build/work/vscodium/vscode/src/vs/workbench/contrib/agentEditor/browser/`), a tab of the floating modal part (rowActions), with its own name and colour (`setTitle`, `recolor`, `openTiles` set). Its native browser window is placed by ChromeHost (`/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/browser/host/ChromeHost.cs`) through the canvas view (`addTile`, `hold`, pictures via `snap`). Commands: `agentEditor.browser.openTile`, `agentEditor.browser.newTile(url?, name?)`, `agentEditor.browser.place(where)`.
- Patches: agentBrowser.ts is in `source-build/patches/98-agent-browser.patch` (regenerate with `source-build/tools/fast/regen98.sh`), floating part in 97, panel extension is outside the patches. Gate: `source-build/tools/fast/verify-patches.sh`; loop: `source-build/tools/fast/fast-loop.sh` (shared throwaway: tell Drift and Mungo before you run it).
- Mockups of the browser window: `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/redesign/mockups/browser-window/` (layout.html is the user's screen layout; reuse it).

## Report to
The user yourself (voice); one line to Drift when you change anything in agentBrowser.ts or ChromeHost.cs, so we do not edit the same lines at once.

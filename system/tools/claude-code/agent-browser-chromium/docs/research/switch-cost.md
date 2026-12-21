# Switch cost: agent sessions page and browser page

Read-only research, 2026-11-19. Source tree: `~/agent-editor/build/work/vscodium/vscode/src/vs` (paths below are relative to it unless absolute). Nothing was measured; claims marked "unverified" are inferences from code.

## 1. Code path

### Entering the browser page (`agentEditor.browser.open`, `workbench/contrib/agentEditor/browser/agentBrowser.ts:92-136`)
- `page.hideSideBar()` (:100 for Chrome/Chromium mode, :113 for the built-in browser) calls `layout.setPartHidden(true, Parts.SIDEBAR_PART)` (:557-561). That is a full workbench relayout.
- `group.openEditor(tab)` and `groups.activateGroup(group)`, then the command `agentEditor.maximizePages` (:110 / :121).
- `workbench/contrib/agentEditor/browser/maximizePages.ts:30-55` `showPages` calls `EditorPart.maximizeGroups(pages)` (`workbench/browser/parts/editor/editorPart.ts:504-511`). If a group is already maximized it first runs `unmaximizeGroup()`, which is `gridview.exitMaximizedView()` (`base/browser/ui/grid/gridview.ts:1598`). Then `gridview.maximizeView(first, rest)` (`gridview.ts:1548`) hides every other leaf.
- Glide: `maximizePages.ts:24` `DURATION = 120`. It runs only when 2 or more page groups are shown. It calls `resizeMaximizedGroup` (`editorPart.ts:514`) on every rAF frame.
- `BrowserPage.update` runs in a microtask (`agentBrowser.ts:568-591`). It toggles CSS classes on every group (a loop over all groups, cheap) and hides the side bar if it is still visible.
- Chromium window:
  - `BrowserEditor.layout` (`workbench/contrib/browserView/electron-browser/browserEditor.ts:671-732`) sends IPC to main.
  - `platform/browserView/electron-main/browserView.ts:699-705` calls `ChromeHost.start` (a no-op after the first call) and `ChromeHost.bounds`.
  - `platform/browserView/electron-main/agentEditorBrowser.ts:278-281` writes `{"op":"bounds",...}` to the helper's stdin.
  - Visibility goes `browserView.ts:755-757` → `ChromeHost.setVisible` (`agentEditorBrowser.ts:296-299`) → `{"op":"show"|"hide"}`.
  - The helper is spawned once per view (`agentEditorBrowser.ts:217`), not per switch.
- Helper side (`/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/browser/host/ChromeHost.cs`):
  - The op switch is at :624-628.
  - `Fit()` (:288-307) calls `SetWindowPos` with `SWP_ASYNCWINDOWPOS`. It hides the window when the page area is a sliver (`Rules.IsCollapsed`).
  - `Show()` (:477-482) calls `ShowWindow` with `SW_SHOWNA` or `SW_HIDE`, plus owned popups.

### Leaving (Agent Sessions icon on the activity bar)
1. The view container opens and the side bar becomes visible. That is relayout #1.
2. `onDidPaneCompositeOpen` (`agentBrowser.ts:542-555`) calls `part.maximizeGroups(agents)`:
   - `exitMaximizedView` restores all groups, including the browser and pages (relayout #2).
   - `maximizeView` then hides the browser and pages again (relayout #3).
3. The microtask `update` logs `Agent Browser: page left, drawn in N ms` (:584-586). It only does this when this code had hidden the side bar.

## 2. Steps that scale with terminals or groups, and anything blocking
- **F1:** `splitview.setViewVisible` (`base/browser/ui/splitview/splitview.ts:808-819`) runs `distributeEmptySpace` and `layoutViews()` on every call. `gridview.setChildVisible` (`gridview.ts:626`) calls it once per child, both in `hideAllViewsBut` and in `restoreViewsInReverseOrder`. One maximize or unmaximize therefore lays out all sibling groups N times, which is O(N²) group layouts.
- **F2:** each terminal editor layout goes `TerminalEditor.layout` (`workbench/contrib/terminal/browser/terminalEditor.ts:163-169`) → `TerminalInstance.layout` (`terminalInstance.ts:2038-2056`) → `_evaluateColsAndRows` → `_resize()`.
- **F3:** unhiding a group runs `EditorGroupView.setVisible` (`editorGroupView.ts:900`) → `TerminalEditor.setVisible` (`terminalEditor.ts:172-175`) → `TerminalInstance.setVisible(true)` (`terminalInstance.ts:1449-1461`). That calls `flush()` and then `_resize()` unconditionally.
- **F4:** nothing on the path skips a resize when the size is unchanged.
  - `_resize` (`terminalInstance.ts:2077-2118`) always calls `debouncer.resize`.
  - On the visible path (`terminalResizeDebouncer.ts:89-96`, `ResizeThrottleDelay = 100` at :16), the first size is applied immediately and the last size 100 ms later.
  - That goes `_updatePtyDimensions` (`terminalInstance.ts:2121-2129`) → `TerminalProcessManager.setDimensions` (`terminalProcessManager.ts:607-621`, pty host IPC) → `node-pty.resize` (`platform/terminal/node/terminalProcess.ts:541-566`).
- **F5:** the per-switch path has no process spawn, no PowerShell and no synchronous IPC. Helper messages are fire-and-forget stdin lines. Timers involved:
  - the 120 ms glide (multi-page only)
  - the 150 ms `setTimeout` in `PagesLayout.again` (`maximizePages.ts:~88`, only when a group is added or removed)
  - the `setTimeout` in `onDidChangeGroupMaximized` (`maximizePages.ts:~80`)
  - the 100 ms resize throttle

## 3. Are hidden terminals resized behind the browser page?
- While the browser page is shown, terminal groups are hidden grid leaves of size 0. `TerminalInstance.layout` returns early on width or height ≤ 0 (`terminalInstance.ts:2045`), so side-bar changes while on the browser page do not resize them.
- The leave path is the problem:
  - `exitMaximizedView` first lays each terminal out at its un-maximized size, with the browser and page columns present.
  - `maximizeView` then lays it out at full width, and the side bar takes width as well.
  - Each step can change cols, and the first resize is sent to the pty immediately.
- Likely result (unverified): every agent's tmux client gets 2 SIGWINCH redraws per switch, for each of the N terminals.
- Even when cols do not change, a pty resize IPC is sent per terminal. On Linux, a same-size `TIOCSWINSZ` sends no SIGWINCH. Whether ConPTY or `wsl.exe` forwards a same-size resize as a redraw is unverified.

## 4. Existing timing logs and how to measure
Renderer log:
- `Agent Browser: page shown in N ms` (`agentBrowser.ts:124`)
- `Agent Browser: page opened and drawn in N ms ...` (:134)
- `Agent Browser: page left, drawn in N ms` (:586)
- `Agent Browser: tab shown|new tab shown, drawn in N ms` (:660)

Main log: `ChromeHost: <event> [hwnd] [in N ms]` (`agentEditorBrowser.ts:240`).

Nothing counts terminal resizes. To measure:
- Set the terminal log level to Trace and count `node-pty.IPty#resize` lines (`terminalProcess.ts:561`) per switch with 10 terminals open.
- In tmux, `set-hook -g client-resized 'run "echo >> /tmp/rs"'` counts redraws per switch.
- A DevTools Performance recording of one switch shows the O(N²) `layoutViews` cost.
- Compare the `page left, drawn in` time at 1, 5 and 15 terminals to get the scaling.

## 5. Ranked changes
| # | Change | Where | Expected gain | Risk |
|---|---|---|---|---|
| A1 | Skip the resize when cols and rows equal the last size sent to the pty | `TerminalInstance._resize` or `TerminalResizeDebouncer.resize` | High: removes redundant pty IPC and SIGWINCH for every terminal on every switch | Low: small patch to upstream code |
| A2 | Leave the browser page without unmaximize then re-maximize. Swap the maximized set directly: a new gridview method that unhides the agent leaves and hides the browser leaf, then lays out once | `gridview.ts`, `editorPart.maximizeGroups`, `agentBrowser.ts:542-555` | High: each terminal gets one layout at its final size, with no intermediate cols | Medium: grid internals, saved sizes |
| A3 | Set child visibility without layout, then call `layoutViews()` once per splitview | `gridview.ts` `hideAllViewsBut` / `restoreViewsInReverseOrder`, `splitview.ts:808` | Medium-high: O(N²) becomes O(N) | Low |
| A4 | Apply the side bar show and the group swap in one layout pass on leave, so terminals never see the intermediate width | `agentBrowser.ts:542-591` | Medium | Low |
| A5 | Alternative to A2/A3: show the browser page as an overlay above the untouched grid, so terminals never relayout | `agentBrowser.ts`, `maximizePages.ts` | Medium-high | Medium: larger design change |
| A6 | No glide when the browser page is part of the shown set. This avoids about 7 `bounds` messages and a `SetWindowPos` per frame | `maximizePages.ts:30-55` | Low | Low |
| A7 | No change needed: the Chromium window is already kept warm and only shown or hidden | `ChromeHost.cs:477-482` | - | - |

Not checked: whether the Agent Sessions side-bar view is a webview that re-renders when the side bar is shown. The agent-files extension's `package.json` was not found.

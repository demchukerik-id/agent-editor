# Layout restore after leaving the browser page

Read-only research, 2026-11-19. Paths are relative to `~/agent-editor/build/work/vscodium/vscode/src/vs/` unless absolute.

Bug: the agent page has the activity bar, the side bar with Agent Sessions (~170 px) and three agent terminal columns. After going to the browser page and back, the side bar is a sliver and the columns start at the left edge with different widths.

## 1. What the browser page does on enter and on leave

### Enter (`agentEditor.browser.open`, `workbench/contrib/agentEditor/browser/agentBrowser.ts:89-130`)

- F1 `page?.hideSideBar()` (`agentBrowser.ts:113`, and `:101` for the Chrome engine) calls `BrowserPage.hideSideBar()` (`agentBrowser.ts:518-523`). That calls `layout.setPartHidden(true, Parts.SIDEBAR_PART)` through `setSideBarHidden` (`:557-561`). The only thing saved is the flag `hidSideBar = true`. The side bar width is not saved.
- F2 `agentEditor.maximizePages` (`agentBrowser.ts:110,121`) runs `showPages` (`workbench/contrib/agentEditor/browser/maximizePages.ts:30-56`). That calls `part.maximizeGroups(pages)` (`workbench/browser/parts/editor/editorPart.ts:504-511`), which is `gridWidget.maximizeView(groups[0], groups.slice(1))` (`base/browser/ui/grid/gridview.ts:1548-1596`). Every other column is hidden inside the grid with `setChildVisible(i, false)`. Nothing is moved or joined, and no group sizes are saved by our code. Gridview keeps only the set of visible nodes (`maximizedVisibleNodes`), and splitview keeps each hidden view's cached size.
- F3 The first open creates the browser group with `mainPart.addGroup(mainPart.activeGroup, direction)` and locks it (`workbench/contrib/browserView/electron-browser/browserViewWorkbenchService.ts:311-320`). The group id is stored under `BrowserGroupStorageKey` (WORKSPACE). This split takes about half of the active agent column, permanently. Even a perfect un-maximize returns to four columns with the browser column visible, not the user's three original columns.

### Leave

There is no leave command. `update()` (`agentBrowser.ts:569-589`) runs once per task as a microtask (`sideBar.schedule`, `:590`). It is triggered by `onDidChangeGroupMaximized`, `onDidAddGroup`, `onDidRemoveGroup`, `onDidActivateGroup` and `onDidActiveEditorChange` (`:591`), plus profile storage changes (`:605`).

- The page counts as shown when `part.count === 1 || (part.hasMaximizedGroup() && part.isGroupMaximized(browser))` (`:582`). The patched `isGroupMaximized` treats any group visible during a maximize as maximized (`editorPart.ts:498-501`).
- When the page is not shown and `hidSideBar` is set, the side bar is shown again with `setSideBarHidden(false)` (`:585-588`). That calls the workbench's `setSideBarHidden` (`workbench/browser/layout.ts:1950-1983`), then `workbenchGrid.setViewVisible(sideBarPartView, true)`. The width comes back only from the workbench grid's own cached visible size.
- The docs row "side bar back after a 250 ms delay" (`/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/browser/design/top-panel.md:35`) is the old behaviour. The code now restores in the same task. Line 50 of that file records that the restore path was never measured.
- If the user shows or hides the side bar while the page is shown, the `onDidChangePartVisibility` listener clears `hidSideBar` (`agentBrowser.ts:663-667`). After that our code never restores it.
- Column sizes are never saved or restored by our code. They come back only through `exitMaximizedView()` (`gridview.ts:1598-1620`), which makes views visible again in reverse order with their cached splitview sizes.

## 2. Why the side bar and column widths do not come back

### Leave paths

| # | Path | What runs | Side bar | Column widths |
|---|---|---|---|---|
| L1 | Click the Agent Sessions icon (activity bar) | VS Code opens the side bar itself because it was hidden. That is a visibility change while `changing` is false, so `hidSideBar` is cleared (`agentBrowser.ts:663-667`). Then `onDidPaneCompositeOpen` (`:542-556`) calls `part.maximizeGroups(agents)` for every group that is not the browser or a page. | Shown by VS Code, not by our restore. Width = workbench cache. | Not restored. The agents page is another maximized view with the browser column hidden (`gridview.ts:1576-1590`). The browser column's width is spread over the visible agent columns, so widths differ. This matches screenshot 2. |
| L2 | Click or focus a hidden agent group (Ctrl+1..9, focus commands, an agent opening a tab there) | `activateGroup` then `doRestoreGroup`. If a group is maximized and this group is not, `unmaximizeGroup()` then `exitMaximizedView()` run (`editorPart.ts:794-796`). | Restored by `update()` in the next microtask, after the grid change. | Cached sizes are reapplied while the editor part is still wide (no side bar). When the side bar returns in the microtask, the editor part shrinks by the side bar width and the splitview spreads the loss across the columns. The browser column also stays visible (F3). |
| L3 | Close the last browser tab | `onDidCloseEditor` calls `groups.removeGroup(group)` (`agentBrowser.ts:670-676`). Gridview exits maximize on remove. `PagesLayout.again` re-runs `showPages` 150 ms later if pages were shown (`maximizePages.ts:77-90`). | Restored by `update()` (`part.count`/maximize change). | The removed column's width goes to its neighbour in the splitview, not back to the column it was cut from. |
| L4 | Switch to another page tab (Voice Library, Agents, Dictations, Colony) | `showPages` maximizes the page set (`maximizePages.ts:30-35`). If the browser is not among them, it is not shown. | Restored by `update()`. | Not the agent layout. It is the pages' maximized view. |
| L5 | Keyboard or Unmaximize command (`workbench.action.toggleMaximizeEditorGroup` and similar) | `unmaximizeGroup` then `exitMaximizedView`, same as L2. `PagesLayout` sees a layout given back with no group change and ends the pages (`maximizePages.ts:66-74`). | Same as L2. | Same as L2. |
| L6 | Click a terminal tab of a visible agent group | Not possible while the browser page is shown, because agent groups are hidden. Once on the agents page (L1), clicking a tab activates a group that already counts as maximized (`editorPart.ts:794`, patched `isGroupMaximized`), so nothing changes. | none | none |

### Causes

- C1 The side bar width is never saved. It relies on the workbench grid cache, and nothing re-sets it if the grid squeezed it.
- C2 Column sizes are never saved. Exact widths depend on gridview cached sizes, which only survive the L2/L5 path and then get redistributed when the side bar returns after the un-maximize (order: grid first, side bar in a later microtask).
- C3 L1, the most likely path in the screenshot, never un-maximizes. It builds a second maximized view without the browser column, so the widths are the hidden view's leftovers spread over the visible ones.
- C4 L1 clears `hidSideBar` through the user-change listener. So our restore path never runs there.
- C5 The browser group was split off an agent column (F3). The pre-browser 3-column widths no longer exist in the grid. Only a snapshot taken before the first open can return them.
- C6 (Hypothesis, not verified without running the editor.) The side bar sliver: after L1 the side bar returns at its cached width (~170, VS Code's minimum). Then `maximizeGroups(agents)` makes three agent columns visible at their minimum widths. The workbench grid squeezes the side bar to fit.

## 3. VS Code APIs and the minimal fix

### APIs that exist

- `IWorkbenchLayoutService.getSize(Parts.SIDEBAR_PART)` and `setSize(Parts.SIDEBAR_PART, size)`: `workbench/browser/layout.ts:1823-1829`, interface `workbench/services/layout/browser/layoutService.ts:703-708`. `setSize` is `workbenchGrid.resizeView`. Also `isVisible(Parts.SIDEBAR_PART)`.
- `part.getSize(group)` and `part.setSize(group, size)` on the editor part, and `IEditorGroupsService.getSize/setSize` (used in `evenColumns.ts:51,63`).
- `part.resizeMaximizedGroup(group, size)` (`editorPart.ts:513-516`). It resizes with `keepMaximized = true` (`base/browser/ui/grid/grid.ts:543-546`, `gridview.ts:1436-1439`), so it works during `maximizeGroups`. Plain `setSize` ends a maximized view (`gridview.ts:1437`).
- `IEditorGroupsService.getLayout()` and `applyLayout()` save and apply relative sizes. Avoid `applyLayout` here: it rebuilds the grid, reuses groups in order and merges extra groups, so it can move or merge the locked browser group. The agent-tabs extension already uses `vscode.getEditorLayout/setEditorLayout` (`~/agent-editor/tools/bridge/windows/agent-tabs/core.js:93,224`) for other purposes, so mixing them would also risk fights.

### Minimal fix (only `agentBrowser.ts`, class `BrowserPage`)

1. Snapshot on enter, inside `hideSideBar()` (`agentBrowser.ts:518`), before the side bar is hidden and before `maximizePages`. Save:
   - side bar visible: `layout.isVisible(SIDEBAR_PART)`
   - side bar width: `layout.getSize(SIDEBAR_PART).width`
   - `Map<groupId, {width, height}>` from `part.getSize(g)` for every group that is visible now: `part.getGroups(GroupsOrder.GRID_APPEARANCE)`, filtered by visible when a maximize is active.

   Take it only when no snapshot is held, so re-entering (re-maximize in one task) does not overwrite the good snapshot. For F3/C5, take it before `workbench.action.browser.open` creates the group. `hideSideBar()` already runs before that at `:113`.
2. Restore on every leave path, from one function. Call it from `update()` when `!shown` and a snapshot exists (`:583-589`), and from the `onDidPaneCompositeOpen` handler right after `maximizeGroups(agents)` (`:552-553`). Do not tie it to `hidSideBar` (C4). Order:
   - side bar: if it was visible, `setSideBarHidden(false)`, then `layout.setSize(SIDEBAR_PART, { width: saved, height: current })`.
   - groups, left to right, every saved group still present except the last one (the last gets what is left, as in `evenColumns.ts:48-50`): `part.hasMaximizedGroup() ? part.resizeMaximizedGroup(g, size) : part.setSize(g, size)`.
   - clear the snapshot.

   Running it after the side bar comes back fixes C2. Running it on the L1 path fixes C3. Running the side bar `setSize` fixes C1 and C6.
3. If the user moves a sash or toggles the side bar while the page is shown, drop the snapshot, as `hidSideBar` is dropped today (`:663-667`). That respects the user's own changes.

Optional, not required for exact widths: keep the browser column hidden after leaving (end the maximize with the browser column made invisible instead of visible). That way the 3-column view matches the snapshot without depending on the agents-page maximize.

## 4. Other agents' recent work on these files

- `git status` in the tree: the whole `workbench/contrib/agentEditor/` folder is untracked (`??`), with no git baseline. Modified (`M`) core files that matter here: `editorPart.ts` (+24 lines: `maximizeGroups`, `resizeMaximizedGroup`, patched `isGroupMaximized`, no expand on click), `grid.ts`/`gridview.ts` (`keepMaximized`) and `layout.ts` (restore an extension viewlet instead of Explorer).
- mtimes: all of the above, including `agentBrowser.ts`, `maximizePages.ts` and `evenColumns.ts`, are 2026-11-19 22:12:13. The same second suggests one copy or sync, not hand edits. Checked at 23:47.
- Outside the tree, edited today:
  - `~/agent-editor/tools/bridge/windows/agent-tabs/core.js` and `test-core.js` at 22:20
  - `/mnt/c/Users/demch/OneDrive/Desktop/claude code/pinned-buddy/agent-files/extension/extension.js`, `sessions.js` and `package.json` at 22:24. `extension.js:335` has a 2026-11-19 comment about removing empty columns and keeping the browser's locked group.
- The fix touches only `agentBrowser.ts`. Guts may be editing these files, so coordinate with Guts before writing to it.

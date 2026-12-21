# B8 core review — 2026-11-14

Six findings below should be resolved before installing this code into the working editor. This was one focused, read-only review of the applied source. Only this report was written. No build, editor, bridge request, measurement, or live browsing was run.

Paths below are relative to `/home/demch/agent-editor/build/work/vscodium/vscode/`.

## Findings, most severe first

### F1 · P1 — Wake recreates the original URL, not the saved current URL

Location: `src/vs/workbench/contrib/browserView/electron-browser/browserViewWorkbenchService.ts:440`; saved state: `src/vs/workbench/contrib/browserView/common/browserEditorInput.ts:115`.

The resolver closes over the original `data` and `createOptions`. `sleep()` saves the current URL into a new `_initialData` object, but the resolver never reads it. On resolve after sleep, lazy inputs use the original `data.url`; inputs created with `createBrowserView()` use `createOptions.initialUrl`, deliberately set to undefined at line 372.

Reproduce in normal use: agent opens its blank-first tab, navigates to Wikipedia, leaves it hidden for over six minutes, then reads it. The recreated view receives `about:blank`, not Wikipedia. A user-created tab navigated away from its initial address similarly goes back to its original address. This breaks wake and loses the current page/history.

Evidence: executed the exact sleep method and resolver body extracted from disk in a stub. Saved URL was `https://en.wikipedia.org/wiki/Computer`; recreation's `initialUrl` was `about:blank`. Main service `browserViewMainService.ts:486` loads precisely that supplied URL.

Fix direction: recreate from the input's current saved navigation state, including the explicit-create path, rather than its construction-time closure.

### F2 · P1 — Recent human use between timer ticks is missed, allowing immediate form loss

Location: `src/vs/workbench/contrib/agentEditor/browser/agentBrowser.ts:117`; destruction: `src/vs/workbench/contrib/browserView/common/browserEditorInput.ts:116` → `src/vs/workbench/contrib/browserView/common/browserView.ts:1094` → `src/vs/platform/browserView/electron-main/browserView.ts:1091`.

Human use updates `lastUsed` only when the once-a-minute sweep sees the input as a group's active editor. No activation, visibility, key, pointer, or navigation event updates it. The only other write is an agent CDP send (`mainThreadBrowsers.ts:165`). Disposing the view closes web contents with `waitForBeforeUnload: false`.

Reproduce in normal use: last sampled use at t=0; return to a tab at t=330 seconds, enter unsaved form text, switch away at t=350; t=360 sweep sees old `lastUsed=0` and destroys the page ten seconds after actual use. No unload confirmation protects the text.

Evidence: source search of all `lastUsed` writes plus execution of the exact sweep body with this schedule; `sleep()` was called. This is distinct from deliberately discarding a genuinely idle tab.

Fix direction: update actual human-use/visibility transitions, and protect non-discardable user state.

### F3 · P1 — User audio/calls are muted on hide and can be destroyed while still active

Location: `src/vs/platform/browserView/electron-main/browserView.ts:744`; sleep eligibility: `src/vs/workbench/contrib/agentEditor/browser/agentBrowser.ts:118`.

`setVisible(false)` unconditionally mutes every browser view, without distinguishing agent-managed tabs, ordinary user tabs, active audio, or capture. The sweep iterates every known tab and has no call/capture/ongoing-work protection before disposing it.

Reproduce in normal use: join a browser meeting or play audio, then switch to another tab to work. Incoming sound is muted immediately. If the call's tab stays inactive for over five to six minutes without agent CDP traffic, its view is disposed and the call ends. Being in a live call does not update `lastUsed`.

Evidence: executed the exact `setVisible` body with a user-view stub: hiding always called `setAudioMuted(true)`. Executed the sweep with a hidden user-owned active-capture model: it called `sleep()` regardless of those properties. This proves missing guards, not an end-to-end meeting test.

Fix direction: distinguish tabs eligible for automatic resource controls and exempt ongoing user media/capture work.

### F4 · P2 — Leaving Browser overrides a sidebar choice made by the user

Location: `src/vs/workbench/contrib/agentEditor/browser/agentBrowser.ts:96`–101.

`hidSideBar` remembers that this feature once hid the sidebar, but never observes subsequent user changes. It always shows the sidebar when Browser is left.

Reproduce in normal use: enter Browser with the sidebar visible, let it auto-hide, manually show it and then hide it, then switch back to a terminal. The sidebar is forcibly shown despite the user's final choice.

Evidence: executed the exact sidebar callback with those visibility transitions; its final call was `setPartHidden(false, SIDEBAR_PART)`.

Fix direction: track ownership of the automatic visibility change and relinquish restoration after a manual override.

### F5 · P2 — Sidebar reappears while Browser remains on screen when all remaining groups are pages

Location: `src/vs/workbench/contrib/agentEditor/browser/agentBrowser.ts:95`; `src/vs/workbench/browser/parts/editor/editorPart.ts:508`.

The sidebar predicate requires an active maximization state. `maximizeGroups()` clears maximization and declines to restore it when the page groups equal the total group count, even though those pages still occupy the window.

Reproduce in normal use: show Browser and another page with a terminal group hidden underneath, then close that terminal group. All remaining groups are pages. The page-layout refresh clears maximization, Browser stays visible, and the sidebar callback treats it as absent and restores the sidebar. The same condition applies with Browser as the only remaining group.

Evidence: executed the exact `maximizeGroups` body for two page groups and total count two; maximization became false. Checked the downstream sidebar predicate and its restore branch.

Fix direction: determine whether the browser page is actually displayed rather than requiring a hidden underlying group/maximization marker.

### F6 · P2 — First opening from an auxiliary window creates an undiscoverable browser group

Location: `src/vs/workbench/contrib/browserView/electron-browser/browserViewWorkbenchService.ts:312`,342; `src/vs/workbench/contrib/agentEditor/browser/agentBrowser.ts:43`.

Creation is relative to `editorGroupsService.activeGroup`, which can belong to an auxiliary editor window. `editorParts.ts:859` routes `addGroup` into that group's part. Subsequent lookup, however, checks only `mainPart`, both for group reuse and the Browser page command.

Reproduce in normal use: focus an auxiliary editor window before the first browser opening with default `sideGroup` placement. The browser group is created in that auxiliary part. Open another browser tab: lookup cannot find the stored group in `mainPart`, so another group is created. The Browser page command/sidebar logic also cannot find the first group.

Evidence: traced `addGroup` through `getPart(location).addGroup(...)` and compared creation/lookup paths. Source-derived, not exercised in a running editor.

Fix direction: align group creation, stored ownership, and lookup to the same editor part.

## Lower-priority findings

- L1 · `src/vs/platform/browserView/electron-main/agentEditorBrowser.ts:63,82`: permanently closed lite tabs leave their UUIDs in `liteViews`; disposal removes only contents IDs. Exact-source reproduction retained 1,000 UUIDs after 1,000 unique lite-tab disposal callbacks. Sleep/wake of the same ID does not grow this set, but open/close cycles do.
- L2 · `src/vs/workbench/contrib/agentEditor/browser/agentBrowser.ts:85,115,129`: `WorkbenchPhase.Eventually` constructs BrowserPage, injects the browser service, installs its listeners, and starts a minute interval in every workbench window, even if Browser was never opened. There is no lazy-open guard; no performance magnitude was measured.
- L3 · `src/vs/workbench/contrib/agentEditor/browser/agentBrowser.ts:117`: the group's active editor is treated as shown even if its entire group is hidden by another maximized page. That browser tab is refreshed forever and never sleeps while hidden, reducing the intended resource saving.

## Checks and limits

- All 25 applied hunks of `98-agent-browser.patch` match current source. All five `96-maximize-pages.patch` hunks match after accounting for the subsequent `98` import of `agentBrowser.js` in the shared contribution file.
- Lite request blocking is keyed by webContents ID, not applied to every tab in the shared session; no cross-tab lite leak found. Disposal clears current contents/emulation IDs; the tab-mode lifetime leak is L1.
- Agent-storage sessions retain their existing network-filter handler (`installSessionHooks(..., false)`), avoiding replacement by lite blocking. Consequence: lite blocking is not supplied for that storage scope; ordinary bridge opens use the normal browser scope.
- Bridge background opens explicitly pass `preserveFocus: true`; the core now pins inactive tabs and routes omitted/active placement through `getPreferredGroup`, while explicit group placements are retained. The old preview replacement path is addressed. A generic API caller passing only `background` without `preserveFocus` is outside that narrower bridge guarantee.
- Stored browser-group ownership avoids taking arbitrary locked terminal groups in the main part. The remaining auxiliary-part mismatch is F6.
- Browser-session UA/client-hint hooks are installed on BrowserSession instances, not the workbench session. Added hints are HTTPS-only, and device-emulated contents are exempt. No workbench/webview UA leak found.
- Download code now rejects no-gesture downloads, reserves in-progress destinations, releases reservations on completion, reports interruption, and retains notifications until close. Those existing corrections were not re-reported as failures.
- Model event stores, per-view interceptors, debugger sessions, and current contents-ID cleanup have disposal paths; no additional per-wake listener accumulation was established. This is a source review, not a heap measurement.
- The task/board supplies no original per-finding text for the previous B5 F1–F7/L1–L2 list. The current safeguards above were checked directly; this report does not claim a numbered certification of unavailable historical findings.
- Independent sidebar/grouping review agreed on F4–F6. Local exact-source reproductions confirmed F1–F5 and L1. No production files were changed and the running measurement was not touched.

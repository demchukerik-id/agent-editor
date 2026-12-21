# Browser page: top panel

Built for T26 (2026-11-15) after the reference `top-panel-reference.png`. Test editor only; not installed.

## What was built

| Part | How | Runs |
|---|---|---|
| Tab row | CSS on the browser group's own tab row (class `agent-browser-page` on that group only): rounded top corners, the active tab in the toolbar's color so it joins the toolbar, inactive tabs flat with a thin separator, tabs share the width and shrink together (240 px max, 48 px min), close button on the active tab and on hover | - |
| Tab-list button (far left) | small button added to the browser group's tab row | `workbench.action.browser.quickOpen` (the built-in list of browser tabs) |
| New-tab button `+` (after the last tab) | small button added after the tabs | `workbench.action.browser.newTab` |
| Back, forward, reload | the built-in navigation toolbar, round 32 px buttons | `workbench.action.browser.goBack` / `goForward` / `reload` |
| Address field | the built-in URL bar as a 32 px pill tinted from the theme; the site-info slot sits at its left and the favorite star at its right (both built in) | built-in favorite toggle `browser.toggleFavorite` |
| Account button | new action in the browser toolbar (account icon); opens a small menu: "Default profile (in use)" and "Separate accounts are coming" | `agentEditor.browser.account` |
| `⋮` menu | the built-in actions toolbar's overflow, now with the vertical-dots icon; holds history, find, zoom, developer tools, clear data, settings (the actions that are hidden by default) | the built-in actions |
| Show | an agent's `show` moves the tab into the browser group and opens the page | `agentEditor.browser.showTab <view id>` |
| Tabs | a tab in the browser group is always pinned, so a new tab never replaces the previous one (it did before) | - |

All colors are theme tokens (`--vscode-editorGroupHeader-tabsBackground`, `--vscode-editor-background`, `--vscode-tab-*`, `--vscode-foreground` mixed into the toolbar color for the pill).

## Differs from the picture, and why

- Tab row height is the editor's tab height (35 px), not 40 px: the editor computes the content height from it in code, so a CSS-only change would overlap the page by 5 px.
- No extension icons: extensions are not supported.
- Tabs show no close button when inactive and not hovered (the editor's rule; the picture shows close on every tab).
- The window buttons (minimize, maximize, close) stay in the editor's title bar above the tab row, not in the tab row.

## Transitions (renderer timings from the test editor log, "drawn" = the next frame after the change)

| Transition | Before | After |
|---|---|---|
| Browser page opened from the command to a drawn page with a focused address field | 23-31 ms to focus (T16, not measured to the drawn frame); the side bar was hidden 250 ms later in a second layout | first open after start 194 ms, then 80 ms; side bar hidden in the same layout pass |
| Switch between two loaded tabs | not measured | 4-16 ms (6 switches) |
| New tab to a drawn page | not measured | 3-35 ms (6 new tabs) |
| Leave the browser page | side bar back after a 250 ms delay | in the same task (no delay); not measured: the keyboard route to leave the page in the test editor was not reliable |

- The page glide of several pages is 120 ms (was 200 ms); a single page has no glide.
- No white flash was seen in the screenshots of tab switches; this was not checked frame by frame.

## Screenshots (test editor, 1936 x 1096, 100% zoom)

See `browser/design/shots/`: dark theme (the user's Mayukai Mono) and Light Modern, with 1, 4 and 12 tabs.

## Remeasured 2026-11-15 (T33, test editor, opened through the command)

| Transition | Result |
|---|---|
| First open after the editor starts | 141 ms to a drawn page with a focused address field (194 ms before); target 100 ms |
| Open again (warm) | 62 ms |
| Leave the browser page | not measured: in the test editor the side bar was already hidden, so the restore path did not run |

The first open is slower because the first browser view of a run creates its session in the main process (the
session setup, its client hint and download hooks) and the browser editor pane is created for the first time.
Warming it means creating the Default session at idle after startup: cheap in code (a few lines), but it costs
memory in every window where the browser is never opened, so it is not done.

Download notification: seen on screen (`shots/download-toast.png`): an OS notification "Browser - Downloaded
C:\Users\...\Downloads\toast-test.txt. Click to open the folder." after a real click on a download link.

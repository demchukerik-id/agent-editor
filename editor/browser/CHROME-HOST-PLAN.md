# Real Chrome in the browser page: editor-side plan (T38, read-only, 2026-11-15)

Paths are under `~/agent-editor/build/work/vscodium/vscode/src/vs`. Design choice O1 (re-parented Chrome window
in a child host of the editor window) is from CHROME-MODE.md; this file is what the editor side needs for it.

## 1. Where the editor already knows the window, the rectangle and the visibility

| Need | Where today | How the Chrome host gets it |
|---|---|---|
| Editor window handle | `platform/browserView/electron-main/browserView.ts`: `_currentWindow` (an `ICodeWindow` from `IWindowsMainService.getWindowById(windowId)`); its `win` is the Electron `BrowserWindow` | `win.getNativeWindowHandle()` (a Buffer holding the HWND), passed once to the helper as the parent |
| Page rectangle | renderer `workbench/contrib/browserView/electron-browser/browserEditor.ts` `layout()` computes the content box and calls `model.layout(IBrowserViewBounds)` (`windowId, x, y, width, height, zoomFactor`, CSS pixels in the window); main `BrowserView.layout()` applies it to the WebContentsView | the same call, routed to the host instead: main converts to physical pixels of the window's client area with `screen.dipToScreenRect(win, ...)` minus the client origin, and sends `bounds` to the helper |
| Page shown / hidden | `BrowserEditor.setEditorVisible()` -> model -> main `BrowserView.setVisible(visible)`; page switches and maximize-pages changes arrive here because the editor pane is shown or hidden | `show` / `hide` to the helper from the same place |
| Menus, quick input, dialogs over the page | `workbench/contrib/browserView/electron-browser/overlayManager.ts`: `BrowserOverlayManager.onDidChangeOverlayState` (menus, quick input, hovers, modal dialogs, notifications); `BrowserEditor` already hides the native view and shows a screenshot while an overlay intersects it | hide the Chrome host on the same signal, show it again after (a native child always paints over HTML) |
| Window minimize / restore / move | Windows hides and moves child windows with their parent by itself | nothing to send; refit on `WM_DPICHANGED` in the helper and on the editor's `layout()` |
| Agent Editor page state | `workbench/contrib/agentEditor/browser/agentBrowser.ts` (`BrowserPage`: page shown, side bar), `maximizePages.ts` | unchanged; they drive the same editor pane |

New code in the editor: a small `ChromeHostEditor` pane in the browser group (an empty pane that only reports its
rectangle and visibility through the paths above) and a main-process `ChromeHostMainService` that owns the helper.

## 2. The native helper

Recommendation: **a small C# console exe, compiled on the user's PC with the `csc.exe` of the .NET Framework that ships
with Windows** (`%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`), spoken to over stdin/stdout, one JSON per line.
- Not a node native addon: it must be rebuilt for every Electron ABI (43 today) with a C++ toolchain, and a cross-process
  `SetParent`/`SetWindowPos` that hangs would hang the editor's main process with it.
- Not PowerShell: hundreds of milliseconds per call, `Add-Type` compiles on every start, and no long-lived message loop.
- A separate process isolates hangs (it uses `SWP_ASYNCWINDOWPOS`), can watch the editor process and give Chrome back
  if the editor dies, and starts in tens of milliseconds. About 250 lines.

Messages (editor -> helper): `host {parent}` create the child host window inside the editor window; `launch {chrome, profileDir}`
or `attach {hwnd, pid}` (an existing window, after the user confirmed it); `bounds {x,y,width,height}` physical pixels;
`show`; `hide`; `focus`; `detach` (restore Chrome's saved parent, styles, placement); `quit`.
Events (helper -> editor): `attached {hwnd, ms}`, `detached`, `chrome-closed`, `error {step, text}`, `dpi {scale}`.
Never: reading Chrome data, remote-debugging flags, killing chrome.exe, `AttachThreadInput` left on.

## 3. What of patch 98 stays, and what the human side becomes

Stays: the Browser page and its command, the activity bar icon, maximize-pages and the side bar rule, the transitions,
and everything for agents (background views, the bridge, sleep, lite mode, the Agents account, client hints, downloads).
Changes for the human side: Chrome draws its own tab row, address bar, extension icons and profile card. Our tab row
(tab-list, +), pill toolbar and account card are not shown over a Chrome host; the browser group holds one host tab per
Chrome window (one per real Chrome profile). The account card becomes a launcher: Chrome's real profiles read
read-only from `Local State` (as CHROME-MODE.md says), choosing one opens or shows that profile's window. Our own
account registry stays for the built-in browser (Agents; existing named accounts kept, no new ones offered).

## 4. When hosting fails

A setting `agentEditor.browser.humanBrowser`: `chrome` (default once it works) or `builtin`. If Chrome is not found, the
attach fails or times out, or the DPI check refuses: the profile opens as an ordinary detached Chrome window, and the
page shows one line "Opened in Chrome" with two buttons: "Try again inside the editor" and "Use the built-in browser".
A Chrome window the helper loses (editor crash) stays a normal Chrome window; the helper restores it before exiting.

## 5. Steps

| # | Step | Build |
|---|---|---|
| 1 | Helper exe and its own standalone test against Codex's prototype window host (no editor) | none |
| 2 | `ChromeHostMainService` (helper process, Chrome discovery, launch per profile, events) + IPC methods | 1 |
| 3 | `ChromeHostEditor` pane: bounds/visibility/overlay hooks; launcher card from `Local State`; the setting | same build |
| 4 | Test editor: a throwaway Chrome profile only; DPI 100/125/150 %, menus over the page, minimize, page switching, focus/IME, close/crash | none |
| 5 | Fallback page and fixes from step 4 | 2 |
| 6 | Install with main-install.sh; Erik tries his real profiles | none |

## Written (T40, source only, not built)

- Setting `agentEditor.browser.humanBrowser`: `builtin` (default) or `chrome` (Windows).
- In `chrome` mode the Open Browser Page command shows one Chrome tab in the browser group (a browser view
  created with `chromeHost`); the group's tab row and our toolbar are hidden for it. The main-process view keeps
  its own page hidden and drives `ChromeHost.exe` (`agentEditorBrowser.ts` `ChromeHost`): `host` with the window
  handle and editor pid, `launch` with Chrome from Program Files / LOCALAPPDATA and the last used profile
  directory (`agent-browser-chrome.json` in user data, default `Default`), then `bounds` (DIP x display scale) from
  `layout()`, `show`/`hide` from `setVisible()` (which the overlay logic already drives), `focus` from `focus()`,
  `quit` on dispose. Switching the setting back to `builtin` closes the Chrome tab, giving Chrome back.
- Any failure (no helper, no Chrome, a helper error, Chrome closed) turns that tab into an ordinary built-in
  browser tab where Chrome was, with one OS notification; never a blank page.
- Agents: the Chrome tab is not tracked by the agent API; agent tabs, bridge, lite and sleep are unchanged.
- Packaging: `build/config.json` has `"helpers": [{"src": ".../browser/host/out/ChromeHost.exe", "dest":
  "agent-browser/ChromeHost.exe"}]`; package.py needs to copy each helper to `resources/app/<dest>` (3 lines in
  `builtin_extensions()` or a new step); the main process looks for it at `app.getAppPath()/agent-browser/ChromeHost.exe`.

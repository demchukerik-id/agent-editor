# Chrome host helper

`ChromeHost.exe` puts a new Google Chrome window inside the editor's browser page (CHROME-HOST-PLAN.md, option O1
of CHROME-MODE.md) and gives it back as a normal Chrome window afterwards. The editor starts it and talks to it over
stdin/stdout, one JSON object per line.

Build: `./build.sh` (Windows' own `csc.exe`, .NET Framework 4, C# 5; output `out/ChromeHost.exe`).
Test without any window: `./build.sh --test` (the protocol and the geometry and window-style rules).

| Request | Does |
|---|---|
| `{"op":"host","parent":<hwnd>,"pid":<editor pid>}` | create the child host window inside the editor window; watch the editor process |
| `{"op":"launch","chrome":"...\\chrome.exe","profile":"Profile 1"}` | start `chrome.exe --profile-directory="<profile>" --new-window about:blank`, adopt the one new top-level Chrome window (fails if not exactly one appears within 10 s) |
| `{"op":"bounds","x":..,"y":..,"width":..,"height":..}` | host rectangle in physical pixels of the editor's client area; Chrome fills it |
| `{"op":"show"}`, `{"op":"hide"}` | show or hide the host (hide it while editor menus or dialogs cover the page) |
| `{"op":"focus"}` | give Chrome the keyboard (input queues joined for that one call only) |
| `{"op":"detach"}`, `{"op":"quit"}` | give the window back: saved parent, styles and placement |
| `{"op":"close"}` | the user closed the browser: our Chromium's windows close (it saves the session), nothing goes to the desktop |

Events: `ready`, `hosted {hwnd}`, `attached {hwnd, ms}`, `detached`, `closed {count}`, `chrome-closed`, `error {op, text}`.

Our Chromium (a launch with `userDataDir`) is started with `--load-extension` for `tern-ui\theme` and `tern-ui\newtab` next to its `chrome.exe` when both exist (Tern's look). When the editor closes, ends or stops talking to the helper, our Chromium is closed rather than given back (it saves its session); Google Chrome is still given back as a normal window.

Rules it keeps: only a window it launched itself, never an existing one (`attach` is refused); no debugging flags
(the profile name cannot carry extra arguments); reads no profile data; logs only window numbers and timings. The
window goes back to a normal Chrome window on `detach`, when stdin closes, when the editor process ends, and when
the helper exits normally. A crash of the helper itself cannot restore it (the window then stays inside the editor
window until that closes; Chrome keeps running).

Not run yet: `host`, `launch` and the rest with real windows. The first run on a desktop is the lead's, with
Codex's prototype.

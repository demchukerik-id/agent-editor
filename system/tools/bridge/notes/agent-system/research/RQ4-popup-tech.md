# RQ4 Popup tech for `bridge-notify` (goal G4)

Owner: claude partner (%21). Written 2026-10-25. Research only, nothing built.
Confidence: H = measured here or quoted from a primary source, M = strong
indirect evidence, L = belief. "UNVERIFIED" = not checked at all.

## 0. Correction first: this PC runs Windows 10, not Windows 11

E1 (H) Registry: ProductName "Windows 10 Home", DisplayVersion 22H2, build
19045.6466. Windows 11 builds start at 22000. Measured with
`powershell.exe ... Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion"`.
E2 (H) Consequences: no DWM rounded-corner attribute (DWMWA_WINDOW_CORNER_PREFERENCE
is Windows 11 only), no WSL mirrored networking (WSL runs NAT,
`ip route` gateway 172.23.48.1, `.wslconfig` has no `networkingMode`).
E3 (H) Display: one monitor, 1920x1080, 96 DPI (100 %), NVIDIA RTX 2060 at
240 Hz. A Parsec Virtual Display Adapter is present and can add a monitor
while Parsec streams. Taskbar is set to auto-hide (StuckRects3 byte 8 = 3),
so the work area equals the full screen (WinForms `Screen.WorkingArea` =
`{0,0,1920,1080}`).

## 1. What is installed, and cold start numbers

Inventory (all H, measured from WSL on 2026-10-25):

| Item | Result |
|---|---|
| .NET Framework | 4.8.1 (Release 533325), `C:\Windows\Microsoft.NET\Framework64\v4.0.30319` |
| csc.exe | present in that folder, C# 5 compiler, compiles WPF and WinForms exes without any SDK |
| WPF assemblies | `...\v4.0.30319\WPF\PresentationFramework.dll` etc. |
| dotnet | `C:\Program Files\dotnet\dotnet.exe`, runtimes only (NETCore 9.0.8, WindowsDesktop 9.0.8), no SDK |
| PowerShell | 5.1.19041.6456 only, no pwsh |
| AutoHotkey | not installed |
| C/C++ compiler | none (no cl.exe, no mingw in WSL) |
| WebView2 runtime | present (155.0.4283.62) |
| node.exe on Windows | present (not useful here) |

Cold start, launched from WSL through interop (H, 3 to 4 runs each, first
run of a new exe excluded and listed separately):

| Launch | Wall time | Note |
|---|---|---|
| `cmd.exe /c exit` | 33 to 45 ms | interop floor |
| `powershell.exe -NoProfile -c exit` | 196 to 215 ms | before any UI code |
| PowerShell + `Add-Type -AssemblyName PresentationFramework` | 291 to 358 ms | no window yet |
| csc console exe (hello) | 40 to 44 ms | first ever run 996 ms (Defender scan of a new file, M) |
| csc WinForms exe, borderless, shown | 62 to 65 ms wall, 47 ms in-process to `Shown` | first ever run 2168 ms |
| csc WPF exe, AllowsTransparency, to `ContentRendered` | 334 to 365 ms wall, 319 to 348 ms in-process | first ever run 1397 ms |
| Resident WPF host, new Window per popup | 50 to 61 ms trigger to first render, one outlier 169 ms | trigger over HTTP long-poll |
| Resident WPF host, one pre-built window reused (Show/Hide) | 3.3 to 5.3 ms trigger to first rendered frame | same |
| Resident host, trigger through a csc pipe client exe from WSL | 104 to 110 ms call to first render (client exe alone 58 ms); first call 310 ms | named pipe |

How measured: test sources are in
`/tmp/claude-1000/-home-you-browser-claude-bridge/b4b02d15-ecd1-4315-90a8-c11c9ff94af0/scratchpad/rq4src/`
(hello.cs, popwf.cs, popwpf.cs, resident.cs, resident2.cs, pipecli.cs) plus the
WSL driver `.../scratchpad/driver.py`, `driver2.py`. Test windows were placed at
(-6000,-6000), so nothing appeared on the user's screen. All test processes exited
(Get-Process count 0) and the Windows temp folder was deleted.

F1 (H) WSL and Windows clocks differ by several hundred ms (a 44 ms launch
looked like 544 ms when comparing WSL `date` with the exe's `DateTime.UtcNow`;
another run looked negative). Every latency test must use one clock: WSL
sends the trigger and the host sends an ack back after its first rendered
frame, and WSL measures the round trip. Same pattern as `driver.py`.

F2 (H) A one-process-per-popup WPF exe misses the 300 ms budget (320 to 365 ms
before the first frame, more on a cold disk). A resident WPF host meets it
with a large margin.

F3 (H) WinForms per popup starts fast enough (about 62 ms) but cannot do the
required look and motion well (see section 4), and stacking across separate
processes needs extra coordination.

## 2. Tech options

| Code | Option | Verdict | Reason |
|---|---|---|---|
| T1 | WPF host in C#, .NET Framework 4.8.1, compiled with the built-in csc.exe | RECOMMENDED | No install. Retained-mode compositor with GPU rendering (`RenderCapability.Tier` = 2 measured). Anti-aliased rounded box with AllowsTransparency. Opacity and TranslateTransform animations. 3 to 5 ms show time when resident. 55 to 64 MB working set, 72 to 76 MB private (H, measured after 9 popups). |
| T2 | WinForms per popup | rejected | Fast start, but rounded anti-aliased corners need hand-written UpdateLayeredWindow code, sliding means moving the HWND with SetWindowPos on a 15.6 ms timer (choppy on a 240 Hz screen, M), stacking needs cross-process layout. |
| T3 | PowerShell + WPF | rejected | 291 to 358 ms before a window exists, per popup. A resident PowerShell host would work but costs a full PowerShell runtime in RAM (UNVERIFIED size, likely above 100 MB) and gains nothing over csc. |
| T4 | Native Win32/C++ | rejected for now | Smallest RAM (L: a few MB), but no compiler on this PC; installing VS Build Tools is against "do not install"; smooth per-pixel-alpha animation must be hand-written with UpdateLayeredWindow or DirectComposition. |
| T5 | Windows toast notifications | rejected | Position is fixed by the shell (bottom right on Windows 10, Action Center), styling is limited to the adaptive templates (no blue box, no bottom center), hover behaviour is the shell's, Focus Assist can hide them, and an unpackaged Win32 sender needs an AppUserModelID with a Start menu shortcut or COM activator. Sources: [toast content](https://learn.microsoft.com/en-us/windows/apps/design/shell/tiles-and-notifications/adaptive-interactive-toasts), [send toast from unpackaged app](https://learn.microsoft.com/en-us/windows/apps/design/shell/tiles-and-notifications/send-local-toast-other-apps). Confidence M (docs read earlier, not re-fetched today). |
| T6 | AutoHotkey | rejected | Not installed. GUI animation is AnimateWindow or WinSetTransparent steps, no compositor transforms. |
| T7 | Electron / Tauri (WebView2) | rejected | Electron needs install and is about 100 MB plus per process (L). Tauri needs a Rust toolchain (absent) and runs a WebView2 process tree (browser, GPU, renderer; L: 50 to 100 MB). Too much load for a 5 s box. |
| T8 | .NET 9 WPF | not possible today | WindowsDesktop 9.0.8 runtime is installed but there is no SDK to build. csc 4.x is enough. |

Note on csc (H): `C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe` only
understands C# 5 (no `$""` strings, no `=>` members, no `nameof`). Our test
programs compiled cleanly. A manifest can be embedded with `/win32manifest:`.

## 3. Resident host vs one process per popup

R1 (H) Latency: resident host 3 to 5 ms (reused window) vs 320 to 365 ms
(new WPF process). Resident is required for the < 300 ms goal.
R2 (H) RAM: one resident WPF host = 55 to 64 MB working set, 72 to 76 MB
private, 21 to 22 threads, idle CPU 0 between popups (L, the dispatcher sleeps).
Trimming the working set when idle with `SetProcessWorkingSetSize(-1,-1)` is
possible (UNVERIFIED gain).
R3 How WSL reaches the host. Options checked:

| Code | Channel | Latency | Notes |
|---|---|---|---|
| C1 | Host long-polls the bridge server `http://127.0.0.1:7777` (WSL localhost forwarding, same URL the extension uses, `ui/extension/background.js:5`) | 3 to 5 ms (H, measured with a test server on 127.0.0.1:17799) | No firewall rule, no new Windows port. Depends on bb-server being up. Set `HttpWebRequest.Proxy = null` or the first request can stall on WPAD (M). |
| C2 | WSL runs a tiny csc client exe through interop, client writes JSON to a Windows named pipe | 104 to 110 ms (H) | Works with the bridge server down. Client can start the host if the pipe does not answer. UTF-8 text via stdin avoids cmd quoting problems with unicode. |
| C3 | Host listens on TCP on the vEthernet (WSL) address | not measured | NAT mode: WSL cannot reach Windows 127.0.0.1; a listener on 172.23.48.1 or 0.0.0.0 needs an inbound firewall rule (the 9334 forwarder binds 0.0.0.0, `windows/chrome-debug-forwarder.py:3`). Rejected: firewall prompt and exposure. |
| C4 | File drop in a Windows folder + FileSystemWatcher | UNVERIFIED | Writes from WSL over 9P to /mnt/c are slow and watcher events over that path are not reliable (L). Rejected. |
| C5 | `cmd.exe /c "echo ... > \\.\pipe\name"` | UNVERIFIED | 33 ms interop floor, but quoting and unicode are fragile. Rejected. |

Recommendation: C2 as the single required path (works when bb-server is down,
which is exactly when a "bridge is down" popup matters), measured 104 to 110 ms.
C1 can be added later as a fast path; not needed for the budget.

R4 Auto start: HKCU `...\CurrentVersion\Run` value or a Startup folder
shortcut for `bridge-notify-host.exe` (M, standard). Second line of defence:
the client exe starts the host when the pipe connect fails (Connect timeout
about 150 ms), then retries. The BrowserBridgeWatchdog task
(`windows/install-watchdog.ps1:31`) can also check the host once a minute.
R5 Single instance: a named Mutex (`Local\bridge-notify-host`) plus the pipe
name itself. Crash recovery: the client restart covers it; the cost is one
cold start (about 330 ms, that popup misses the budget once). The host must
catch dispatcher exceptions (`Application.DispatcherUnhandledException`) and
keep running.

## 4. No focus steal, animation, DPI, monitor

### 4a Focus

N1 (H, doc) `WS_EX_NOACTIVATE`: "A top-level window created with this style
does not become the foreground window when the user clicks it ... The window
does not appear on the taskbar by default."
[Extended Window Styles](https://learn.microsoft.com/en-us/windows/win32/winmsg/extended-window-styles)
N2 (H, doc) `WS_EX_TOOLWINDOW`: not in the taskbar, not in Alt+Tab (same page).
`WS_EX_TOPMOST` stays above non-topmost windows even when inactive.
N3 (M) WPF `Window.ShowActivated = false` shows without activating
([docs](https://learn.microsoft.com/en-us/dotnet/api/system.windows.window.showactivated)).
Add NOACTIVATE|TOOLWINDOW in `SourceInitialized` via SetWindowLong (done in
the tests). Also answer `WM_MOUSEACTIVATE` with `MA_NOACTIVATE` (3) in an
HwndSource hook, so a click never activates even if a style is lost (M).
N4 (H) Measured: in every run (one-shot, resident, transparent and opaque,
13 shows) `GetForegroundWindow()` was the same before and after the show
(`fg_changed=False`).
N5 (M) Clicking a NOACTIVATE window: the mouse message is delivered to the
window under the cursor, so WPF Button `Click` fires, but the window does not
become foreground and keyboard focus stays where the user types. Set
`Focusable=false` on the button so WPF does not try to move logical focus.
Not tested with a real click here (we do not press anything on the user's screen).
N6 Never call `Activate()`, `Focus()`, or re-show with ShowActivated=true. Never
use SetWindowPos without `SWP_NOACTIVATE` when restacking.
N7 Fullscreen apps (M): a topmost window appears over borderless fullscreen
apps and fullscreen Chrome video. Over exclusive D3D fullscreen games it may
not appear or may force a mode switch. Use
[SHQueryUserNotificationState](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/nf-shellapi-shqueryusernotificationstate):
on `QUNS_RUNNING_D3D_FULL_SCREEN` or `QUNS_PRESENTATION_MODE` queue the popup
and show it when the state ends; on `QUNS_BUSY` show it anyway. UNVERIFIED on
this PC.

### 4b Smooth animation

A1 (H) WPF animates `Opacity` and a `TranslateTransform` inside the window,
the HWND does not move. In the resident test with a reused window, 115 to
117 frames were rendered in 500 ms (the 240 Hz screen) and the only long frame
gap was the very first one (16 to 24 ms, frame index 1); all later intervals
were under 12.5 ms. Fix: start the animation clock on the second rendered
frame, or pre-render the window hidden once at host start (the warm-up).
A2 (M) Moving the HWND per frame (SetWindowPos or WPF `Left/Top` animation)
is the choppy option: each move is a window manager operation outside the
compositor. Rejected.
A3 (H) AllowsTransparency=True makes a layered window. Show time with and
without it was the same within noise (50 to 56 ms vs 60 to 61 ms, new-window
mode). For a 420x64 box the per-frame copy cost is negligible (M). Needed on
Windows 10 for anti-aliased rounded corners (E2).
A4 (M) WPF animations tick on the UI thread. Keep the UI thread idle while a
popup animates: parse pipe messages on a background thread, no file I/O or
CDP calls on the dispatcher during an animation.
A5 Frame rate: leave the default (display rate). `Timeline.DesiredFrameRate =
60` reduced work but produced 23 to 26 ms gaps that look like drops at 240 Hz
(H). Animation length: 220 ms in (slide 16 px up + fade), 180 ms out (L,
design choice for the user).

### 4c DPI and monitor

D1 (M) Per-monitor DPI v2 for WPF needs .NET 4.6.2+ and an app manifest with
`<dpiAwareness>PerMonitorV2</dpiAwareness>`; embed it with csc
`/win32manifest:`. Source:
[High DPI desktop development](https://learn.microsoft.com/en-us/windows/win32/hidpi/high-dpi-desktop-application-development-on-windows).
Today the PC is 96 DPI single monitor, so this matters only when Parsec adds
a virtual display or scaling changes.
D2 Monitor choice: the monitor of the foreground window (where the user is
looking and typing), fallback the monitor under the cursor
(`MonitorFromWindow(GetForegroundWindow(), MONITOR_DEFAULTTONEAREST)`). The
bridge Chrome monitor is the wrong choice: The user is usually not looking at it.
L (design judgement).
D3 (H) Work area: with an auto-hidden taskbar, `GetMonitorInfo().rcWork`
equals the full monitor. Place the stack bottom edge at work-area bottom minus
a margin of at least the taskbar thickness (about 48 px at 100 %) so a
taskbar that slides up does not cover the box. Read the taskbar edge with
`SHAppBarMessage(ABM_GETTASKBARPOS)` and `ABM_GETSTATE` (M).

## 5. Hover hold and stacking

H1 One layered host window per monitor, about 560x420 px, bottom center,
transparent background. All popups are children inside a bottom-anchored
panel. Zero-alpha pixels of a layered window are not hit, so clicks pass
through the empty area to the window below (M, see "Layered Windows" in
[Window Features](https://learn.microsoft.com/en-us/windows/win32/winmsg/window-features#layered-windows)).
UNVERIFIED in this PC: needs the click-through test T6 below.
H2 Newest popup appears at the bottom; older ones slide up by height + 8 px
with the same TranslateTransform animation. Max 4 visible; more are queued and
the top box shows "+N more". Same `--key` replaces the text of the existing
box instead of adding one.
H3 Each box has its own DispatcherTimer (5 s default). `MouseEnter` on a box
pauses the timers of all boxes (The user is reading the stack); `MouseLeave` of
the host restarts each paused timer with max(remaining, 1.5 s). M: WPF
MouseEnter/MouseLeave work on inactive windows (WPF uses TrackMouseEvent).
H4 `--sticky`: no timer, a small close "x" on the box. Sticky boxes count
toward the 4 visible.
H5 The window must stay above other topmost windows only by being shown
last; do not loop `SetWindowPos(HWND_TOPMOST)` on a timer (it can fight other
topmost apps and costs CPU).

## 6. Bringing Chrome forward

B1 (H, doc) SetForegroundWindow works only if one of these is true: the lock
time-out expired, the caller is the foreground process, was started by it,
there is no foreground window, "The calling process received the last input
event", or a debugger is involved; and no menus are active, and no
LockSetForegroundWindow. Otherwise Windows flashes the taskbar button.
[SetForegroundWindow](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setforegroundwindow)
B2 (H, doc) A process that may set the foreground can pass the right on with
`AllowSetForegroundWindow(pid)`; the receiver loses it at the next user input
not directed at it (same page).
B3 (M) A click on our popup is "the last input event" received by our host
process, so right after the click the host may call SetForegroundWindow and
AllowSetForegroundWindow. Needs the real-click test T5; synthetic clicks may
not count the same way (UNVERIFIED).
B4 (H, repo) `windows/window-keys.ps1:49-69` forces focus with a Shift tap
(keybd_event) plus AttachThreadInput. Fine for that script, which already
presses keys, but the popup must not use it: it injects a key into whatever
The user is typing in, and the Alt variant opens menus
(`windows/window-keys.ps1:52-54`). With a real click B3 makes it unnecessary.
B5 (H, repo) The bridge window is found by exact title
(`windows/window-keys.ps1:37-45`), title from `--window-name`
(`scripts/bridge-profiles:45-57,155`, `scripts/_panel_cdp.py:84-91`), e.g.
"you@ - bridge pfl". Whether `--window-name` also names second
windows of that profile: UNVERIFIED. The popup should not depend on it for
the main path (see 7).
B6 (H, repo) The extension says a bare `chrome.windows.update({focused:true})`
is silently refused by focus-steal prevention
(`ui/extension/background.js:445-448`) and uses minimize then restore as a
workaround (`:450-451`) that flickers (`:474-478`). That matches B1: Chrome's
own process does not hold the foreground right.

## 7. Activating the exact tab

K1 (H, source) CDP `Target.activateTarget` and `Page.bringToFront` and the
HTTP endpoint `GET /json/activate/<targetId>` all end in
`WebContentsImpl::Activate()` -> `delegate_->ActivateContents()`:
[target_handler.cc ActivateTarget](https://source.chromium.org/chromium/chromium/src/+/main:content/browser/devtools/protocol/target_handler.cc) (line ~1293),
[page_handler.cc BringToFront](https://source.chromium.org/chromium/chromium/src/+/main:content/browser/devtools/protocol/page_handler.cc) (~1845, also calls `Focus()`),
[devtools_http_handler.cc](https://source.chromium.org/chromium/chromium/src/+/main:content/browser/devtools/devtools_http_handler.cc) (~710, "activate" is a GET, only /json/new needs PUT),
[web_contents_impl.cc Activate](https://source.chromium.org/chromium/chromium/src/+/main:content/browser/web_contents/web_contents_impl.cc) (~4723).
K2 (M) In Chrome the browser delegate selects the tab and activates the
browser window. I could not fetch the current `Browser::ActivateContents`
body (file was split), so "it also activates the window" is from memory, M.
K3 (H, source) Window activation on Windows is
`HWNDMessageHandler::Activate()`: if minimized `ShowWindow(SW_RESTORE)`, then
`SetWindowPos(HWND_TOP)` and `SetForegroundWindow`
([hwnd_message_handler.cc ~884](https://source.chromium.org/chromium/chromium/src/+/main:ui/views/win/hwnd_message_handler.cc)).
So CDP activation restores a minimized window (H for the restore step) but
the raise is still subject to B1 inside Chrome's process. `chrome.windows.update`
with `focused:true` goes through the same window activation (M), so it has
the same limit; `state:"normal"` restores a minimized window
([chrome.windows](https://developer.chrome.com/docs/extensions/reference/api/windows)).
K4 Therefore neither CDP nor the extension raises the OS window by itself
while the user works in another app. The fix is B2: the host calls
`AllowSetForegroundWindow(chromeBrowserPid)` right after the click, then
triggers activation. Chrome then holds the right and its own
SetForegroundWindow succeeds. Fallback: after 200 ms, if the foreground is not
a chrome window, the host itself calls `ShowWindow(SW_RESTORE)` (if iconic) and
`SetForegroundWindow(bridgeHwnd)` (it still holds the click right).
M overall, needs T5.
K5 Tab id to target id. panels.json stores the extension tab id
(`server/server.py:166,229-232`, shape `{name: {to, tab_id}}`). CDP
`/json/list` and `TargetInfo` have no tab id (H, protocol JSON: fields
targetId, type, title, url, attached, parentId, openerId, ... no tabId). The
extension can map it: `chrome.debugger.getTargets()` returns `{id, tabId}` for
pages ([chrome.debugger](https://developer.chrome.com/docs/extensions/reference/api/debugger), H). The
extension already pushes discovered panels to the server; adding `target_id`
there is a small change. The side-panel target URL has `?tabId=`
(`daemon/cdp_daemon.py:192-205`) but activating the side-panel target is not
the tab: UNVERIFIED, do not rely on it.
K6 Paths compared:

| Code | Path | Latency | Raises OS window | Restores minimized |
|---|---|---|---|---|
| P1 | Host on Windows calls `GET http://127.0.0.1:9333/json/activate/<targetId>` directly (Chrome binds 127.0.0.1:9333 on Windows, `daemon/cdp_daemon.py:125-128`) | L: < 50 ms (local HTTP, no WSL hop); not measured, bridge Chrome is down | yes with K4 grant | yes (K3) |
| P2 | WSL daemon over 9334 forwarder, `Target.activateTarget` | adds host -> WSL -> forwarder hops, L < 100 ms | same as P1 | same |
| P3 | Server `/chrome/focus-tab` -> extension `tabs.focus` (`server/server.py:3181-3198`, `ui/extension/background.js:463-499`) | up to about 1 s: control poll is a plain poll every 1000 ms, 5000 ms after an error (`background.js:6-7,550-563`; server returns 204 at once, `server/server.py:1520-1535`); MV3 worker may also be asleep (UNVERIFIED) | same as P1 with K4 grant (needs Chrome's pid) | yes if `state:"normal"` added |

Recommendation: P1 with the K4 grant, P3 as fallback when the target id is
missing or stale (404 from /json/activate). P3 alone cannot promise < 1 s.
K7 The caller passes the tab: `bridge-notify --tab <tab_id or panel name>`.
The WSL side resolves name -> tab_id from `/panels/all` and tab_id ->
target_id from the extension's pushed map, and sends both to the host. If the
tab is gone at click time, the host shows "That tab is closed" in the same box
for 2 s.
K8 Chrome's browser process pid for AllowSetForegroundWindow: owner pid of
the HWND found by title (B5), or of any visible `Chrome_WidgetWin_1` window
whose process is the bridge profile's chrome.exe. Simplest robust choice:
`AllowSetForegroundWindow(ASFW_ANY)` for that one click; it only lasts until
The user's next input (B2). M.

## 8. Recommended design

One small resident WPF program, `bridge-notify-host.exe`, built from a single
C# 5 file with the built-in csc.exe (.NET Framework 4.8.1, no install),
started at logon and restarted on demand. WSL's `bridge-notify` (a bash or
Python script) resolves the panel's tab id and CDP target id and pipes one
JSON line to `bridge-notify-send.exe`, a 5 KB csc client that writes it to the
named pipe `\\.\pipe\bridge-notify` and starts the host if the pipe is
missing. The host keeps one pre-rendered, transparent, topmost,
NOACTIVATE|TOOLWINDOW window per monitor, bottom center of the foreground
window's monitor, and animates boxes inside it with Opacity and
TranslateTransform only. Hover pauses all timers; leave resumes. On "Open"
the host, which just received the user's click, grants Chrome the foreground right
and calls `/json/activate/<targetId>` on 127.0.0.1:9333; Chrome restores,
raises and switches the tab itself; the host checks the result and falls back
to its own SetForegroundWindow, then to the extension's tabs.focus.

Components:
- K-A `windows/notify/host.cs` -> `bridge-notify-host.exe` (WPF, manifest
  PerMonitorV2, single instance mutex, pipe server on a background thread).
- K-B `windows/notify/send.cs` -> `bridge-notify-send.exe` (reads UTF-8 JSON
  on stdin, 150 ms connect timeout, starts host, retries once).
- K-C `scripts/bridge-notify` (WSL): args `--text`, `--tab`, `--sticky`,
  `--key`, `--seconds`; resolves tab and target ids; exit 0 when the host
  acked.
- K-D extension: add `target_id` (from `chrome.debugger.getTargets`) to the
  pushed panel map; optional later: make `/poll?mode=control` a long poll.
- K-E HKCU Run entry (or Startup shortcut) for the host; watchdog check.
- K-F Build step `windows/notify/build.cmd` calling csc with `/win32manifest`.

Rejected: T2 to T8 (section 2), C3 to C5 (section 3), HWND movement for
animation (A2), Shift/Alt key trick for focus (B4), extension-only tab focus
as the main path (P3, poll latency).

## 9. Risks

X1 First popup after a crash or reboot before autostart: cold host start
about 330 ms (H), misses the 300 ms budget once.
X2 First run of a new or rebuilt exe: Defender scan, 1 to 2 s (H). Run each
binary once after every build.
X3 Foreground grant (B3/K4) not verified with a real click on this PC. If it
fails, Open still switches the tab but Chrome only flashes in the taskbar.
X4 Target id map can go stale after Chrome restarts or tab moves; fallback
P3 covers it with up to 1 s delay.
X5 Click-through of transparent host area (H1) unverified; if it fails, use
one small window per box and move boxes with SetWindowPos only for the
stack shift (not for the slide).
X6 Exclusive fullscreen games: popup queued (N7), so a message can arrive
late.
X7 Parsec virtual display can appear and disappear; the host must listen to
`WM_DISPLAYCHANGE` and `SystemEvents.DisplaySettingsChanged` and rebuild
per-monitor windows.
X8 csc 4.x is "legacy" (C# 5). Microsoft keeps it in Windows 10 and 11 for
.NET Framework, but no new language features. Low risk.
X9 RAM: about 60 to 75 MB resident for a feature used a few times a day.
Acceptable on 16 GB in my view; the user may disagree. Alternative: exit after
30 min idle and accept X1 on the next popup.

## 10. Tests that prove G4 (each 3 times in a row, evidence in LOG.md)

T1 Appears < 300 ms. WSL harness (like `driver.py`) sends 20 popups with
`bridge-notify --test-ack`; the host replies on the pipe (or a WSL HTTP ack
URL) after the first `CompositionTarget.Rendering` with the box visible. WSL
measures call start to ack on its own clock (F1). Pass: p95 < 300 ms, max
< 300 ms, with the host warm. Record the cold-host number separately.
T2 No dropped frames. Host logs every rendering interval during each in/out
animation (as `resident2.cs`) and the refresh period from
`DwmGetCompositionTimingInfo` (or 1000/240). Pass: no interval > 1.5x the
refresh period after the first frame, over 20 popups including a burst of 10.
Second check: DWM `cFramesMissed`/`cFramesDropped` delta from
`DwmGetCompositionTimingInfo(NULL)` equals 0 during the animation (UNVERIFIED
that the counters are reliable on this driver). Optional visual check:
The user watches a burst of 10.
T3 Focus not stolen. Harness on Windows records `GetForegroundWindow()` and
`GetGUIThreadInfo(0).hwndFocus` 20 ms before and every 20 ms for 6 s after
each popup, including hover and sticky dismiss. Pass: both unchanged in all
samples. Human check: The user types a paragraph in Notepad while a 10-popup
burst runs; no lost or misplaced characters (The user types, we never press keys).
T4 Hover hold and stacking. Harness moves the mouse with `SetCursorPos` only
(no clicks, no keys; ask the user first): over a box at 4 s, wait 20 s, box still
there; leave, box gone within remaining + 0.3 s. Burst of 10: max 4 visible,
"+6 more", no overlap (host logs box rects). `--sticky` box still there after
60 s.
T5 Open < 1 s. Needs the user's real click (B3). Host logs the click time on the
Windows clock, then polls every 10 ms until `GetForegroundWindow()` belongs
to the bridge Chrome and the target tab reports
`document.visibilityState == "visible"` (CDP Runtime.evaluate on that target
from the host). Pass: < 1000 ms in 3 runs each with the bridge window (a)
behind another app, (b) minimized, (c) already in front on another tab.
T6 Click-through. Click (The user) on an app behind the empty part of the host
window; the app receives it.
T7 Edge cases for the codex verifier: unicode and 300-char text (wraps to 2
lines max, ellipsis), Chrome closed (Open shows "Chrome is not running"),
tab closed, host killed mid-popup (next call restarts it), display scale
changed to 125 %, Parsec display added.

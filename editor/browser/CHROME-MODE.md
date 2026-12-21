# Real Chrome inside Agent Editor: research decision, 2026-11-15

F1 The built-in Electron browser cannot meet Chrome feature parity: today's [S3](SPIKES.md#s3-chrome-extensions-2026-11-15-test-editor-throwaway-account-extension-test) found missing extension APIs, and Google rejected sign-in.
Google documents restrictions on embedded sign-in and automated/unsupported browsers. Do not disguise Electron or transplant credentials. [Google account help](https://support.google.com/accounts/answer/7675428?hl=en)
F2 Showing the installed Google Chrome window preserves Chrome's engine, profile and extension implementation. It does **not** prove that embedding preserves every desktop interaction.
F3 There is no verified, supported Chrome-in-Electron embedding contract here. “Everything, no limit” remains an acceptance goal, not a deliverable we can honestly guarantee today.
F4 This task researched public sources and wrote an unrun prototype. No editor, Chrome window, live profile file or credential store was opened or changed.

## Windows hosting choices

| Choice | Established mechanism / prior work | Expected failures or unknowns | Decision |
|---|---|---|---|
| O1 Reparent actual Chrome HWND | Win32 SetParent plus WS_CHILD is documented. [United Sets](https://github.com/Windows-Apps-Hub/UnitedSets) groups third-party windows, but calls itself beta; this is precedent, not evidence of current Chrome-in-Electron reliability. | Input queues couple; focus/IME/accelerators, tab drag-out and fullscreen expect a top-level Chrome window. GPU/DWM child composition is unproven. Native child pixels cover Electron HTML menus unless Chrome is hidden. Mixed DPI may reset the child process's awareness. | Prototype this first. True clipping/movement with the host is closest to “inside”. Ship only if interaction gates pass. |
| O2 Owned, borderless top-level Chrome over the page | Win32 owned-window rules establish owner-relative z-order and minimize hiding. No current production Chrome/editor example was verified. | Not clipped to page; move/resize lag, DPI rounding and wrong z-order can cover sidebars, tooltips, menus or another page. Ownership also couples input. Fullscreen escapes the rectangle. Owner destruction threatens Chrome's HWND. | Reserve as comparison experiment if child composition fails; not an automatic promise of parity. |
| O3 Chrome --app / --kiosk | [Chrome implements both switches](https://chromium.googlesource.com/chromium/src/+/refs/heads/main/chrome/common/chrome_switches.h) itself; app mode is application-style UI, kiosk is kiosk mode. | These do not embed into another process. App mode hides normal tab/address/extension access; kiosk hides normal navigation and requests fullscreen, conflicting with the editor page. Browser capabilities may remain, but ordinary UI access is restricted. | Use neither for Erik's “everything”; retain normal Chrome's own tabs, address bar and extension buttons. |

O1 mechanics: get the editor HWND with Electron `BrowserWindow.getNativeWindowHandle()`; a narrow native helper creates a child host rectangle within it. [Electron API](https://www.electronjs.org/docs/latest/api/browser-window#wingetnativewindowhandle)
Before SetParent, save Chrome's parent, styles, extended styles and WINDOWPLACEMENT; remove native frame/WS_POPUP, add WS_CHILD; synchronize UI state. [SetParent contract](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setparent)
Renderer reports browser-page bounds and visibility to main; main converts Electron DIP bounds into physical client coordinates using the current monitor DPI, then native SetWindowPos fits the child host.
Child positioning follows host movement; refit on layout, resize and WM_DPICHANGED, hide on page switch/minimize, and preserve focus on transitions. Do not poll DOM bounds every frame.
Match window DPI-awareness contexts before attachment; fail rather than force-reset Chrome's process. [Windows DPI rules](https://learn.microsoft.com/en-us/windows/win32/hidpi/high-dpi-desktop-application-development-on-windows)
Mouse/keyboard go directly to Chrome, not synthetic CDP events. Chrome keeps its own Ctrl+L/Ctrl+T, text selection and IME; editor shortcuts need an explicit focus boundary.
Never leave AttachThreadInput enabled as a “fix”. Parent/owner relationships already attach queues and can couple hangs. [Raymond Chen, Microsoft](https://devblogs.microsoft.com/oldnewthing/20130607-00/?p=4143)
O1 child chrome should lose its separate taskbar button; O2 ownership normally suppresses one, but Chrome's app identity/WS_EX_APPWINDOW behavior needs a real test.
O1 clips inside the HWND hierarchy, not Electron's CSS hierarchy. Before showing Quick Input, account cards or HTML overlays intersecting the page, hide Chrome and restore it after dismissal; native Chrome dialogs remain Chrome's.
O2 needs explicit owner association, page visibility, screen-space placement and overlay handling; never use global topmost. Windows defines owned windows above their owner and hidden when it minimizes. [Window features](https://learn.microsoft.com/en-us/windows/win32/winmsg/window-features)
Neither method has proven drag-out, IME, passkey/1Password dialogs, screen sharing, fullscreen/DRM video, accessibility or crash recovery here. Detached ordinary Chrome is the fidelity fallback if embedding fails.

## His actual Chrome and profiles

D1 Use the already installed stable Google Chrome executable, discovered from registered App Paths then standard Program Files/LOCALAPPDATA locations; validate Google product/signature, do not bundle a second browser.
D2 Keep its normal `%LOCALAPPDATA%\Google\Chrome\User Data` root and existing profile directories. Channel/enterprise overrides must be discovered or explicitly selected, not guessed. [Chromium directory documentation](https://chromium.googlesource.com/chromium/src/+/HEAD/docs/user_data_dir.md)
Start, by argument vector: `chrome.exe --profile-directory="<directory key>" --new-window about:blank`. Require an existing, contained profile directory from the metadata; never create a profile for a missing/stale selection. No --user-data-dir, remote-debugging flags, profile copies, cookie export or password reads.
Use one normal Chrome window per selected real profile, with multiple tabs inside that window. [Chrome's singleton](https://chromium.googlesource.com/chromium/src/+/HEAD/chrome/browser/process_singleton_win.cc) can route the launch into the existing browser process, so launcher PID is not the window identity.
For Eren, Erik (mymagichealer.com), NICARE (nicareplus.com), resolve actual directory keys rather than assuming Default/Profile 1/Profile 2; those names are Erik's reported labels, not inspected data.
D3 Confirmed decision: create a new normal window in each chosen profile; leave existing standalone windows alone. This adds a window/tabs to the same profile/browser, not a copied login database.
Never adopt an existing window. Snapshot top-level Chrome HWNDs before launch; require exactly one new window and preserve its process/window identity from discovery through detach.
Without CDP, a title/class alone cannot prove profile identity. The production profile launcher must verify its launch-to-window mapping; do not grab the first window or trust Start-Process.MainWindowHandle. Window differencing cannot prove causation during concurrent user launches; fail on observed ambiguity and keep existing windows excluded.
On leaving the page, hide the embedded window; on “detach” or graceful editor exit, restore its original styles/placement as ordinary Chrome. Never terminate all chrome.exe processes or close unrelated windows.
Crash recovery needs a separate native watchdog that can detach before the host is destroyed; no profile lock deletion or process killing to force reuse.

## Page and profile card

The human browser page becomes a native Chrome host. Remove our duplicate human tab row/navigation/account management; keep the activity-bar entry, page maximization, sidebar hide/restore and transitions.
Keep Chrome's own profile card as the authoritative switcher initially. An optional editor launcher card can list profile metadata read-only from `User Data\Local State` → [`profile.info_cache`](https://chromium.googlesource.com/chromium/src/+/HEAD/chrome/common/pref_names.h), keyed by directory name.
Allowlist `name`, `gaia_given_name`, `gaia_name`, `enterprise_label`, `is_using_default_name`, `user_name` and `hosted_domain` for recognizable labels; names may combine Google and local labels, not just `name`.
Images: `gaia_picture_file_name` names a file under that profile directory, selected by `use_gaia_picture`/`is_using_default_avatar`; `avatar_icon` is a built-in Chrome resource identifier, not necessarily an OS file.
Read only a validated, contained local picture path, otherwise show an initial; do not fetch avatar URLs, load arbitrary paths, log the JSON, or expose other Local State values. These fields/schema are internal and version-dependent.
Use the directory key as identity; show a directory suffix for duplicate display names. Snapshot/retry partial JSON writes and refresh on card open. Never rename/remove actual Chrome profiles through our old account registry.
Field names and Chrome's display-name/avatar selection are from [Chromium profile attributes](https://chromium.googlesource.com/chromium/src/+/HEAD/chrome/browser/profiles/profile_attributes_entry.cc), with the cache managed by [profile storage](https://chromium.googlesource.com/chromium/src/+/HEAD/chrome/browser/profiles/profile_attributes_storage.cc); no live Local State was read.

## Agents remain separate

D4 Retain `agent-browser` → built-in Electron → isolated Agents account for many lite/sleeping tabs. No automatic delegation from that bridge into human Chrome, no reuse of signed-in Google sessions.
The old bridge cannot address a native Chrome HWND's DOM, screenshot or tabs via its editor CDP sessions; embedding does not make Chrome part of Electron's browser API. Agents may request an explicit human handoff, not drive it.
Chrome 136 blocks --remote-debugging-port/--remote-debugging-pipe against the normal user-data root, even when selecting a profile within it. A nonstandard root is required for that launch-based path. [Chrome security change](https://developer.chrome.com/blog/remote-debugging-port)
Important correction: that is **not** a universal ban on consented automation. Chrome 144+ offers user-enabled remote debugging and per-connection approval for DevTools MCP on an existing session. [Chrome's documented consent flow](https://developer.chrome.com/blog/chrome-devtools-mcp-debug-your-browser-session)
That later feature is outside this design, not enabled/probed here. Google can reject unsafe/embedded/automated sign-in; do not infer that all signed-in automation is prohibited or bypass checks by spoofing, copying profiles or secretly attaching.

## Cost and existing windows

| Item | Evidence / expected consequence |
|---|---|
| Built-in reference | SPIKES: zero tabs 7 processes/646 MB; 10 Google tabs 17/1400 MB (+754 MB at 75 s); later 10 background tabs +578 MB; sleeping +99 MB. Historical, nonquiet CPU, not a real-Chrome comparison. |
| Real Chrome | No new measurement. [Chrome’s multiprocess architecture](https://www.chromium.org/developers/design-documents/multi-process-architecture/) adds browser, GPU, utility, renderer and extension/service-worker work alongside Electron; process count is not one per tab and depends on site isolation/extensions. |
| Existing same-profile browser running | New-window launch can share its browser infrastructure, but extra tabs/windows still cost resources. Existing windows stay separate; we do not adopt them or duplicate their tabs. Measure the new about:blank window and added pages rather than claiming zero overhead. |
| Startup | No measured Chrome cold/warm timings. Separate launch-to-window, attach latency and first usable paint; the prototype measures only native attach/fit, not startup or first paint. |
| Savings | No claim that real Chrome beats lite/sleeping Agents. Human Chrome keeps real extensions/background work; retaining two engines is a compatibility cost. |

Measure before/after the same 0/1/10-page workload, 75 seconds and 6.5 minutes, quiet PC/no builds, same Chrome extensions/profiles and memory settings. Sum private bytes/processes for all Chrome plus Electron; record incremental/total and CPU/60 s, then cold and warm p50/p95 launch/paint separately.

## Risks, checks and smallest prototype

`tools/chrome-embed-proto.ps1` is written, **not run**. `-NewWindow` snapshots top-level Chrome HWNDs, launches exactly `chrome.exe --new-window about:blank` (no profile/debug flags), requires one new HWND stable for 1.5 seconds and an unchanged baseline, then embeds only that new window in a standalone host.
It validates executable/process identity and tags the discovered HWND, prints embed milliseconds, automatically changes host size five times with actual child-size/parent readbacks, then `-AutoCloseSeconds N` detaches/restores to normal Chrome and exits. It leaves that new Chrome window open and never closes other Chrome windows.
There is no arbitrary/existing-HWND adoption mode. Discovery ambiguity/timeouts leave every window unmodified; avoid concurrent Chrome launches because HWND differences alone cannot prove causation. Normal exit verifies parent/styles and requests original placement; a failed identity/restore check retains the host rather than deliberately destroying its child.
- R1 Focus/IME/input queues → test Ctrl+L/T/W, editor escape shortcut, clipboard, composition/candidate windows, password manager, webauthn and file dialogs. Reject stuck focus or host hangs.
- R2 DPI/GPU → test 100/125/150/200% and two monitors, move/minimize/restore, video playback/capture/fullscreen and Chrome GPU on; reject blank frames, clipping or scaling corruption. Do not disable security/GPU as a “solution”.
- R3 Z-order → test Quick Input, context menus, profile card, modal dialog, notification and terminal/page transition over the host; reject obscured controls or click-through. Explicit host hiding is necessary for overlapping HTML.
- R4 Windows escaping → drag tabs out/in, open popups, downloads, print, DevTools, extension side panel/native messaging and permission prompts; decide which can become ordinary external Chrome windows.
- R5 Lifecycle → test Chrome/editor close, reload, HWND reuse, browser crash and watchdog recovery; normal detach must preserve tabs, styles, placement and unrelated Chrome windows. Prototype does not prove forced-termination recovery; native window calls can still hang despite a timeout on its UI-state message.
- R6 Profile fidelity → Erik verifies the three real profile cards, existing logins, sync, extension toolbar/1Password and Google sign-in himself; compare the same window detached versus attached. No account secrets in logs.
- R7 Maintenance → rerun this matrix after Chrome/Electron/Windows updates. A Chrome update can change top-level-window assumptions; retain an immediate detach action and a way to disable hosting.

Prototype acceptance: correct chosen window only; nonzero errors fail visibly; attach and repeated resize work; normal close restores it; no unrelated window changes. Full product requires every R1–R7 check, not a single embedded screenshot.
The lead asks Erik before executing it because it launches a new Chrome window and host. Erik authorized continuing; the lead, not this author, performs the desktop run. The prototype's -List is optional read-only HWND discovery; it does not identify profiles. No prototype measurement is claimed.

## Build sequence and estimates (engineering estimates, not commitments)

| Step | Estimate | Exit evidence |
|---|---|---|
| A1 Approved disposable-host probe and interaction triage | 0.5–1 day | Attach/resize/detach proof plus first R1–R4 results; stop if core Chrome behavior breaks |
| A2 Native helper, new-window identity selection, page bounds/visibility/DPI plumbing | 2–3 days | Correct host rectangle, monitors, page transitions, no unrelated window adoption |
| A3 Focus/overlay behavior, explicit detach and lifecycle/watchdog | 2–4 days | Editor/Chrome lifecycle and failure recovery matrix, no hidden/lost Chrome windows |
| A4 Profile launcher metadata, same-root new windows, existing-window exclusion | 1–2 days | Correct three profiles, duplicate labels, no existing-window adoption or credential reads/copies |
| A5 Compatibility/performance matrix and controlled rollout | 1–3 days | Erik's real extensions/accounts plus measured memory/startup and immediate disable path |

Total 6.5–13 working days if Windows/Chrome cooperate. A failed compatibility gate can make strict “everything inside” infeasible without Chrome cooperation; ordinary detached Chrome remains necessary then.

Confirmed: new windows only, existing windows never adopted; fullscreen/popups/dialogs may escape. Remaining questions only Erik can answer:
- Q1 Which real profile should open first: Eren, Erik, or NICARE?
- Q2 Should all three newly launched profile windows stay hidden/live when switching, or should inactive ones return to the desktop?
- Q3 Which real extension/login/media workflows must be demonstrated before you accept the mode?

Validation: PowerShell AST parser PASS without executing the script; design under 150 lines. Prototype executable checks cover branding/path, not Authenticode; production signature verification remains planned. C# compilation, native attachment and all desktop behavior remain untested.

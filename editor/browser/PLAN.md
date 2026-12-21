# Agent Browser: current plan

Updated 2026-11-15 for T28. Lead: Guts v1. Core/review: Guts v2. Bridge: Guts v3.
This is the current project record. Historical measurements are in SPIKES.md.

## Status

- D1 The browser is installed in the working Agent Editor. It uses the editor's integrated Chromium WebContentsViews, with a full-window browser page, a locked browser group, Google search and a focused address field. The earlier test-only restriction is historical.
- D2 Pages receive a Chrome identity matching bundled Chromium. The session supplies sec-ch-ua, sec-ch-ua-mobile and sec-ch-ua-platform headers, plus matching navigator metadata. This does not establish Google sign-in compatibility.
- D3 Downloads go to the user's Downloads folder with a notification. Downloads without a user gesture are blocked. A hidden in-page click cannot supply that gesture.
- D4 Agent background tabs are views in no editor group: opening/reading them preserves the user's layout. Showing a tab is an explicit foreground action.
- D5 Agent tabs default to lite mode, blocking images, media, fonts and plugin objects. `open --full` disables that default; `lite <tab> on|off` changes it later.
- D6 Automatic sleep applies only to agent-managed hidden tabs unused for five minutes, checked by a once-per-minute sweep. Wake reloads the saved current URL and invalidates old element numbers. User tabs are excluded. The unconditional hidden-tab mute was removed.
- D7 The built-in local.agent-browser extension, WSL relay, CLI and agent skill are installed. No TCP debugging port is opened.

## Control path and commands

```text
tmux agent -> agent-browser CLI -> private WSL Unix socket -> WSL relay
           -> extension stdio -> proposed browser API -> per-tab CDP session
```

Requests/replies are JSON lines with numeric id. Success has ok:true and operation fields; failure has ok:false and error.
Bridge source operations include tabs, open, close, cdp, show, lite and profiles; profiles requires pending core support.
Tab handles (t1, t2, ...) belong to the extension's current tab lifetime.
The CLI supports open, tabs, goto, read, click, type, key, wait, shot, eval, close, show, lite and profiles; account commands require future core support.
`read` returns numbered controls and page text; read again after actions, navigation or wake.
Hidden tabs use in-page events for clicks/keys; these are not trusted user activation.
Electron 43 drops hidden-view mouse down/up and key events, although insertText works.
Downloads, popups and trusted-event-only sites require explicitly showing the tab.
A “may have run” error requires inspecting the page before retrying.

## Measured performance and gate

Private memory is summed across editor processes and compared with each run's zero-tab baseline.
These are recorded runs, not fresh measurements by the documentation task.

| Measure | Recorded result | Interpretation |
|---|---|---|
| Browser page command to address focus, T16 | 23–31 ms | Earlier focus timing, not a drawn-frame measurement |
| Normal page read | 0.2–0.3 s | Recorded bridge round trip |
| 10 Google results tabs, baseline awake at 75 s | +754 MB | Original gate reference |
| 10 lite tabs in editor group, awake at 75 s | +699 MB | About 7% lower |
| 10 background agent views, awake at 75 s, T25 | +578 MB | About 23% below +754 MB; about 17% below +699 MB |
| 10 agent tabs after sleep | +99 MB | About 87% below +763 MB baseline at 6.5 minutes |

The requested gate is at least 60% lower incremental memory and CPU for 10 agent tabs against phase 1 under comparable conditions.
The awake memory gate is NOT met. Sleep saves about 87%; this does not satisfy the awake gate.
The dated 2026-11-14 baseline/optimization runs and T25 background run overlapped Rust compilation.
Their CPU values are nonquiet and invalid for a CPU gate claim. A comparable quiet CPU run remains open.
See SPIKES.md for baselines, timings, workloads and the smaller YouTube sample.

## Open work and board status

Board checked with `agent-trio show` from the pinned-buddy workspace on 2026-11-15.

| Task/check | Status | Next evidence |
|---|---|---|
| T16/T17 | done | Installed core/bridge foundation |
| T18: S1/client hints/S3 combined task | todo | S1 and hints have evidence; S3 runtime work remains |
| T19–T25 | done | Background behavior, sleep/lite, reviews, preflight and investigation recorded |
| T26: Chrome-like top panel/transitions | done in test editor | Screenshots/timings recorded; working installation and user transition check pending |
| T27: show into browser page | done | Bridge reviewed; next core build/live check, installed behavior unverified |
| T28 | Docs finished; bridge code/tests ready per builder | Core account support and live verification remain pending; lead owns board closure |
| S2: Google website sign-in | User sign-in pending | User signs in; agents stop at credentials |
| S3: extension loading | Not run | EXTENSIONS.md is inventory only: 17 IDs, 30 manifests |
| Sidebar behavior | User check pending | Confirm hide/restore and manual overrides in normal workflow |
| Named accounts in core | Not implemented | Registry, session isolation, picker, API transport and persistence |

T26's design/top-panel.md records test-editor drawn-page timings: first open 194 ms, later 80 ms, loaded-tab switches 4–16 ms and new tabs 3–35 ms.
Those timings measure different endpoints from T16's 23–31 ms address focus.
The top panel uses the browser group's tab row, URL toolbar and placeholder account action.
The note records same-layout sidebar hiding and removal of the delayed restore; keyboard exit timing was not reliably measured.
Do not equate a design note or applied source with a completed task or working-editor installation.

T27 bridge show discovers `agentEditor.browser.showTab`, passes the CDP target's vscodeBrowserViewId, and opens the browser page through core.
Legacy vscode.open is used only when that command is absent. A core command failure must propagate, without fallback.
Its isolated review passed; next core build/live verification remains pending. No installed-show verification is claimed.
Live `--show` verification is opt-in because it changes the visible editor.

## Assumed account API (bridge code/tests ready, core support pending)

A profile is a named persistent cookie/login container, not Chrome browser sign-in or ChromeSync.
ACCOUNTS.md is the source investigation and implementation proposal. The assumed API below prepares the bridge for a future core implementation; it is not an agreed or implemented core API. CLI selection uses a name rather than the older `--profile <id>` proposal.

- D8 Core command `agentEditor.browser.profiles()` returns an array of `{id:string, name:string}`. IDs are stable registry identities, separate from display names and paths.
- D9 Bridge operation `profiles` returns that same array as its profiles result. CLI `agent-browser profiles` prints one `NAME\tID` row per profile.
- D10 `agent-browser open <url> --profile NAME` sends the name in the bridge open request. The extension exact-matches one unique name and resolves its stable ID before calling core; unknown or ambiguous names fail before creating a tab.
- D11 The extension requires the profiles capability command for named selection and passes the resolved ID into `vscode.window.openBrowserTab('about:blank', {background:true, preserveFocus:true, profile:id})`. Existing lite setup and navigation follow.
- D12 Unsupported capability, unknown selection, malformed or duplicate registry entries, profile-resolution timeouts and cancellation fail before opening. After opening starts, failures may require closing a created blank tab. Never silently use the default account. Omission of --profile retains existing default-session behavior.
- D13 Core must add the proposed API profile option and carry the same ID through extension-host RPC, main-thread validation, viewState and session creation. Merely passing an unknown JS option is not capability support.

Bridge source now contains profilesFor capability discovery, unique ID/name validation and exact-name selection. Builder reports isolated CLI/extension suites passing; this docs task did not rerun them.
Core still needs the persistent registry/session partition, address-bar picker, serialized profile ID, restart/sleep restoration and child/Ctrl+T inheritance.
Keep workspace-trust, remote and agent-network restrictions at selection boundaries.
History/permissions must be isolated by session ID; Downloads remain shared unless separately decided.
Verify two isolated profile markers across restart, sleep/wake and child creation before promising accounts.
No profile data or credentials were read for this documentation task.

## Review record

REVIEW-B8.md is a dated six-finding review, not an assertion that every finding remains present.
Subsequent board reviews record the saved-URL wake fix, agent-only sleep, removal of mute and other core fixes.
Current applied code was inspected read-only for this update. Sidebar behavior remains a user check.
T25 layout screenshots did not include the terminals-open case; retain that verification gap.

## Build and test rules

- A1 Run one heavy job at a time through heavy-run at low priority. Keep the memory guard: at least 3 GB (3072 MB) available before a build. Do not overlap editor and other heavy compiles.
- A2 Use tools/test-editor.sh for isolated build/stage/deploy/start/stop. Its build mirrors source into WSL before patching to avoid OneDrive rename failures. Working-editor install is a distinct action.
- A3 Use tools/preflight.sh to inspect a stage before installation; a preflight pass is not a live functionality test.
- A4 CLI tests use a temporary socket; the fake bridge refuses missing, default/live or non-temporary sockets. Extension tests stub VS Code/CDP.
- A5 Live tests default to ~/.local/state/agent-browser-test/sock and print the target. tools/test-editor.sh ab uses that test socket. Non-test environment overrides and symlink/hardlink aliases to the working socket are refused.
- A6 Only explicit --working selects ~/.local/state/agent-browser/sock. Plain agent-browser targets the working editor, so never use it as an isolated-test fallback.
- A7 Live tests own and clean up only their tabs. --sleep waits 390 seconds and otherwise reports SKIP. --show explicitly opts into a visible layout change. Network/site failures remain failures.

Documentation validation for T28 is read-only comparison plus line-count/scope checks. No build, editor, real bridge or profile read is part of this delegated docs work.

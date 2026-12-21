# RQ7: Parallel panels and window visibility

Owner: Codex, actual pane %17 (CONTEXT's %22 assignment). Researched
2026-10-25 America/Vancouver. Research only. No browser launched, flags
changed, tasks submitted, or bridge code changed.

## Recommendation and confidence

Test ordinary background operation first, using the current Bridge Profiles
launcher. It already supplies both occlusion flags. Do not add three more
flags or ten dedicated windows before this test. Anthropic explicitly
documents continued work after switching tabs. That is distinct from the
panel painting its UI or the bridge successfully submitting and collecting
the next turn.

Confidence: high for the documented behavior and inspected code. Actual
minimized, covered, virtual desktop, off-screen, and simultaneous panel
behavior on this installation remains **unverified**. G8 has not passed.
Bridge CDP was unreachable during research and Windows had no detected
chrome-debug browser root. See RQ8 for the measurement and resource gate.

## Findings and sources

| Code | Finding | Evidence and confidence |
| --- | --- | --- |
| F7.1 | Anthropic says tasks continue after switching tabs while Chrome remains open. This does not promise ten independent chats or minimized-window behavior. | [Get started, Background workflows](https://support.claude.com/en/articles/12012173-get-started-with-claude-in-chrome). High for the stated contract, unverified locally. |
| F7.2 | The new side panel is a Cowork session with history and cross-surface continuity. The installed account may still have the classic experience. Record which UI is actually tested. | [Anthropic announcement](https://claude.com/resources/articles/cowork-chrome-side-panel), dated 2026-08-12, and the help page above. High for rollout, unverified for this profile. |
| F7.3 | A hidden panel is not proof that its task stopped. The bridge relies on composer DOM, rendered reply state and finalization controls, so collection/submission can fail independently of execution. | `daemon/cdp_daemon.py:655` (idle gate), `:767` (text insertion), `:973` (finalization), `scripts/bridge-close-panel:43` (animation-frame probe). High for code, runtime distinction needs testing. |
| F7.4 | The launcher already passes `--disable-features=CalculateNativeWinOcclusion` and `--disable-backgrounding-occluded-windows` for both profiles. Existing close-panel code activates a panel tab and may raise its window when no frame arrives. | `windows/bridge-profiles.cmd:28`, `:34`, `scripts/bridge-close-panel:86`. `notes/patch-notes.md:711` records a previous covered-window animation stall without those flags. High for configuration and historical evidence, not a current pass. |
| F7.5 | Chrome distinguishes minimized and occluded windows. Current Chromium immediately assigns minimized windows HIDDEN and windows on a different virtual desktop OCCLUDED. Off-screen windows are also subject to background treatment. | [Pinned occlusion tracker](https://github.com/chromium/chromium/blob/911884162db9e5d8eb13baad7afb9a1f10afc962/ui/aura/native_window_occlusion_tracker_win.cc#L569), especially lines 571–581, and [Chromium explanation](https://blog.chromium.org/2021/12/chrome-windows-performance-improvements-native-window-occlusion.html). High for mechanisms, not proof of Claude outcomes. |
| F7.6 | Chrome supports global and tab-specific side panels. A panel can be hidden on tab switch. The API supplies no guarantee that several hidden Claude panels execute concurrently. | [Side Panel API](https://developer.chrome.com/docs/extensions/reference/api/sidePanel), Concepts and usage and Enable a side panel on a specific site. High for API, unverified for Claude's scheduling. |
| F7.7 | Bridge dispatch concurrency defaults to three, independently of how many browser chats are open. Same-tab dispatches serialize. Ten submissions with defaults will queue and are not evidence of ten active workers. | `daemon/cdp_daemon.py:40`, `:1203`, `:1242`. High. Runtime environment override not inspected. |

Chromium sources were fetched from main at commit
`911884162db9e5d8eb13baad7afb9a1f10afc962`. They explain mechanisms, not the
installed Chrome version. Record `chrome://version` and extension version
before using them to diagnose the installation.

## What each proposed switch actually addresses

| Code | Switch | Supported interpretation | Recommendation |
| --- | --- | --- | --- |
| D7.1 | `--disable-backgrounding-occluded-windows` | Chromium defines it as a test switch to suppress renderer backgrounding for occluded windows. It is not a universal visibility override. | Already configured. Verify the actual browser root command line, then test covered windows. |
| D7.2 | `--disable-features=CalculateNativeWinOcclusion` | Disables a Windows occlusion calculation feature that is enabled by default in current source. It does not itself promise minimized tabs become visible. | Already configured. Test it as part of the current configuration first. |
| D7.3 | `--disable-renderer-backgrounding` | Current source says renderer OS priority stays foreground and renderers are not told they are backgrounded or hidden. It affects more than occluded windows and may increase resource use. | Only an isolated follow-up A/B candidate if a reproducible failure remains. No compatibility guarantee for Claude. |
| D7.4 | `--disable-background-timer-throttling` | Suppresses background timer-task throttling. This is separate from compositor painting, document lifecycle and product scheduling. | Do not add unless timer throttling is demonstrated as the failure cause. |

Sources: [pinned switch definitions, lines 90–97 and 236–243](https://github.com/chromium/chromium/blob/911884162db9e5d8eb13baad7afb9a1f10afc962/content/public/common/content_switches.cc#L90),
[occlusion feature](https://github.com/chromium/chromium/blob/911884162db9e5d8eb13baad7afb9a1f10afc962/ui/base/ui_base_features.cc#L38),
[Chrome timer throttling](https://developer.chrome.com/blog/timer-throttling-in-chrome-88).
Timer throttling can intensify after five hidden minutes, so a ten-second
check is insufficient. Confidence high for source definitions, unverified
for effects on this installation.

## Rejected options and risks

- R7.1: Headless is not the first implementation. Modern Chrome supports
  unified headless with platform windows undisplayed, but that does not
  certify Claude's side-panel, login and permission experience. The current
  bridge opens panels using named visible windows and verified Windows
  shortcuts (`scripts/bridge-open-panel:1`, `windows/window-keys.ps1:1`).
  [Headless documentation](https://developer.chrome.com/docs/automation-and-testing/headless).
  Claude-specific headless support remains unverified.
- R7.2: A second profile provides account separation, not a rendering or
  concurrency guarantee. The existing two profiles share one user-data-dir
  and CDP endpoint (`windows/bridge-profiles.cmd:3`). Dedicated windows may
  help each panel stay selected but cost resources and require verified
  window identity. Their necessity is unverified.
- R7.3: Off-screen placement and another virtual desktop are not reliable
  substitutes for visible windows without testing. Chromium explicitly
  treats desktop visibility as input. Minimize must be tested separately.
- R7.4: Do not spoof visibility APIs, modify Claude extension internals,
  synthesize perpetual media, or suppress its permission checks. These
  approaches are outside the requested safe window/background research.
- R7.5: A test with DevTools visibly attached can change background behavior.
  Repeat with only the bridge's normal CDP attachment. Do not count a
  manually foregrounded or restored panel as a background success.

## Exact proof test, after plan approval

T7.1: The user starts Bridge Profiles. Record Chrome version, extension version,
classic/Cowork UI, root process switches, current memory headroom and daemon
concurrency. Do not restart an existing browser to force flags without a
coordinated test window. Use read-only public pages and short first-person
tasks with different answer tokens per panel. No external writes or logins.

T7.2: Establish a foreground control. Ask a panel to read two public pages
and compare one specific fact. Record submit acknowledgment, first task
progress, completion and delivery timestamps. Store only test metadata and
deliberate test evidence, not a new transcript or screenshot archive.

T7.3: Repeat in each condition below, both (a) submit while already in that
condition and (b) enter the condition after submission. Retain the condition
until the reply has arrived in its owning terminal pane. Use a harmless
non-Chrome foreground application to verify that browser actions do not
steal focus.

| Test | Condition |
| --- | --- |
| T7.3a | Switch away from the panel's host tab within the same window. |
| T7.3b | Keep host tab active but fully cover the Chrome window. |
| T7.3c | Minimize the Chrome window. |
| T7.3d | Move Chrome to another Windows virtual desktop. |
| T7.3e | Move Chrome entirely outside all monitor bounds, then restore original bounds after the test. |

T7.4: For each condition, leave it unchanged for at least six minutes before
a further short task. Probe `document.visibilityState` and a bounded
`requestAnimationFrame` in the actual cic iframe. Use a host-side timeout
because a renderer timer may itself be throttled. The probe is diagnostic,
not the success criterion. A non-painting panel whose task and delivery
succeed is still a task success.

T7.5: Once single-panel tests pass and RQ8 allows more load, run two distinct
panels in one window with overlapping multi-step tasks. Verify both accepted
prompts and task progress before either finishes. Repeat with one selected
panel per separate window. Increase through RQ8's staged load matrix only
after these pass. Distinguish queue delay from actual task runtime.

T7.6: Each claimed supported configuration must pass three consecutive runs
and be repeated by the Claude partner, as PLAN requires. Pass means correct
answers reach the correct terminal panes without manually selecting/restoring
panels, no unrelated foreground focus change, no stale/cross-panel reply,
and resource limits satisfied. Record foreground latency for comparison.
If only covered windows pass, support that condition and explicitly reject
minimized/off-screen claims. If no safe background arrangement passes, stop
G8's hidden-window objective and report the tested limitation to the user.

**Result: documented tab-switch support exists. Hidden-window operation and
ten-panel concurrency are not yet established.**

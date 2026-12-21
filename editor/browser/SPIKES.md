# Agent Browser: spikes and measurements

Measured by Guts v2 in Agent Editor Test (Windows, 16 GB PC). Facts and numbers only.

## Method (S1)

`browser/tools/test-editor.sh mem` sums all test-editor processes: count, working set, private bytes, CPU seconds.
The script opens N agent tabs with `agent-browser open <url>` (background tabs; the first one is shown in
the browser group, the others are hidden), waits 15 s, measures, waits 60 s, measures again (CPU over those
60 s). With 10 tabs it measures again after 6.5 min (after sleep, O1). Private bytes are the number to compare:
the PC was low on memory and Windows trimmed working sets during the runs.

## Client hints (findings, 2026-11-14)

- Electron sends no Sec-CH-UA headers at all, with or without a user agent override, also with a CDP
  override that carries userAgentMetadata: it has no client hints delegate. navigator.userAgentData does
  follow a CDP override.
- Google showed its "unusual traffic" page once on the first search from the phase 1 build; the next
  searches went through.

## S1 baseline (build: phase 1 + client hints + focus fix, no O1-O3)

Partial run, NOT on a quiet PC (a Rust build held 8.4 GB and four cores; Windows had 0.2 GB free), so the CPU
numbers are not valid; retaken below on a quiet PC.

| State | Processes | Private MB | CPU s / 60 s |
|---|---:|---:|---:|
| 0 tabs | 9 | 628 | 1.2 |
| 1 example.com tab | 10 | 736 (+108) | 2.2 |

Full run, 2026-11-14 ~22:10. Memory is valid; a light Rust build ran during most of it (`rustc` column),
so CPU is "compile running" except the google 1 and 5 rows. Private MB of all test-editor processes; the
increase over the 0-tab baseline in brackets. Agent tabs open in the background: the first is shown, the rest hidden.

| Page | Tabs | Processes | Private MB, open +15 s | Private MB, +75 s | CPU s / 60 s | After 6.5 min | rustc |
|---|---:|---:|---:|---:|---:|---:|---:|
| none | 0 | 7 | 646 | 646 | 0.3 | - | 2 |
| example.com | 1 | 8 | 706 (+60) | 682 (+36) | 1.8 | - | 2 |
| example.com | 5 | 12 | 766 (+120) | 776 (+130) | 1.5 | - | 2 |
| example.com | 10 | 17 | 950 (+304) | 952 (+306) | 1.3 | 953 (+307), 1.5 s | 2 |
| google results | 1 | 8 | 823 (+177) | 798 (+152) | 1.0 | - | 0 |
| google results | 5 | 12 | 1106 (+460) | 1047 (+401) | 1.6 | - | 0 |
| google results | 10 | 17 | 1455 (+809) | 1400 (+754) | 2.9 | 1409 (+763), 1.4 s | 2 |
| youtube.com | 1 | 11 | 1296 (+650) | 1153 (+507) | 4.5 | - | 2 |
| youtube.com | 3 | 12 | 1561 (+915) | 1509 (+863) | 4.3 | - | 2 |

- One renderer process per tab (5 tabs: +5 processes). Memory does not go down by itself: 10 idle tabs
  cost the same after 6.5 min.
- Hidden tabs are throttled by Chromium already (Electron backgroundThrottling is on): in 5 s a 10 ms
  setInterval ran 500 times and requestAnimationFrame 1199 times in the shown tab, 6 times and 0 times
  in a hidden one; document.visibilityState is "hidden".
- YouTube was measured with 1 and 3 tabs, not 10, to keep the PC's memory free.
- Gate reference (10 agent tabs, google results): +754 MB private at 75 s, +763 MB at 6.5 min; CPU 1.4-2.9 s per 60 s against 0.3 s idle.

## After O1-O3 (build of 22:57: sleep, lite mode, hidden tabs muted, client hints, focus fix, review fixes)

Cut run (the gate rows only), 2026-11-14 ~23:20, a light Rust build running (rustc 2), so CPU is not valid.
The 0-tab value right before the rows was 674 MB private.

| Page | Tabs | Processes | Private MB, open +15 s | Private MB, +75 s | CPU s / 60 s | After 6.5 min |
|---|---:|---:|---:|---:|---:|---:|
| google results, agent tabs (lite) | 10 | 17 | 1393 (+719) | 1373 (+699) | 3.4 | 773 (+99), 8 processes, 1.3 s |
| youtube.com, agent tab (lite) | 1 | 12 | 1151 (+477) | 1110 (+436) | 3.1 | - |

## Gate (10 agent tabs, memory above the 0-tab baseline)

| State | Before | After | Change |
|---|---:|---:|---:|
| Idle, after sleep (6.5 min) | +763 MB | +99 MB | -87%: pass |
| Awake, 75 s after open | +754 MB | +699 MB | -7%: fail |
| CPU over 60 s | 1.4-2.9 s | 1.3-3.4 s | not valid (compile running in both) |

- Sleep is what saves memory: 9 hidden tabs gave up their renderer processes (17 -> 8).
- Lite mode saves little on Google results (the cost is the page's scripts, not its images): about
  70 MB per awake agent tab remains. YouTube in lite: +436 MB against +507 MB without (-14%).
- Hidden tabs were already throttled by Chromium, so muting them saved no CPU; after the review the mute
  was removed (it would also have muted a user's call or music).

## Background agent tabs (T25, 2026-11-15)

Agent tabs opened in the background are views in no editor group. 10 google-results tabs (lite), test editor,
0-tab base 620 MB, rustc running: 16 processes, +615 MB at 15 s, +578 MB at 75 s, CPU 1.0 s / 60 s.
Against the gate's awake row (+699 / +754 MB with the tabs in an editor group): about 20% less.
Screenshots before and after 10 background opens: the layout did not change.

## Trusted input in a hidden view (T25 finding)

- incrementCapturerCount does not exist in this Electron (43).
- A hidden view made visible outside the window area stays "hidden" to Chromium (occluded).
- In a hidden view, CDP Input.dispatchMouseEvent delivers mousemove (trusted) but not mousedown/mouseup, and
  Input.dispatchKeyEvent is dropped; Input.insertText works (trusted text into the focused field).
- So real clicks and key presses need the tab shown. In-page events (the bridge's hidden-tab path) carry no
  user activation: downloads and popups started that way are blocked.

## S3: Chrome extensions (2026-11-15, test editor, throwaway account "Extension Test")

Unpacked copies of the user's extensions (copied out of the debug profile, profile untouched) loaded with
Electron 43's `session.extensions.loadExtension` into one account's session. Content scripts checked on real pages
against the Default account; worker errors from the session's service-worker console.

| Extension | Loads | Content scripts on a page | Background worker | Fails on | Toolbar popup |
|---|---|---|---|---|---|
| BetterTTV | yes | yes: 6 BetterTTV elements on twitch.tv (0 in Default) | starts, then dies | `chrome.permissions.onAdded` undefined | none (no popup) |
| Color Picker (GoPickColors) | yes | not seen (it injects on use) | runs | - | its popup page renders as a tab (`shots/extension-popup-as-tab.png`) |
| AdBlock | yes | blocking not shown (the test URL failed in both accounts, so inconclusive) | dies at start | `chrome.webNavigation.onBeforeNavigate` undefined: the worker that sets the block rules never runs | page exists, not tested |
| 1Password | yes | no 1Password elements on github.com/login | dies at start | `chrome.contextMenus.onClicked` undefined; it also needs nativeMessaging to the desktop app | page exists, not tested |
| Claude | yes | not tested | dies at start | a `chrome.tabGroups` member (`.Color`) undefined; it also needs sidePanel, debugger, offscreen | none (side panel) |

- Electron loads MV3 extensions and runs their content scripts, but its extension API lacks webNavigation,
  contextMenus, permissions events, tabGroups, sidePanel and nativeMessaging, so the background workers of four
  of the five stop at their first missing API.
- Works today: extensions that are only content scripts on pages (BetterTTV's page features) and small popup tools.
- Will not work without reimplementing Chrome APIs: ad blocking (AdBlock), password filling (1Password), the Claude
  extension.

Recommendation: do not build an extensions row now. What it would give: BetterTTV on Twitch and a color picker;
not the ad blocker, 1Password or Claude. Cost: load list per account (core), a toolbar icon per extension with its
popup in a small view under the icon, an enable/remove menu: about 250-350 lines and 2-3 builds. For ad blocking,
a built-in request filter list in the browser session (one onBeforeRequest rule set, like lite mode) would give
more for less (about 100 lines, 1 build) and needs no Chrome API.

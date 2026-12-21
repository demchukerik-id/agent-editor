# CDP sockets drop, daemon stuck on "side panel target gone", no panel answers

## Symptom
The user (16:03): "Currently, no Claude browser is working."
`/tmp/cdp.log`, from 15:42, about 2,030 repeats and still going:
```
[cdp-daemon]   step-trace read failed: CDP client not connected
[cdp-daemon] iter#814: side panel target gone, retrying
...
[cdp-daemon] iter#2030: side panel target gone, retrying
```
Interleaved with a second dispatch that never gets a reply:
```
[cdp-daemon] iter#551: len=0 differs=False final=False stable_for=174.9s
```

## Where seen
Reporter pane %8, 2026-09-26 15:42 to 16:05, continuous.

## Evidence
- The stuck loop is dispatch `9c2782301a1f47c4a1331bc2d2bc28ee`, tab 1635167034 (/br49), from %0
  (Asset Studio QA test), iframe cse_011BENdiTebebPSCDmLE4Mny. That panel target still exists in
  `/json` (`sidepanel.html?tabId=1635167034`), yet the daemon reports it gone.
- Second dispatch to tab 1635167133 (/br52), sent from %8 with --force at ~16:00. It typed, but
  reply len stays 0 for 170+ s.
- Separate CDP clients also drop: from %8, `Page.captureScreenshot` on the 1635167133 panel page
  and `Input.dispatchMouseEvent` on claude.ai/cic iframes return
  `ConnectionError: WS socket closed during read`. Runtime.evaluate and key events on the same
  targets mostly work.
- `bridge-doctor`: all OK except `[WARN] 1 panel(s) reported by extension but NOT in daemon's Chrome: [1635167116]`
  (a tab %8 closed on purpose at 15:59, still inside the 180 s discovery grace period).
  Server `queued=1`.
- `/tmp/bridge.log`: steady `GET /poll?mode=control|tab 401` from one poller next to the 200/204
  ones. Suggests a second extension instance holding an old token.
- Context: at 15:42 Claude in Chrome showed "Claude started debugging this browser" on the
  Asset Studio tab (The user's screenshot, 84 actions). Claude's own chrome.debugger attach may be
  competing with the bridge's CDP sessions.
- What %8 changed today, none of it in server/daemon: new scripts `bridge-open-panel`,
  `bridge-close-panel`, `_panel_cdp.py`, `windows/window-keys.ps1`, plus `open-panel`,
  `close-panel` and `delete-chat` subcommands in `scripts/browser-bridge`. Only the
  open-panel part is committed (492068a). Closed its own test tabs 1635167047 and 1635167116,
  and set/cleared/re-set Alt+W in chrome://extensions/shortcuts for the Default profile.

## Expected behavior
When a panel target cannot be reached, the daemon gives up that dispatch in bounded time, errors
back to the sender, and serves the next queued item. Panels answer new messages.

## Related patch-notes items
Check items on "notice a closed panel" (commit d657f8d) and panel eviction/grace.

## Findings (16:15, %8)
- The loop that blocked everything was a greeting dispatch to tab 1635167133 after the user closed that tab.
  The daemon retries "side panel target gone" until TIMEOUT_S (1800 s) and holds a worker. With
  CONCURRENCY 3, three such dispatches block every new send. `daemon-restart` cleared it, and the
  first new send was picked up at once.
- The dropped screenshot and menu sockets were a hidden panel: `document.visibilityState` was `hidden`
  and requestAnimationFrame never fired, because another tab was active in the window, and because the
  running bridge Chrome was started without the occlusion flags. Not a CDP fault.

## Status: open (daemon should abandon a dispatch whose tab is gone; not fixed)

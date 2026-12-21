# Panel opened in the you@work.example profile is not auto-bound to the pane that opened it

Status: open

## Symptom

Two panels opened by the user on 2026-09-19 around 23:50:

1. `/br25` (tab 1635165284). Pane %3 received one line:
   `[browser-bridge /br25 → %3] unreachable: this panel is not in the chrome-debug Chrome, so the bridge cannot drive it`
   `browser-bridge doctor` agrees: `[WARN] 1 panel(s) reported by extension but NOT in daemon's Chrome: [1635165284]`.
2. `/br26` (tab 1635165293). It IS in the chrome-debug Chrome, in the second
   profile (`Profile 3`, `you@work.example`, CDP browserContextId
   `F0A7950BD36E2CF2C7A38BE52FCE1738`; `sidepanel.html?tabId=1635165293` is
   target 84A03EFF, its chat iframe is F71DFA6F). Pane %3 never received a
   connected line for it and `browser-bridge list` shows it as `Claude`
   without the ✅. The user's words: "when i open the connection it goes to you
   automatically in browser profile you@gmail.com, it does, but not
   in you@work.example".

## Where seen

Pane %3, 2026-09-19 23:46 to 23:55. Once each. Meanwhile
`POST /panels/discovered` hits the server every 1.5 s (bridge.log).

## Evidence

- `browser-bridge list` at 23:55: `/br26 Claude 1635165293` and `/br25 ✅Claude 1635165284`.
- The chrome-debug Chrome runs two profiles in one process: `Default`
  (you@gmail.com, context 18463C5F...) and `Profile 3`
  (you@work.example, context F0A7950B...). `Target.getTargets` shows
  both. `Target.createTarget` with `browserContextId` works for the Profile 3
  context. `/json/new` opens in the last active window's profile, so which
  profile a new tab lands in depends on what the user last clicked.
- Workaround used by %3: `browser-bridge name /br26 pane-3`, then
  `browser-bridge message /br26 --force ...` (reachable, dispatch works).
- Not touched: server.py, cdp_daemon.py, extension.

## Expected behavior

A panel opened in any profile of the chrome-debug Chrome binds to the pane
that opened the connection and announces `connected` there, exactly like a
panel in the Default profile. A panel in a different Chrome (the /br25 case)
should say which Chrome and profile it is in, so the user knows where to reopen it.

## Related patch-notes items

#11 (panel naming), #13 (human-style greeting, 2026-09-19).

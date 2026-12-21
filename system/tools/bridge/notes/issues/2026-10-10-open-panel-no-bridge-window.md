# open-panel aborts: no bridge window for you@gmail.com

## Symptom
`browser-bridge open-panel --account you@gmail.com` prints, 3 of 3 tries:
`bridge-open-panel: ABORT: no window titled 'you@ - bridge pfl'`

## Where seen
Pane %16 (claude-pane-16), 2026-10-10 07:46, every attempt.

## Evidence
- bridge-doctor: server OK (tabs=3), daemon alive, CDP reachable at 172.23.48.1:9334 (Chrome/154.0.8037.93), FAIL zero live side panels, /panels/discovered 0 entries.
- `browser-bridge list`: empty.
- Visible Chrome window titles (Windows): "Sign into Codex - Google Chrome", "ohnePixel - Twitch - Google Chrome". No window titled "... - bridge pfl".
- /tmp/bridge.log: mix of 204 and some 401 on /poll?mode=tab and mode=control around 07:46:53.
- /tmp/cdp.log tail: only shots-retention lines and one "poll error: timed out".

## Expected behavior
open-panel finds (or starts) the bridge Chrome window for you@gmail.com and opens a Claude side panel.

## Related patch-notes items
bridge self-healing (Windows tasks restart bridges); open-panel window-keys guard.

## Status: fixed, patch-notes #20

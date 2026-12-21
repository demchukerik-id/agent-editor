# Stale panel /br39 listed but no side panel in Chrome

## Symptom
`[browser-bridge /br39 → %0] error: no Claude side panel with tabId=1635166721 in agent 'fedbot' Chrome instance (127.0.0.1:9334).`
Once, 2026-09-26 02:52, reply to `browser-bridge message --force /br39 ...` from %0.

## Where seen
Pane %0. `browser-bridge list` right before and after still shows `/br39 ✅Claude 1635166721`.

## Evidence
- bridge-doctor: all OK except `[FL ] zero live side panels in Chrome`; `server /panels/discovered: 1 entries`; `relay overrides: 2 panel(s) routed to you (%0)`.
- `curl <gw>:9334/json | grep sidepanel` → nothing.
- /tmp/cdp.log: `START id=6cb88f... tab=1635166721 from=%0` then `DONE ... ok=False agent=fedbot`, `late-capture armed ... for 1200s`.
- /tmp/bridge.log: bursts of `POST /tabs 401`, `POST /panels/discovered 401`, `GET /poll?mode=control 401`, `GET /poll?mode=tab 401` interleaved with 204s (some extension instance with a wrong/old token).
- Related: /br38 and /br39 both reported owner `orchestrator` in the popup while replies relayed to %0, so every dispatch from %0 needed --force.

## Expected
A panel that no longer exists in Chrome drops out of `browser-bridge list` (or is marked dead), and `message` fails fast with "panel closed" before dispatch. The 401 source identified.

## Status: open

## Update 2026-09-26 15:5x (from %0)
- New panels /br44, /br45, /br47 connected within minutes; the connect greeting on /br47 failed: `error: typed text did not reach the composer (CDP accepted it but the editor holds 1 chars starting '\n'; frame https://claude.ai/cic/new?surface=cic_sidepanel)`.
- Every new panel again reports owner `orchestrator` while relaying to %0, so dispatch from %0 needs --force.
- Fixer pane %7 does not exist, so this ticket has no owner yet.

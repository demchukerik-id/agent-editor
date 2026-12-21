# cdp_daemon does not start; a sent prompt never runs in the panel

## Symptom
- `bridge-ready` ends with: `[FAIL] cdp_daemon did not start cleanly, see /tmp/cdp.log` (2 runs).
- `browser-bridge open-panel --url <x.com search>` printed `[warn] the bridge server has not registered tab 1635179841 yet` and the tab id.
- `browser-bridge list` shows only the header row, 3 calls over about 20 s.
- `browser-bridge message 1635179841 ...` -> `forbidden: panel 'tab:1635179841' is owned by 'orchestrator' in the popup. Caller '%153' cannot dispatch.`
- `browser-bridge message --force 1635179841 ...` -> `sent to 1635179841 (id 78bb42b75d4340d9bc5b873747550557)`, but Erik sees the panel open with no prompt running in it.

## Where seen
Pane %153 (Scout v1.0), 2026-12-06 about 13:35 to 13:45, first use of the bridge today on this PC.

## Evidence
```
bridge-daemon status:
daemon: not running
--- bridge-doctor
bridge-doctor —  CDP=172.23.48.1:9334  server=http://127.0.0.1:7777
---
[OK ] tmux pane identity: TMUX_PANE=%153
[OK ] tmux-bridge binary: /home/demch/.smux/bin/tmux-bridge
[OK ] browser-bridge binary: /home/demch/agent-editor/tools/bridge/scripts/browser-bridge
[OK ] token file present (49 chars)
[OK ] bridge server reachable at http://127.0.0.1:7777 (tabs=6, age=0s)
[FL ] CDP daemon not running
[OK ] CDP reachable at 172.23.48.1:9334 (Chrome/158.0.8127.89)
[OK ] live Chrome side panels: 2
      tab_id=1635179841  cdp_id=F3555D7033EC48E0001E90415D25E79A
      tab_id=?  cdp_id=351AF6448895A51F066DCD5ECECED479
[OK ] server /panels/discovered: 0 entries
[WRN] no relay overrides point at your pane %153 — replies will leak elsewhere
---
1 failure(s), 1 warning(s)

fix hints:
  • start: CDP_HOST=172.23.48.1 CDP_PORT=9334 setsid python3 ~/agent-editor/tools/bridge/daemon/cdp_daemon.py run >/tmp/cdp_daemon.log 2>&1 < /dev/null & disown
  • re-point overrides: curl -X POST -H 'Authorization: Bearer $TOKEN' -d '{"tab_id":<id>,"target":"%153"}' http://127.0.0.1:7777/relay-target
--- tail /tmp/cdp.log
Failed to connect to bus: No such file or directory
Failed to connect to bus: No such file or directory
Failed to connect to bus: No such file or directory
Failed to connect to bus: No such file or directory
--- tail /tmp/bridge.log (trimmed)
[06/Dec/2026 13:28:42] "GET /poll?mode=tab HTTP/1.1" 204 -
[06/Dec/2026 13:28:42] "GET /poll?mode=tab HTTP/1.1" 204 -
[06/Dec/2026 13:28:42] "GET /poll?mode=control HTTP/1.1" 204 -
[06/Dec/2026 13:28:42] "GET /poll?mode=tab HTTP/1.1" 204 -
[06/Dec/2026 13:28:42] "GET /poll?mode=control HTTP/1.1" 204 -
[06/Dec/2026 13:28:42] "GET /poll?mode=control HTTP/1.1" 204 -
[06/Dec/2026 13:28:43] "GET /poll?mode=tab HTTP/1.1" 204 -
[06/Dec/2026 13:28:43] "GET /poll?mode=tab HTTP/1.1" 204 -
[06/Dec/2026 13:28:43] "GET /poll?mode=control HTTP/1.1" 204 -
[06/Dec/2026 13:28:43] "GET /poll?mode=tab HTTP/1.1" 204 -
[06/Dec/2026 13:28:43] "GET /poll?mode=control HTTP/1.1" 204 -
[06/Dec/2026 13:28:43] "GET /poll?mode=control HTTP/1.1" 204 -
[06/Dec/2026 13:28:44] "GET /poll?mode=tab HTTP/1.1" 204 -
[06/Dec/2026 13:28:44] "GET /poll?mode=tab HTTP/1.1" 204 -
[06/Dec/2026 13:28:44] "POST /tabs HTTP/1.1" 200 -
[06/Dec/2026 13:28:44] "POST /panels/discovered HTTP/1.1" 200 -
[06/Dec/2026 13:28:44] "GET /poll?mode=control HTTP/1.1" 204 -
[06/Dec/2026 13:28:44] "GET /poll?mode=tab HTTP/1.1" 204 -
[06/Dec/2026 13:28:44] "GET /poll?mode=control HTTP/1.1" 204 -
[06/Dec/2026 13:28:44] "GET /poll?mode=control HTTP/1.1" 204 -
[06/Dec/2026 13:28:45] "GET /poll?mode=tab HTTP/1.1" 204 -
[06/Dec/2026 13:28:45] "GET /poll?mode=tab HTTP/1.1" 204 -
[06/Dec/2026 13:28:45] "GET /health HTTP/1.1" 200 -
[06/Dec/2026 13:28:45] "GET /panels/discovered HTTP/1.1" 200 -
[06/Dec/2026 13:28:45] "GET /relay-target HTTP/1.1" 200 -
--- sidepanels on CDP
sidepanel.html?tabId=1635179841
sidepanel
sidepanel
```

## Expected behavior
open-panel registers the panel for the calling pane, list shows it, and message types the prompt into the panel and returns the reply.

## Related patch-notes items
Not checked by the reporter.

Status: open

## Reporter's finding (not a fix)
- `bridge-daemon restart` prints `Failed to connect to bus: No such file or directory` and the daemon stays `not running`, also with XDG_RUNTIME_DIR and DBUS_SESSION_BUS_ADDRESS set.
- `/run/user/1000/bus` does not exist: the systemd user session bus is missing in this WSL session, and bridge-daemon starts the daemon through it.
- Pane %7 (the bridge fixer) does not exist (`can't find pane: %7`), so this ticket was not handed to anyone. Erik was told.
- The panel in tab 1635179841 (an X search) is still open; one forced message (id 78bb42b75d4340d9bc5b873747550557) is queued for it.

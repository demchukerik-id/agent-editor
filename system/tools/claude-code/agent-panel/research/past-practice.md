# Past practice: browser-claude-bridge (research subagent, 2026-11-06)

Source: ~/agent-editor/tools/bridge docs, notes/issues (13), fix/patch notes, ui/extension, skills. Nothing edited.

## Features today ([S] server.py, [D] cdp_daemon.py, [E] helper extension, [W] scripts)

- F1 CLI `browser-bridge` [W->S]: open-panel, message (--task/--step), type, keys, read, list, name, resolve, id, forget, forget-stale, close-panel, delete-chat, task done|failed, kill-agents, kill-all, doctor. Plus bridge-daemon, bridge-ready, bridge-profiles, bridge-login, bridge-notify.
- F2 HTTP [S]: /send, /reply (long-poll), POST /reply, /panel/type|keys|send-now, /panels/<id>/last-reply, /panels/all, /panels/activity, /tasks, /dispatch/progress, /tasks/end, /relay-target, /relay-enabled, /tmux-panes, /tabgroups/*, /bookmarks/*, /browser/open-tab, /tabs/close, /panels/forget, /panels/password-field, /popup/answer.
- F3 Extension background [E]: polls /poll?mode=tab and mode=control every 1 s (backoff 5 s); pushes /tabs and /panels/discovered via chrome.debugger.getTargets; control kinds bookmark.*, tabGroup.*, tabs.close/create/focus, windows.closeAll.
- F4 Popup [E]: per-panel relay on/off + target pane, defaults, tmux pane list (rename, pin, delete), context usage, health badge, token entry, DASH link.
- F5 FADE [E]: YouTube/TikTok keep playing at 12% volume while Chrome is in the background.
- F6 Login watch [E]: password-field presence check 60 s after a group goes idle.
- F7 1Password login [W]: bridge-login over CDP, TOTP, Gmail codes, Windows popup on captcha.
- F8 Names, colors, panel-meta.json; chat+group deleted 5 h after open [S].
- F9 Open panel = Ctrl+T + Alt+W key presses [W]; close/delete chat via CDP on title menu [D].
- F10 Reply shaping [S] reply_format.py.
- F11 bridge-image: ChatGPT image gen through a panel, 3-13 min.
- F12 doctor, forwarder self-heal, Slack alerts.

## Failure classes

| Code | Cause | With our own panel |
|---|---|---|
| B1 | chat moved into cross-origin claude.ai/cic iframe, selectors missed | vanishes |
| B2 | Enter pre-probe cleared composer | vanishes |
| B3 | same reply text read as "no reply" | vanishes (reply tied to message id) |
| B4 | dead tab retry 1800 s held a worker; Claude's own debugger competed | mostly; keep bounded timeouts |
| B5 | side panel target vanished mid-task | vanishes; still survive closed panel |
| B6 | Claude for Chrome signed out | becomes our own auth state |
| B7 | registry drift, ACL default "orchestrator", second extension instance 401 | stays |
| B8 | panel in Profile 3 never announced | stays (multi-profile) |
| B9 | open-panel key presses; Alt+W once hit VS Code and killed an agent | vanishes |
| B10 | status prefix parsed from group titles | vanishes if names stored |
| B11 | refusal of machine-looking text, poisoned chat | vanishes if our prompt trusts the bridge channel |
| B12 | compaction lost reply, stale read | vanishes with id-tagged replies |
| B13 | paste into busy/typing pane, Enter dropped | stays (tmux side) |
| B14 | RAM gate | removed by Erik; never re-add |

## Flow today

POST /send -> daemon polls, finds chat iframe, Input.insertText + click send -> polls DOM until stable (240 s no-change abort, 1800 s timeout, concurrency 3) -> POST /reply -> server formats, tmux load-buffer/paste-buffer, settle 0.5-5 s, Enter, re-Enter up to 60 s.
Latency: ~5 s end to end short prompt, ~400 ms stream end -> text in hand. open-panel ~2 s, close <0.5 s, delete-chat 1-3 s.

## Constraints to keep

- C1 token ~/.config/claude-web-bridge/token, Bearer, never silently regenerated.
- C2 server 127.0.0.1:7777; CDP 9333, forwarder 9334; only %LOCALAPPDATA%\chrome-debug is drivable; profiles Default and Profile 3.
- C3 replies stamped `[browser-bridge /brN -> %pane]` server side; sender BB_SENDER > TMUX_PANE > virtual:host:pid.
- C4 reply hold while Erik types (120 s), never paste into bash mode.
- C5 human-looking text (only needed for Claude for Chrome).
- C6 never press Windows keys without verifying focus.
- C7 never read or log password values.
- C8 5 h idle delete; connect/disconnect lines paired.
- C9 Erik reloads the extension himself.

## Jev

Not a browser driver and not an LLM: TypeSafe "System One" typed classifier (api.typesafe.ai). Driver jev_browse.py drives chrome-debug over CDP 9334 using the bridge's daemon/cdp.py. Reusable: jev-notify, op-unlocked.

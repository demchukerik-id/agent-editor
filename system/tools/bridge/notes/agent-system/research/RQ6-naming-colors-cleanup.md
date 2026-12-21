# RQ6 Naming, group colors and 5 h cleanup

Owner: claude-pane-21. Date: 2026-10-25. Research only, nothing changed.
Bridge Chrome was not running, so every live behavior below is marked
unverified. Claude for Chrome (CfC) facts come from its installed bundle,
version 1.0.102, at
`C:\Users\<you>\AppData\Local\chrome-debug\Default\Extensions\fcoeoabgfenejglbffodgkkbkcdhcgfn\1.0.102_0\assets\mcpPermissions-BAI1woDG.js`
(minified, so cited by function name, not line).

## Findings

F1. CfC owns the tab group. When a panel starts work, CfC groups the tab
with title `"Claude"` and color orange (`chrome.tabGroups.update(n,{title:il,
color:ORANGE})`, `il="Claude"`). It records `{mainTabId, createdAt:
Date.now(), chromeGroupId, ...}` and saves it to its own
`chrome.storage.local` under `K.TAB_GROUPS` (`saveToStorage`).
Confidence high (code read). When exactly the group is created (panel open
or first message) is unverified. Our extension reports
`tab ... is not in a group yet (no chat created?)` for a fresh panel
(ui/extension/background.js:407), which points to the first message.

F2. CfC names and colors the group itself, once. `updateGroupTitle` runs
after CfC generates a chat title (`sampling_title_generation` in
sidepanel-BYbpfNZ8.js). It returns early unless the current title is exactly
`"Claude"`. It then picks the first palette color no other group uses
(grey, blue, red, yellow, green, pink, purple, cyan, orange), else the least
used one, and sets title `⌛<generated title>`. Confidence high (code read).
Consequence: a name we set before or after that point is not overwritten,
because CfC only renames a group still titled "Claude".

F3. CfC changes only the prefix afterwards. `updateTabGroupPrefix` strips
`^(⌛|🔔|✅)` and writes `<prefix><rest>`: ⌛ while working, 🔔 while a
permission prompt waits (`addPermissionPrefix`), ✅ when done, none after
`removePrefix`. Our name survives these. Confidence high (code read).

F4. Bug in existing code: the bridge strips ⌛ ✅ 🔄 ❌
(server/server.py:699 `_PANEL_STATUS_PREFIXES`, scripts/browser-bridge:530
`_STATUS_PREFIXES`) but not 🔔. While a permission prompt waits, the
registered name reads `🔔name` and `close-panel name`, `message name` and
`name` lookups by name miss. 🔄 and ❌ are not CfC prefixes in 1.0.102.
This is a bug in existing code, so it goes to %7 (bridge-fix). Confidence
high for the code, unverified live.

F5. CfC re-creates the group when the main tab is detached or its group is
lost (`processingMainTabRemoval`, `pendingRegroups`). The new group is
titled "Claude", orange, so our name and color are lost and F2 then renames
it from CfC's title. Confidence medium (code read, trigger conditions not
tested).

F6. Existing rename paths:
- `browser-bridge name <target> <label>` (scripts/browser-bridge:260) renames
  panels.json, then queues `tabGroup.rename` up to 8 times by title.
  The server endpoint `/panels/<x>/rename` (server/server.py:3582) accepts
  only `[A-Za-z0-9_-]`, no spaces, and only for registered panels.
- `/browser/rename-last-tab` (server/server.py:3220) renames by tab id with
  a color, picked by `_pick_unique_color()` (server/server.py:361), which
  prefers colors not in `tab_group_color`, else LRU. Allows spaces, 40 chars.
- The extension handles `tabGroup.rename` with `tab_id` + `color` via
  `chrome.tabGroups.update(tab.groupId, {title, color})`
  (ui/extension/background.js:398-422). Confidence high.

F7. Registry facts. panels.json holds only registered panels, keyed by
name: `{to, tab_id, auto_registered_at}`. A panel is registered on its first
successful reply (server/server.py:2585-2598), not on open. It is `{}` on
this PC right now. `discovered_panels` is memory only, with `last_seen`, and
drops entries after `PANEL_GRACE_S = 180` (server/server.py:276).
`last_tab_per_pane[pane].opened_at` is memory only. No persistent open time
exists today. Confidence high.

F8. Busy signals that exist today:
- server: `in_flight` items carry `tab_id`, `streaming_ids`, `outbox` items
  (server/server.py:146-157, `/panels/activity` at 2140);
  `last_active_tab[tab_id]` = time of last /reply.
- panel DOM: `button[data-testid="chat-input-stop"]` while answering;
  `delete_chat` already refuses then (scripts/bridge-close-panel:84).
- group title prefix ⌛ (F3), visible in the extension's push
  (`group_title`, server/server.py:3384).
Confidence high.

F9. Deleting a chat needs the panel to draw. `delete_chat` activates the tab
(`chrome.tabs.update(id,{active:true})`) and, if the panel still does not
draw, raises the bridge window with window-keys.ps1, focus only
(scripts/bridge-close-panel:86-93). With the occlusion flags that bridge-ready
and bridge-profiles.cmd use, a covered window keeps drawing, so the raise
should not be needed (unverified live). A raise during an unattended sweep
would steal the user's focus.

F10. Tab ids do not survive a Chrome restart and side panels do not reopen.
After a restart the chats still exist in claude.ai but no panel shows them.
Deleting those needs `delete-tasks`, which opens a new panel by Ctrl+T/Alt+W
in the bridge window (scripts/bridge-close-panel:269), so it takes focus
briefly. Confidence high for code, medium for Chrome behavior.

## Recommended design

Naming (G6). `open-panel --name <task>` keeps today's flow, then:
1. Writes `{tab_id, name, owner_pane, opened_at}` to a new
   `~/.config/claude-web-bridge/panel-meta.json` at once, keyed by tab id.
   This is the TTL clock and the place the name waits until a group exists.
2. When the group appears (the extension's push shows a `group_id` for the
   tab), the server queues one `tabGroup.rename` by tab id with name and
   color. One code path, no title matching, no 8-try loop.
3. Color: our `_pick_unique_color()`, seeded from the live colors in the
   push (`tab_group_color`), so it matches CfC's own rule (F2) and accounts
   for groups opened by hand. Least used first, palette order breaks ties.
4. Name rule: lowercase words joined by `-`, at most 30 chars, so it fits
   the tab strip and passes `/panels/<x>/rename`. The caller gives the task
   name. The server registers the panel in panels.json under that name at
   open time instead of waiting for the first reply.
5. Fix F4 (🔔 prefix) via %7 first, since G5 depends on it too.

Cleanup (G7). A sweep thread in server/server.py, next to
`panel_close_watcher`, every 60 s:
- Candidates: entries in panel-meta.json with `now - opened_at >= TTL`
  (`BRIDGE_PANEL_TTL_S`, default 18000).
- Skip a panel if any of these holds: an `in_flight` or `outbox` item for
  its tab, title prefix ⌛ or 🔔, `last_active_tab` newer than 10 min, or a
  task in `tasks` still open. Skipped panels are retried next minute.
- Delete by running `bridge-close-panel <tab> --delete --no-raise` (new
  flag) in a worker thread, one panel at a time. `delete_chat` re-checks the
  stop button right before the Delete click, so a reply that starts in the
  gap still blocks it.
- `--no-raise`: if the panel does not draw after the tab is activated, exit
  with a "deferred" code instead of raising the window. Three deferrals in a
  row: one bridge-notify popup "Could not clean up <name>. Open?" (G4).
- On success: drop the entry from panel-meta.json and panels.json
  (`/panels/forget`), mark it closing so no "closed" notice goes to a pane
  (`mark_closing`, already in close_group).
- Orphans (F10): panel-meta.json entries whose tab is gone keep their chat
  id (`cse_...`, read from the iframe URL when the panel is registered). The
  sweep does not open panels on its own. It lists them, and the
  terminal skill tells agents to run `delete-tasks` when the user is not typing.
  Storing a chat id and an open time is metadata, not content, so it fits
  patch note #21, but the lead should confirm.

## Rejected options

O1. Use CfC's own `createdAt` from its `chrome.storage.local` as the clock.
Read-only via its service worker, which we already evaluate in. Rejected as
the main source: private, minified key `K.TAB_GROUPS`, can change in any CfC
update. Kept as a fallback for panels the user opened by hand (unverified key
name).
O2. A separate `bridge-sweep` script on a systemd timer or the Windows
watchdog. Rejected: it cannot see `in_flight`, `outbox` and
`last_active_tab`, which are server memory, so it would need a new endpoint
anyway and two processes would race on panel-meta.json.
O3. Leave naming to CfC (F2). Rejected: The user wants the task name, and CfC's
title comes from the chat text, not from the terminal agent's task.
O4. Close only the group and keep the chat. Rejected: The user asked for both to
be deleted.

## Risks

R1. CfC re-groups (F5) and the name falls back to CfC's title. Mitigation:
the server re-applies name and color when the push shows a different title
for a tab in panel-meta.json, at most once per minute.
R2. A CfC update changes prefixes or the "Claude" default title. Mitigation:
G6/G7 tests run after each CfC version change (`1.0.102` now).
R3. Deleting while the user reads the chat. Mitigation: skip if the bridge
window is focused and the panel's tab is active (`chrome.windows.getLastFocused`).
R4. `delete-tasks` for orphans steals focus for about 1 s. Only run by an
agent, never by the sweep.
R5. TTL from open time deletes a long task at 5 h even if idle only 11 min.
Decision for the user: TTL from open time (their words) or from last activity.

## Tests

T1 (G6). `open-panel --name test-naming` three times in a row. Pass: each
time panels.json, panel-meta.json and the Chrome group title show
`test-naming` (CfC prefixes allowed) within 10 s of the first reply, and the
three groups get three different colors not used by other open groups.
Read colors from `chrome.tabGroups.query({})` in our extension.
T2 (G6). Send a message so CfC generates a title, wait 30 s. Pass: title is
still ours, prefix changes ⌛ to ✅ only.
T3 (G7). `BRIDGE_PANEL_TTL_S=120`. Open 3 panels: A idle, B with a long
task running at minute 2 (ask for a slow multi-page task), C with a
permission prompt pending (🔔). Pass: A deleted at 2-3 min (chat gone from
Recent tasks, group gone per `chrome.tabs.query`), B deleted only after its
reply finished, C kept while 🔔, no "closed" line in any pane, the user's
foreground window unchanged (log `GetForegroundWindow` before and after).
T4 (G7). Race: start a reply on A one second before its TTL. Pass: A is
not deleted mid-reply (stop button check), deleted next sweep.
T5 (G7). Restart Chrome with one panel in panel-meta.json. Pass: the sweep
lists it as an orphan with its chat id and opens nothing.

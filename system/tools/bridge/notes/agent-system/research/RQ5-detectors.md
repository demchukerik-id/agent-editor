# RQ5 Detectors: signed out, permission prompt, login wall, irreversible stop

Owner: claude-pane-21. Date: 2026-10-25. Research only, nothing changed.
The bridge Chrome was not running (CDP 9334 unreachable), so no live DOM was
read. Claude for Chrome (CfC) facts come from its installed bundle, version
1.0.102, under
`C:\Users\<you>\AppData\Local\chrome-debug\Default\Extensions\fcoeoabgfenejglbffodgkkbkcdhcgfn\1.0.102_0\`
(minified JS, cited by file and the string or i18n id found there).

## How the panel is built (needed for every detector)

F1. The side panel is the extension page `sidepanel.html?tabId=N`. It hosts
the claude.ai iframe `https://claude.ai/cic/new?surface=cic_sidepanel`
(sidepanel-BYbpfNZ8.js, `Fw`). The chat, including permission prompts, is
drawn by the iframe. The extension page asks the iframe over a MessagePort:
`postMessage({type:"PERMISSION_REQUEST", requestId, prompt})`
(sidepanel-BYbpfNZ8.js, `requestPermission`). Confidence high (code read).
The claude.ai iframe code is served live, so its exact DOM cannot be read
from disk. Unverified until Chrome runs.

F2. CfC keeps a status prefix on the tab group title: ⌛ working, 🔔
permission prompt waiting, ✅ done (`addLoadingPrefix`,
`addPermissionPrefix`, `addCompletionPrefix` in mcpPermissions-BAI1woDG.js).
The sidepanel calls `addPermissionPrefix` whenever `permissionPrompt` is set.
Our extension already pushes every group title to the server every 3 s
(ui/extension/background.js:194 `pushDiscoveredPanels`, :8
`TABS_PUSH_INTERVAL_MS = 3000`). Confidence high (code read).

F3. CfC sends its own Chrome notification "Claude had to pause / Your
permission is needed to continue" when a permission prompt appears, only if
its notification setting is on (`"enabled"===W`, i18n `x8JhFG5A3f`,
`qEqMmrx/MW`). Windows shows it as a normal Chrome toast. Our code cannot
read another extension's notifications. Confidence high (code read).

F4. The server already reads Chrome's target list once per second
(`panel_close_watcher`, server/server.py:1368, `CLOSE_POLL_S = 1.0` at :311,
`/json/list` in `_cdp_probe_sidepanels` :730). Each probe also spawns
`sh -c "ip route ..."` (:746), a process per second. Not part of this RQ,
but any detector that reuses this probe should cache the gateway.
Confidence high.

## (a) The Claude extension is signed out

F5. The signed-out screen is drawn by the extension page, not the iframe.
Texts: "Log in" (i18n `odXlk858Gb`), "Your session has expired"
(`2ZM4JNJI7K`), "Sign in again to continue using Claude in Chrome."
(`ahcT/xfBaf`), in SchedulingFields-BO05sFDK.js. A second screen shows when
the iframe cannot load: "Already signed in? Check that the Claude extension
has access to claude.ai under chrome://extensions → Claude → Site access."
(`svPMOhpSDs`, sidepanel-BYbpfNZ8.js). Confidence high for the strings,
unverified which one a real sign-out shows.

Signal: in `/json/list`, a `sidepanel.html?tabId=N` target with no child
target (`parentId`) whose url starts with `https://claude.ai/` for more than
5 s. Only then evaluate in the sidepanel target:
`document.body.innerText` contains "Sign in again" or "Your session has
expired" or a button "Log in". Cost: zero extra CDP calls while signed in.
Also a dispatch that fails with "no chat frame" from the daemon
(daemon/cdp_daemon.py:801 mentions "a login screen") should trigger the same
check.

## (b) An "Allow this action" prompt is waiting

F6. Prompt buttons (sidepanel-BYbpfNZ8.js): "Allow this action"
(`6Ss5IpaxlL`), "Allow once" (`O2tb5KUxpc`), "Decline" (`pvtgR26QWY`),
"Always allow actions on this site" (`IjBl43b/I/`), "Approve plan"
(`K8niogJNQY`). In cic mode the iframe draws them with its own copy of these
strings (unverified, F1).

Signal, primary: group title starts with 🔔 in the extension push (F2). No
DOM read, no extra load, works for panels the bridge did not open.
Signal, confirm: one evaluate in the cic iframe for a button whose text is
"Allow this action" or "Allow once". Needs live Chrome to confirm the
selector.
Debounce: fire once per prompt, when 🔔 has held for 2 pushes (about 6 s),
so a prompt the user answers at once makes no popup.

## (c) The agent hit a login wall it cannot pass

No CfC signal exists for this. CfC only refuses to create accounts or bypass
captchas ("Claude will not purchase items, create accounts, or bypass
captchas without input", i18n `zPbO6HcY5Z`).

Signals, in order of trust:
1. The agent says so. The briefing (G10) asks, in the user's words, to write a
   plain sentence when it cannot sign in, for example "I can't sign in to
   <site>, I need you." The server matches that sentence in the finished
   reply (server/server.py, the /reply handler at :2547). Cheap and exact,
   but depends on the agent following the brief.
2. Page state, as a check: the active tab of the agent's group shows a
   visible `input[type=password]` and the panel is idle (no ⌛) for 60 s.
   Our extension can run this with `chrome.scripting.executeScript` (it has
   `scripting` and `<all_urls>`, ui/extension/manifest.json) only for tabs
   in that agent's group, only when the panel goes idle. No password value
   is read, only whether the field exists and is visible.
3. URL hint: login paths such as `accounts.google.com/`, `/login`,
   `/signin`, `/auth` in the group's tab urls (from the existing tab push).
   Weak alone, used only to word the popup.

## (d) The agent stopped after a hard-to-undo step

No DOM signal can tell that a step was irreversible. Only the agent knows.

Signal: the authorization document (G2) asks the agent, in the user's words, to
stop and say "I stopped because <what happened>" if it did something by
mistake that is hard to undo. The server matches the reply as in (c)1. A
second check: the reply ends while the group title has no ✅ and the stop
button is gone (turn ended without completion), which only raises the
popup's priority, never fires it alone.

## Recommended design

One detector loop in the server, no new process:
- Every extension push (3 s): read group title prefixes for (b), and pane
  ownership from panels.json/panel-meta.json (RQ6).
- Every existing `/json/list` probe (1 s): check (a) by the missing iframe
  child, then confirm with one evaluate.
- On each finished reply: match the two plain sentences for (c) and (d).
- On a panel going idle: one `executeScript` in its active tab for (c)2.
- Each event calls `bridge-notify` (RQ4/G4) once, with the panel's tab id
  for the Open button, and posts a one-line note to the owning pane.
  Deduplicate per (tab id, event kind) until the state clears.

## Rejected options

O1. Hook CfC's MessagePort or read its zustand store
(`permissionPrompt`, `permissionMode`) by injecting into the extension page.
Rejected: touches CfC's safety flow, which the hard rules forbid, and breaks
on any CfC update.
O2. Polling the iframe DOM for every panel every second. Rejected for load:
10 panels would be 10 evaluates a second. The 🔔 prefix gives the same
signal for free.
O3. Rely on CfC's own notification (F3) only. Rejected as the main path:
no Open-on-the-right-tab button, not the user's popup design, and it is off by
default. Worth turning on as a backup; decision for the user.
O4. Reading CfC's `chrome.storage.local` for auth state. Rejected: it holds
OAuth tokens, and reading credentials is against the hard rules.

## Risks

R1. The 🔔 prefix is not in the bridge's prefix list, so name lookups miss
while a prompt waits (RQ6 F4). Fix through %7 before G5.
R2. A CfC update changes prefixes or strings. The G5 tests are re-run after
each CfC version change (1.0.102 now).
R3. The agent may word (c)/(d) differently. Match a few fixed phrasings and
also test with G10's briefing.
R4. `executeScript` in a site page is visible to that page's scripts in
principle. It reads only element presence, runs only when the panel is idle.

## What needs live Chrome

L1. Which signed-out screen appears and whether the iframe child disappears
(sign out of claude.ai in a test profile window, or revoke the extension's
site access).
L2. The iframe's DOM for the permission prompt (set a site to "Ask before
acting" and ask the agent to click on it).
L3. Whether 🔔 is set in cic mode the same way (F2 code path is in the
extension, so expected yes).
L4. Prefix timing: how long after a prompt appears the push shows 🔔.

## Tests

T1 (a). In a test profile, sign out of claude.ai with a panel open. Pass:
one popup within 10 s, none while signed in over 30 min of normal use.
T2 (b). Site permission "Ask before acting", ask for a click. Pass: popup
within 10 s of the prompt, none if the user answers within 5 s, a second popup
for a second prompt only.
T3 (c). Ask the agent to open a site whose login 1Password has no item for.
Pass: popup "<agent> can't sign in to <site>" with Open landing on that tab.
T4 (d). Stage an irreversible step on a test page (a "Delete" button that
writes a log line). Pass: agent stops, popup within 10 s of the reply.
T5. Load: 10 idle panels, measure server CPU for 10 min with and without
the detector. Pass: no measurable difference (under 1 % of one core).

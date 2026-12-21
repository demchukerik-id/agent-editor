# Argus round 3 review (2026-11-06)

Confirmed: B1-B8 are all in and read correctly (A9 rewritten, the spike first in step 2, supervisor, timeout rule, interrupt fallback, cap rule, download tool, reply-shape test, ~1 GB worst case).

New from Erik (his words): "One of the important things for safety is making sure it's protected from the outside environment ... keep checking the system and re-checking it, so we eliminate all the bugs, or think them through, before building. But if a build is required to find out about a bug, then of course that can be done in an efficient way."

The plan has no section on outside threats. These are round 4 findings, C1-C8:

C1 (blocker) A localhost server is reachable from every web page. Any site open in Chrome can call `fetch('http://127.0.0.1:7777/...')` or open `new WebSocket('ws://127.0.0.1:7777')`. DNS rebinding gets around same-origin. On the WebSocket upgrade and every HTTP route: accept only `Origin: chrome-extension://<our pinned id>`, accept only `Host: 127.0.0.1:7777` (blocks rebinding), keep the token in a header (never in a URL or query), and reject everything else with no detail in the reply. Test it from an ordinary page and from a rebinding-style Host header.

C2 An unpacked extension's id comes from its folder path. Set `key` in manifest.json so the id is fixed on both PCs, and allow-list that id on the server.

C3 (verify now) CDP 9333 and the forwarder on 9334 give full control of every logged-in session in the bridge Chrome. The bridge server binds 127.0.0.1 (checked: `ss` shows 127.0.0.1:7777). The Windows side was not listening when I checked, so its addresses are unverified. Add a check: `netstat -ano` while the bridge Chrome runs shows 9333 and 9334 on 127.0.0.1 only, and Windows Firewall blocks both from the network. Also check that WSL mirrored networking, if it is on, does not publish 7777 to the LAN.

C4 The extension must take tool commands only from its own service worker's WebSocket. No `externally_connectable`, no `onMessageExternal`. Content scripts never relay page messages into tool calls. Keep permissions minimal and list each one with its reason.

C5 Leaks from prompt injection: a page can tell the agent to carry data from another tab (mail, a bank page) to an attacker URL. Beyond high-risk confirmation, consider a per-task domain scope: an agent may only navigate to domains the task named or that Erik allowed in the panel. State the leftover risk to Erik plainly in R1.

C6 Secrets at rest: the token file and the browser agents' transcripts (page text, screenshots) are 0600 and deleted under the 5 h rule. Passwords are never read (C7), and screenshots of password fields are blurred or skipped.

C7 Supply chain: MV3 already forbids remote code. Pin every dependency of the MCP server and supervisor (or use only the standard library), and add no extension update URL.

C8 Make the outside-threat checks part of the gate: one T9 security case each for C1, C3 and C4 (a page tries the server, CDP and the extension's message API, and all three fail), run before step 6.

After C1-C8 are in, one more round from me. If it finds nothing new, show Erik the final plan.

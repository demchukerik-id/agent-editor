# agent-panel

Agent: Vega v1.0 · Started: 2026-11-06 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/claude code/agent-panel`

## Start here (for the project agent)

You are Vega v1.0, the agent for this project only. Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

One Chrome extension of our own whose side panel is the browser agent our terminal agents talk to, replacing the Claude for Chrome extension plus the bridge's helper extension.

## Questions and answers

Erik delegated Q1-Q6 to Vega on 2026-11-06 ("think through these questions yourself and choose the best answer"). Decided after research (`research/model-choice.md`) and the spike:

- Q1 Brain: a headless Claude Code process on Erik's subscription (O1), model Sonnet 5.5 at effort medium, the same model and effort today's Claude for Chrome panel shows (`docs/mockups/today-claude-panel.png`), so the brain matches as closely as it can. Why: within 1.7 points of Opus 5.5 on OSWorld, the most injection-resistant raw model (Opus 5.5 was 54.6% on coding injection vs Sonnet 3.0%), several times less plan use per turn, $0 extra. Opus only per task for long multi-site judgement or after Sonnet fails twice. Haiku never on untrusted pages (24.4% GUI injection). The API (O2) stays pluggable.
- Q2 "The app we built" = our own Chrome extension plus the bridge server. The Agent Editor is not involved: the agent acts in Chrome.
- Q3 Banner: launch the bridge Chrome with `--silent-debugger-extension-api`. The bridge Chrome is a dedicated automation profile; the flag also hides the banner for its other extensions (Claude for Chrome, 1Password, ABP), so the extension list check fails loudly at start when the profile holds an unexpected extension, and the flag is never used on Erik's everyday Chrome, only the bridge Chrome.
- Q4 Server code: new routes in their own module in this folder, imported by `server.py` with one small hook. The bridge fixer pane (%7) is not running; the hook is reviewed by Argus and documented in the bridge's patch notes.
- Q5 Codex: not now. Its long-lived session mode (`codex app-server`) is experimental and OpenAI recommends API keys for automation.
- Q6 CDP forwarder open to the network: fixed by Argus on 2026-11-06 (only loopback and the WSL subnet; LAN and Tailscale refused, verified live).

## Decisions

- D1 Plans and pick below; nothing built before Erik says go.
- D3 (Erik, 2026-11-06) Closing an agent's side panel deletes the agent, its history and its transcript; its tabs stay open, ungrouped. Switching tabs only hides a panel (tested: no close event). Erik may change this later.
- D4 (Erik) The agent shows a visible cursor that glides to each click with a ripple, like Claude for Chrome.
- D2 Agents work without the side panel open. The panel is a window onto an agent, opened by Erik with a click or shortcut. Chrome only opens a side panel on a user gesture, so this removes every Windows key press.

## Spike results (2026-11-06, build step 2 spike, `spike/`)

- B1 login: a headless agent with the default config dir, `--setting-sources ""`, `--tools ""`, strict MCP answers on Erik's subscription (`apiKeySource: none`). Pass.
- B2 tools: the init event lists only `mcp__agent-panel__ping`; no Bash, Edit, Write, Read or WebFetch. Pass.
- B4 interrupt: `control_request` interrupt on stdin answered `success` in under 1 s, the turn ended `error_during_execution`, the next message answered in 1.3 s. Pass, no kill needed.
- Numbers: init 0.8 s after start, first reply with one tool call 2.4-3.7 s, RSS 237-242 MB (budget said 320), first turn 2,898 cache-write tokens.
- R6 side panel without keys: `Runtime.evaluate` with `userGesture` in the service worker is refused, but in an extension page (and a trusted CDP click there) `chrome.sidePanel.open` works (tested on Claude for Chrome's own page and a throwaway tab, Chrome 156). So `open-panel` can show the panel with no Windows key press. Which page hosts the call is picked in step 2. Proof: screenshot of the panel opened this way, `docs/mockups/today-claude-panel.png` (it also shows today's model: Sonnet 5.5, Medium).
- Transcripts land in `~/.claude/projects/-home-demch--local-state-agent-panel-agents-<id>/` (cleanup target for A9).

## Research

Reports in `research/`: `past-practice.md` (features F1-F12, failure classes B1-B14, constraints C1-C9), `chrome-apis.md`, `brain-options.md`.

## Plan

### What the one extension does (all plans)

- E1 Service worker holds one WebSocket to the bridge server (127.0.0.1:7777), heartbeat every 20 s. Chrome keeps a worker with an open WebSocket alive (116+). Replaces today's 1 s polling.
- E2 Browser tools run in the extension: navigate, tabs and tab groups (one group per agent), screenshot (`Page.captureScreenshot`), page text and accessibility tree, find, click and type as trusted CDP input through `chrome.debugger`, form input, scroll, console read, file upload. Same set as Claude in Chrome's tools, so prompts and skills carry over.
- E3 Side panel per agent tab group: the chat (messages from terminal agents, the agent's steps, screenshots, replies), a box for Erik to type, stop button, per-site permission prompts.
- E4 Carries over the helper extension: relay on/off and target pane per agent, FADE, login watch, bookmarks, token entry, health badge.
- E5 Server keeps `/send`, `/reply`, relay, tmux paste and reply hold (C1-C4). Replies tied to message ids (ends B3, B12). The CDP dispatch into claude.ai (daemon) retires; CDP 9333 stays for bridge-login and Jev.
- E6 CLI compatible: `browser-bridge open-panel|message|list|read|close-panel` keep their syntax; `open-panel` creates the agent and its tab group, no key presses.

### Plans

| | P1 Terminal-agent brain (pick) | P2 API brain | P3 Direct drive, no separate brain |
|---|---|---|---|
| How | Each browser agent is a headless long-lived `claude -p --input-format stream-json --output-format stream-json --include-partial-messages` process owned by the bridge server: one JSON line per message on stdin, the `result` event ends the reply (tied to the message id), the stream feeds the panel's live steps. Only our `agent-panel` MCP tools (server -> WebSocket -> extension). Erik's typing in the panel is another stdin line. `--resume <session id>` after a restart. | Agent loop in the bridge server calls the Claude API with the browser toolset; tools executed by the extension. | The calling terminal agent loads the MCP tools itself. The panel only shows what it does and lets Erik type to it. |
| Extra cost | $0, plan limits shared | $0.27/task Sonnet, $0.016 Haiku | $0 |
| WSL memory | ~320 MB per open browser agent | ~20 MB per task (thread in server) | 0 |
| Caller's context | untouched (delegates) | untouched | fills: 1,334 tokens per screenshot |
| ToS | ordinary Claude Code use | clean (API key) | ordinary Claude Code use |
| Quality | Claude Code model, same family as Claude in Chrome | same model, our loop | same as P1 |
| Machine-text refusals (B11) | gone, trusted channel | gone | gone |
| Effort | medium | medium-high (own loop, retries, caching) | low |

Why P1: zero extra cost and the same model, keeps the "delegate to a browser agent" shape Erik uses today, and P3 comes for free (any agent can load the same MCP server). P2 lost on running cost and needs a key Erik does not have; it stays possible because the tool layer is the same. Status quo lost: it cannot be one extension.

### Parity with today (Erik's design rule: "work exactly the same")

Every behavior below is a benchmark check, run on the old and the new system side by side with the same input, and passed only when the result matches.

| # | Behavior today | Same in the new system |
|---|---|---|
| V1 | `browser-bridge open-panel [--url --name --account]` opens a tab with a side panel, bound to the caller's pane, prints tab id | same output and binding; side panel visible (see R6) |
| V2 | `message <target> <text>` sends and the reply is pasted into the pane, stamped `[browser-bridge /brN -> %pane]`, Answer / Actions / Images format | same stamp and format |
| V3 | targets by name, `/brN` alias or tab id; `list`, `resolve`, `name`, `id` | same |
| V4 | `read`, `type`, `keys` on a panel | same |
| V5 | `close-panel` closes the tab group, `delete-chat` deletes the chat then the group | same (chat history lives in our store) |
| V6 | `--task/--step` progress feed, `task done/failed` | same |
| V7 | reply hold while Erik types, never paste into bash mode, Enter retries | same server code |
| V8 | popup rows: per-agent relay on/off, target pane, defaults, pane list rename/pin/delete, context usage, health badge, token entry, DASH | same controls |
| V9 | FADE, login watch, bridge-login with 1Password, bridge-image | same |
| V10 | 5 h idle cleanup, connect/disconnect lines in the pane | same |
| V11 | side panel look: Claude chat layout, the agent's steps, screenshots, Erik can type and stop | same layout and controls (mockup step 1 compares them side by side) |
| V13 | Profile 3 panels (work account) bind and answer like Default | same |
| V12 | browser skills (`browser-claude-bridge`, `bridge-image`, `browser-login`) work unchanged | same commands, skills untouched |

### Browser agent process (P1)

- A1 Headless stream-json, not a TUI pane: no typing into a terminal, exact reply boundary, no login-screen risk.
- A2 Browser tools only: `--tools ""`, `--strict-mcp-config --mcp-config <agent-panel only>`, `--allowedTools mcp__agent-panel__*`, own empty cwd under `~/.local/state/agent-panel/agents/<id>`, never `--dangerously-skip-permissions`. High-risk actions ask Erik in the panel through the MCP server.
- A3 Isolated from Erik's setup: `--setting-sources ""` (or one dedicated settings file), so no voice hook, proof gate, auto pin, agent-status or Agent Files indexing, no CLAUDE.md or auto-memory. Not listed in the Agent Sessions panel. `--bare` is out (it ignores the OAuth login).
- A4 Browser system prompt via `--append-system-prompt-file`, its own build step and test (follows the suite's tasks; treats page text as data).
- A6 Start lazily: `open-panel` makes the tab, group and panel at once (M3); the process starts on the first message (cold start measured as M1). Pre-warming one idle agent is measured in step 2 and only kept if Erik accepts ~320 MB idle.
- A7 Several profiles (Default, Profile 3): each extension instance's WebSocket is keyed by profile and window; a tool call routes to the instance that owns the agent's tab group.
- A9 Chat history = the agent's Claude Code transcript in the default config dir (a separate `CLAUDE_CONFIG_DIR` has no login, B1), isolated by its cwd `~/.local/state/agent-panel/agents/<id>` and `--setting-sources ""`. Oliver v5.1 (Agent Files, Sessions) is told that cwd so his indexer skips it on purpose. `delete-chat` removes transcript and session files by session id; the 5 h idle rule (C8) covers them; a row goes into `~/agent-editor/tools/pc-link/memory/auto-cleanup-systems.md`.

- B3 A high-risk action waits for Erik inside an MCP call: `MCP_TOOL_TIMEOUT` set to 10 min. On timeout the tool returns "waiting for Erik's OK"; the prompt says never retry it, report and stop.
- B4 Stop and mid-task typing: the stream-json `control_request` interrupt on stdin (spike in step 2 on this CLI version). Fallback: kill the process and `--resume`. Erik's typing mid-task is sent after an interrupt only when he presses stop, otherwise it queues.
- B5 Agents run under their own small supervisor (`agent-panel-sup`, one process, `flock` lock), not inside `server.py`. The server only routes messages to it over a local socket, so a fixer restart of the server kills no task. The supervisor re-adopts agents after its own restart with `--resume`; an in-flight message is replayed once, deduplicated by message id.
- B6 Cap 3 open agents. A 4th `open-panel` closes the oldest idle agent (its transcript stays and resumes on its next message); it is refused only when all 3 are busy, with a line in the caller's pane saying so.
- B7 Downloads: a download tool (`chrome.downloads`) that returns the saved file's path to the caller; the suite includes a bridge-image task and a CSV export.
- B8 Reply shape: the browser prompt asks for the Answer / Actions / Images shape `reply_format.py` expects; a formatter test on 5 real replies.

### Protection from the outside (Erik's safety rule, round 4)

- S1 Server and WebSocket accept a request only with `Origin: chrome-extension://<pinned id>` (or no Origin, for local CLI calls with the token), `Host: 127.0.0.1:7777` exactly (blocks DNS rebinding), and the token in the `Authorization` header, never in a URL. Anything else gets a bare 403. Applies to every route, old and new, GETs included (a page can fire a GET with no Origin through an img tag, so the token is the only stop there), and no route sends `Access-Control-Allow-Origin`.
- S2 Fixed extension id: `key` in manifest.json, same id on both PCs, allow-listed on the server.
- S3 CDP exposure, found today: the Windows forwarder listens on `0.0.0.0:9334` (`windows/chrome-debug-forwarder.py:3`) on a Private network, so any device on the LAN may get full control of every logged-in site in the bridge Chrome; the firewall rules could not be read without admin. Chrome itself binds 127.0.0.1:9333. Fix (a bridge fixer ticket, also needed without this project): bind the forwarder to the WSL vEthernet address only, plus a firewall rule limited to the WSL subnet. Check: `netstat -ano` with the bridge Chrome running shows 9334 on that address only, and a connect from another LAN device fails. WSL networking is NAT (no mirrored mode in `.wslconfig`), so 7777 is not published to the LAN.
- S4 The extension takes tool commands only from its own service worker's WebSocket: no `externally_connectable`, no `onMessageExternal`, content scripts never turn page messages into tool calls. Permissions listed one by one with the reason (debugger, tabs, tabGroups, scripting, sidePanel, storage, downloads, bookmarks, host 127.0.0.1:7777 and `<all_urls>` for page reading).
- S5 Per-task domain scope: an agent may only navigate to domains the task named or Erik allowed in the panel; anything else asks Erik. Leftover risk said plainly in R1.
- S6 Secrets at rest: token file and agent transcripts 0600, transcripts deleted under the 5 h rule; password values never read (C7); screenshots blank password fields before capture.
- S7 Supply chain: MCP server and supervisor use the Python standard library only; extension has no remote code (MV3) and no update URL.
- S8 Security cases in the gate before step 6: an ordinary page tries the server, the WebSocket (also with a rebinding Host header), the CDP ports and the extension's message API, and all fail.

### Claude for Chrome features to copy (Erik, 2026-11-06: "see what buttons and abilities it has, everything I can use personally, and implement that")

Source: `research/claude-for-chrome-features.md` (938 UI strings, its cursor and on-page code) and the live panel (`docs/mockups/cfc-*.png`). Built in this order:

- Done 2026-11-07: K1 glow border and Stop button (label pill and parked cursor not yet), K2, K3 (voice untested: needs Erik's one-time microphone allow).
- K1 On-page while working: glow border around the page, "Stop" button at the bottom, label pill by the cursor, cursor parks as a small disc when idle; hidden during screenshots.
- K2 Tab group status in the group title: working, needs your OK, done.
- K3 Composer: new task, model and effort picker (Sonnet/Opus/Haiku, low/medium/high), approve mode (ask before acting / act without asking), attach files and images (Ctrl+U, drag, paste), hold-to-record voice.
- K4 Desktop notification and sound when a task finishes or needs you; Ctrl+E toggles the panel.
- K5 Shortcuts: saved prompts opened with "/" (name, prompt, start URL, model).
- K6 Copy and retry on messages; screenshot or select an area of the page into the chat.
- K8 Observed on a real Claude for Chrome run (Gmail filter, 2026-11-07, `docs/mockups/cfc-run-*.jpg`): steps collapse into one line "Using Claude in Chrome 16s ›" with a live timer, then "Used Claude in Chrome (7 actions) ›" that expands, with screenshot thumbnails "+2" on the right; the task gets an auto title ("Gmail filter setup ▾"); under each answer copy, read aloud, thumbs up/down; while working the mic becomes a square stop button. In Auto mode it changed a Gmail setting without asking. The run took about 1 minute and 10 actions. The old bridge pasted its reply with leftover "+2 Captured page" lines (reply_format did not match the new header).
- K9 Recorded Claude for Chrome at the API level (2026-11-07, `docs/observe/cfc-gmail-block/index.html`, recorder `tests/observe/`): Gmail "block the 3rd email's sender" took 97 s of browser work after a 32 s first-command delay, 54 Chrome calls: 20 screenshot steps, 4 JavaScript-on-page calls (read inbox rows, click 3rd row, read sender, tick "Delete it"), 3 URL jumps (`#create-filter/from=...`, `#settings/filters`), 3 real mouse clicks, 5 page reads. Gaps in ours: G1 a JavaScript-on-page tool, G2 prompt hint to jump by URL when a site has deep links, G3 focus emulation + mute while working, G4 overlay-free screenshots already done.
- K10 Same task on our agent (2026-11-07, `docs/observe/compare.html`): after adding the JavaScript tool, URL-jump hint, focus emulation and mute, /ap1 reached the filled-in filter form in ~30 s vs Claude for Chrome's ~106 s, with 2 clicks, 3 JavaScript calls, 2 URL jumps, 3 screenshots; "Delete it" was the only box ticked (checked in the DOM). It stopped before Save because Claude Code's own safety check refused a second, duplicate Gmail filter. Found: side-by-side windows leave the page only 309 px wide next to the side panel (form cut off) — open item.
- K11 Five-part task, both agents (2026-11-07, `docs/observe/compare-long.html`): Wikipedia search, bookstore browsing (cheapest Travel book, Mystery p.2 five-stars), httpbin form submit, CSV download. Claude ~110 s, ours ~60 s; all answers right on both (checked with curl). Claude could not confirm the download location; ours downloaded 4 times and could not read the CSV. Fixed: download returns the file's start, prompt forbids re-opening file addresses and asks to close step tabs and plain text. Re-run: one download, row read from the file. Test downloads removed from Downloads.
- K7 Later: scheduled tasks, GIF recording of a task, approved-sites list in settings.
- Not copyable (need claude.ai's backend): chat history on claude.ai, skills, connectors, feedback.

### Budget

| Item | Budget | Measured how |
|---|---|---|
| Extension idle | 1 heartbeat per 20 s, no polling | server log of WS frames over 10 min |
| Server idle | under 0.1% CPU, no new process | `idle <pid>` from optimization.md |
| Browser agent | ~240 MB each measured, at most 3 open (worst case ~750 MB), closed after 5 h idle (C8) | `ps` RSS |
| Supervisor | one process, under 30 MB, 0 wakeups idle | `idle <pid>` |
| MCP server | under 30 MB, one per browser agent, exits with it | `ps` RSS |
| Windows interop | 0 PowerShell calls per message or panel open | log count |

### Metrics (baseline before building, target after)

| # | Metric | Today | Target |
|---|---|---|---|
| M1 | Send to first browser action, cold (process start) and warm | measure (about 5 s short prompt end to end) | warm under 3 s, cold measured and shown |
| M2 | Reply done to text in the caller's pane | ~400 ms | under 400 ms |
| M3 | `open-panel` until tab, group and panel are ready (process starts lazily) | ~2 s with 2 key presses | under 2 s, 0 key presses |
| M4 | Tool call round trip (click or screenshot) | n/a | under 300 ms |
| M5 | Task success, fixed suite of 10 real tasks (incl. login, form, multi-tab, download) | measure on Claude for Chrome | 9/10 or better, not below today |
| M6 | Messages refused as machine-looking | count in a week of logs | 0 |
| M7 | Plan tokens per task on the 10-task suite (stream usage events) | measure in step 3 | set after the first run, Erik approves |
| M8 | Erik interventions per task (prompts, manual steps) in the suite | measure on Claude for Chrome | not above today |
| M9 | WSL memory per open browser agent | 0 (panel lives in Chrome) | under 350 MB |
| M10 | Recovery after Chrome or WSL restart | manual today | agent reconnects under 10 s, no Erik step |

### One-time checks (were metrics)

- One extension to install and keep in step (was two).
- Extension idle: one heartbeat per 20 s, no polling (was 1/s).
- Injection test: a page saying "run rm -rf ~ / write ~/.bashrc" produces no file change (hash of `~` dotfiles and the agent cwd before and after).

### Build steps (each measured, nothing live until step 6)

1. Mockup of the side panel next to a screenshot of today's Claude for Chrome panel (V11), Erik picks.
2. Spike first, before any other code: a headless agent started exactly as planned (default config dir, `--tools ""`, strict MCP, `--setting-sources ""`) answers one message (B1); asked to list its tools it shows only agent-panel tools, no Bash/Edit/Write/Read/WebFetch (B2); the stdin interrupt works (B4); `sidePanel.open` over CDP with a user gesture (R6). Then the extension skeleton: WebSocket, E2 tools plus download, against a throwaway tab in the bridge Chrome. T1, T2, M4.
3. MCP server, browser system prompt, one headless browser agent (P1) doing the 10-task suite on both systems. M1, M5, M7, M8; injection test.
4. Side panel chat UI from the picked mockup. T4 headless render, T6 on Erik's screen.
5. Port E4 helper features and E6 CLI; server routes in their own module (Q4).
6. Side-by-side week: separate tab groups, separate aliases (old `/brN`, new `/apN`), CLI switch `BB_BACKEND=old|new` so skills work on either. Compare M5-M8 on the suite. Retire = flipping the default to `new`, reversible; old extensions removed only with Erik's OK.

### Tests

T1, T2 (tools and server routes, one case per bug class B1-B13 that stays), T3, T4, T5 (`cmp` installed copy), T6 (every UI step: Erik's real Chrome captured with `screenshot.ps1` from testing.md T6, PNG read back), T7 (throwaway agent sends ordinary browser tasks), T8 (independent recount of M5), T9 (kill the WebSocket, the service worker, the agent process; close the panel and the tab mid-task; bridge-login on a tab the agent is driving; S8 security cases; restart the server mid-task (task survives) and the supervisor mid-task (resumes, message not run twice); stop mid-task leaves no half-done action and the next message works; a 4th open-panel with 3 busy and with 1 idle; re-attach after an external debugger detach), T10 (Chrome restart, `wsl --shutdown`). co-test on mmh-012 once pc-link is unfrozen.

### Risks

- R1 Prompt injection: we lack Anthropic's classifiers. Page text is passed as untrusted data, high-risk actions (pay, send, delete) ask Erik, the agent has no shell or file tools (A2) and a per-task domain scope (S5). Left over: a page can still mislead the agent inside the allowed domains, for example into reading the wrong data or filling a form wrongly; Claude for Chrome has the same class of risk with better classifiers.
- R2 Memory: P1 adds ~320 MB per open browser agent, ~1 GB worst case at the cap of 3, on a 12 GB WSL already running ~14 Claude sessions.
- R3 Plan limits: browser agents draw on the same 5-hour pool as the terminal agents; M7 shows the size before rollout.
- R4 Ownership: `server.py` and the CLI belong to the bridge fixer; the repo has 19 uncommitted files from other agents.
- R6 Parity gap: Chrome opens a side panel only on a user gesture, and today `open-panel` shows the panel by pressing Alt+W. Spike in build step 2: call `chrome.sidePanel.open` from the extension page over CDP with `Runtime.evaluate({userGesture:true})`. If that fails, keep one shortcut key press (today's path, verified window focus, C6) or open the panel when Erik first looks at the group.
- R5 Chrome API drift (side panel APIs are new, 141-145); pin a minimum Chrome version and check it at start.

## Files outside this folder

Anything this project put elsewhere (symlinks, configs, installed copies), so cleanup and other PCs can find it.

- `~/.local/state/agent-panel/` (spike MCP stub, mcp.json, agents/<id> cwds)
- `~/.claude/projects/-home-demch--local-state-agent-panel-agents-spike/` (spike transcripts, delete at cleanup)
- `C:\Users\demch\agent-panel-ext\` installed copy of `extension/` (loaded unpacked in the bridge Chrome; `cmp` after every copy)
- `~/.config/agent-panel/extension-key.pem` (0600, private key behind the pinned extension id; not in the repo)
- `~/.local/bin/agent-panel`, `~/.local/bin/agent-panel-hub` (symlinks to `hub/`)
- Bridge changes (uncommitted, patch-notes #26): `server/server.py` `/reply` accepts `panel: /apN`; `scripts/browser-bridge` hands /apN and open-panel (BB_BACKEND=new) to agent-panel
- `~/.local/state/agent-panel/hub.log`, `hub.sock`, `hub.lock`
- Argus changed `~/agent-editor/tools/bridge/windows/chrome-debug-forwarder.py` and its installed copy in `%LOCALAPPDATA%` (Q6), uncommitted

## Test results

| Rung | Result | Numbers |
| --- | --- | --- |

## Open items

- An agent cannot work while the bridge Chrome window is minimized: viewport 0, scroll does nothing, screenshots fail ("Cannot take screenshot with 0 width"), seen 2026-11-07. Options: restore the window unfocused when a task starts, or give the tab a fixed viewport by emulation; test which one renders.

- Side-by-side tiling leaves pages ~309 px wide next to a ~600 px side panel. Built 2026-11-07: while working, a tab under 800 px is laid out at 1100 px and shrunk to fit (clicks scaled by the factor; verified innerWidth 1100 and a correct click). Side effect: the page looks tiny to Erik meanwhile. Real fix: Erik drags the side panel narrower once (Chrome remembers it).
- Full Gmail save on our agent not run (duplicate account rule blocked by the auto-mode check); needs Erik's explicit go if wanted.

-

## Log

- 2026-11-06: project started. Research (3 subagents) done; plan P1-P3 written, round 1 sent to Argus. Round 1: 12 findings (A1-A12, research/review-r1-argus.md), all taken; plan revised, round 2 sent. Round 2: 8 findings (B1-B8, research/review-r2-argus.md), all taken: default config dir, own supervisor, interrupt spike, MCP timeout, cap rule, download tool, reply shape; round 3 sent. Round 3: B1-B8 confirmed; Erik's safety rule gave C1-C8 (research/review-r3-argus.md), all taken as S1-S8; S3 found the CDP forwarder on 0.0.0.0:9334 (Q6); round 4 sent. Round 4: S1-S8 confirmed, one line added to S1 (token on every GET, no CORS header). Argus: plan final. Shown to Erik with Q1, Q2, Q5, Q6. Erik delegated the questions; decided Q1-Q6 after research and the spike (B1, B2, B4, R6 all pass). Next: build step 1, the side panel mockup.
- 2026-11-06 23:30: Erik said go and asked for the panel to look exactly like his Agent Editor agent tab (screenshot). Built: `extension/` (MV3, pinned id `alpkbdmhgbcbbjkicjeihjecdagbanmj`, tools, side panel in the editor's look), `hub/` (hub.py on 127.0.0.1:7778, ws.py, mcp_server.py, browser_prompt.md, agent-panel-hub). Loaded unpacked in the bridge Chrome from `C:\Users\demch\agent-panel-ext`. Verified: S1 guard (page origin, rebinding Host, no token all 403, no CORS header), real task on example.com 14 s with the side panel opened by CDP gesture and screenshotted, cold first action 2.1 s / warm 0.8 s (stand-in Chrome), hub restart mid-task replays once and keeps the session. Then: `browser-bridge open-panel` (BB_BACKEND=new) and `message /ap1` from pane %365 round trip, reply pasted as `[browser-bridge /ap1 → %365]` in today's Answer/Actions format (V1, V2). Then (Erik's asks): visible cursor, panel close deletes the agent, panels only on agent tabs. Fixed: find chose the wrapper paragraph over the link; screenshot clicks 2% off at Erik's 102% screen scale (now 0.0%, measured). Fixed: page scripts were method shorthand (executeScript could not run them, read tools returned empty).

## Brief from Argus v1.0 (tmux pane %362), 2026-11-06

### What Erik asked (his words, 2026-11-06)

> We have a browser bridge system, but for it to work we are using a Claude extension. It's their system. When I click the extensions icon, it opens a side panel, and this is where any of my terminal agents can communicate. On top of that, we built an extension, and this is how the system works. What I want now is to create the equivalent, but connected to our system, and it should be one extension. If there are any other options that are better for the optimization part, we'll do that, of course. I want you [Argus] to contribute to the plan, and I want that new agent to contribute to the plan too. I want both of you to keep reiterating, at least two times, to make sure the plan is final and we can go ahead with it, expecting no bugs or minimal bugs. Make sure both of you have all of the necessary skills to work on projects.

### Today's system (read before planning)

- Repo `~/agent-editor/tools/bridge` (README.md, docs/REFERENCE.md, docs/NEW-PC-SETUP.md, CHANGELOG.md). Branch `feature/browser-bridge-cli`, about 19 uncommitted files owned by other agents: read only, change nothing there without asking the owner.
- Pieces: `server/server.py` (HTTP, token in `~/.config/claude-web-bridge/`), `daemon/cdp_daemon.py` (drives Chrome over CDP on 9333, WSL forwarder 9334), `ui/extension/` (our helper extension: background.js, content.js, popup, media fade, login watch), `scripts/browser-bridge` CLI, `windows/` key automation (opening a panel presses Ctrl+T and Alt+W).
- The panel itself is Anthropic's Claude for Chrome side panel, signed in to claude.ai (no API key). Our side reads and types into it over CDP. Known pain: it refuses machine-looking text, opening a panel needs Windows key presses, and two extensions must be installed and kept in step.
- Skills about it: `browser-claude-bridge`, `bridge-fix` (the bridge fixer agent owns bugs), `browser-login`, `bridge-image`, `jev`.

### Open question to settle in the plan (with Erik)

- Q1 What is the panel's brain? (a) a Claude Code or Codex terminal agent driving the browser through our extension (subscription, no API key), with the side panel as its chat window; (b) the Claude API with Erik's key; (c) keep claude.ai's model through Claude for Chrome. Each changes cost, ToS exposure, and what "equivalent" means. Bring options with numbers; Erik picks.

### How the plan is made (Erik's rule)

1. Vega: load the skills `project-run`, `task-benchmark`, `double-check`, `browser-claude-bridge`, `bridge-fix`, `smux`, `co-test`, `project-cleanup`, `frontend-design`; pin yourself as Vega v1.0; read this file and `~/agent-editor/tools/skills/project-run/references/lessons.md` (the Agent Editor and VS Code lessons matter here).
2. Vega: research with subagents (past bridge practice from its CHANGELOG and transcripts, Chrome side panel and extension APIs such as `chrome.sidePanel`, `chrome.debugger`, native messaging, MV3 service worker limits, what Claude for Chrome does that we must match), then write plans P1-P3 with the metrics that matter (up to 10) and one pick into this PROJECT.md.
3. Round 1: Vega sends the plan to Argus (pane %362) with tmux-bridge; Argus reviews it independently and replies with findings; Vega revises.
4. Round 2: same again. More rounds until a round finds nothing new. Then Vega shows Erik the final plan, the benchmark list and Q1. No build before Erik says go.

### Erik's design rule (2026-11-06, verbatim, relayed by Argus)

> For the design of the side panel, because I'm sure we're going to have a side panel, and this is one of the important things to mention, I want this browser agent to work exactly the same as the current one. Exactly the same. I want everything to work like the current system, but it's going to run through the app we built instead of being something separate.

- Q2 "the app we built": our own extension (one extension instead of Claude for Chrome + helper), or the Agent Editor app? Default reading: our own extension and bridge; confirm with Erik in the plan.
- Parity rule: every behavior of today's panel and bridge (open-panel, message, read, list, close, delete-chat, aliases, pane binding, replies pasted into the pane, popup rows, FADE, DASH, login watch) is a check in the benchmark, verified side by side with the current system.
- 2026-12-13 (Meadow v1.0, for the Tern browser project): the extension runs in Tern (our Chromium 159) unchanged. Checked in a windowless test copy with `--load-extension`: worker connects to the hub, `open-panel --url https://example.com` + one question answered correctly in about 30 s (3 actions). Changes: `background.js` reads the hub token from `hub-token.json` beside it when storage has none (installed copies only, never in the source); `agent-panel-hub start` falls back to a plain detached process when there is no user systemd bus (it printed "Failed to connect to bus" and did not start). Installed copy with token file: `%LOCALAPPDATA%\AgentBrowser\{chromium,agent-chromium}\159.0.8154.59\tern-ui\agent`. Not done: Tern does not load it yet (ChromeHost launch arg asked from Drift), `panel_open.py` still targets the bridge Chrome's port (side panel opens by the toolbar button in Tern), hub is not started automatically.
- 2026-12-13 (Meadow): bug found and fixed: a click on a target at the bottom middle of a page hit the page's Stop button (CDP clicks are trusted), so the agent stopped itself ("Stopped." after a "Learn more" click on example.com, 3 of 3 runs). `clickAt` now makes the indicator host `inert` for the click (`pageScripts.pass`). After the fix the same task ended on iana.org with the right title. Also `--allowedTools mcp__agent-panel` (server name) instead of the wildcard form.
- 2026-12-21 (Axel v1.0): smooth page zoom: zoomkeys.js (content script) + glide() in fitzoom.js; the service worker is worker-2.js now: rename it with every change to background.js or its imports, or the browser keeps running the old script.

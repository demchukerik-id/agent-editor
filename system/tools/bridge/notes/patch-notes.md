# Browser Bridge — Patch Notes

Things we decided to build but have **not** built yet. Nothing here is live.

Status: 🔴 not started · 🟡 in progress · 🟢 done

---

## 1. Pre-flight profile check 🔴

**What happened**

I opened the Chrome profile and handed it to you as ready. It wasn't — the browser-bridge extension was missing from that profile, even though you had connected it in an earlier session. You had to load it yourself.

**What should happen instead**

Before I ever tell you a profile is ready, I check it and fix what's missing. Three things, every time:

| # | Check                               | Why it matters                             |
|---|-------------------------------------|--------------------------------------------|
| 1 | Extension installed in this profile | Bridge has nothing to talk to without it   |
| 2 | Extension pinned to the toolbar     | No hunting through the puzzle-piece menu   |
| 3 | Token saved, badge green            | Unauthenticated looks identical to working |

**The rule**

If this profile has connected before, it should come back connected. You should never have to redo setup you already did once.

---

## 2. Never hand-launch the bridge Chrome 🟢

**What happened**

Twice in a row the bridge Chrome came up with no usable debug port. First I launched it on port 9222 because `SKILL.md` says 9222. On this machine svchost holds 9222, so every CDP call hit svchost and reset. Then I relaunched on the correct port 9333 while Chrome was already running, so the existing Chrome absorbed the launch and silently dropped the debug flag. The command line still showed `--remote-debugging-port=9333` while nothing listened on that port.

**What should happen instead**

| # | Check                                    | Why it matters                                      |
|---|------------------------------------------|-----------------------------------------------------|
| 1 | Launch only via `tmux-open-browser`      | The scripts hold the right ports and the forwarder  |
| 2 | Zero chrome.exe processes before launch  | A background process hijacks it and drops the flag  |
| 3 | Confirm a listener on 9333 and 9334      | The flag in a command line proves nothing           |

**The rule**

Chrome fails silently here. It never refuses a bad launch, it just comes up without the port. So the launch is not done when the command returns, it is done when a socket is listening.

`SKILL.md` still hardcodes 9222 and has to be corrected, otherwise every agent that reads it repeats this.

Built and verified 2026-08-29. `bridge-ready` brings the whole stack up from cold and refuses to print READY until CDP actually answers and a side panel is visible. The old picker path now refuses outright and points at it.

---

---

## 3. Panel-open announcement to the latest terminal agent 🟢

**What happened**

You run several terminal agents at once. When you opened a browser agent panel, nothing told any of them it existed, so you had to say so by hand every time, and there was no rule for which agent should hear about it.

**What should happen instead**

| # | Check                                            | Why it matters                                         |
|---|--------------------------------------------------|--------------------------------------------------------|
| 1 | The extension notices the panel you opened       | The trigger is your action, not an agent polling       |
| 2 | The confirmation goes to one terminal agent      | Broadcasting to every pane is noise                    |
| 3 | That agent is the one you spoke to most recently | It is the only one whose context makes the news useful |

**The rule**

You opened the panel, so you should not also have to announce it. The agent you are actually talking to finds out on its own.

Built and verified 2026-08-29. Each agent's UserPromptSubmit hook posts to `/tmux-pane/heartbeat`, which is how "most recently spoken to" is known. The server watches the extension's discovery push for tab ids it has not seen and sends the confirmation to the winning pane. Message format is `[browser-bridge /brN → %pane] connected`.

---

## 4. Confirm the connection to the browser agent too 🔴

**What happened**

When a panel connects, only the terminal agent is told. The browser agent itself is never informed it is on the bridge, so it does not know it has a terminal counterpart, which pane that is, or how to reach back. It finds out only when a task arrives out of nowhere.

**What should happen instead**

| # | Check                                                | Why it matters                                        |
|---|------------------------------------------------------|-------------------------------------------------------|
| 1 | The panel is told it is connected, and to which pane | It can address a reply instead of guessing            |
| 2 | The message states the reply format                  | The header convention is what makes round trips parse |
| 3 | It costs one short turn, not a conversation          | Every message into a panel spends its context         |

**The rule**

A handshake is two-sided. Both ends should know the link exists and how to use it, without either being told by a human.

**Open question**

Typing into a panel makes its Claude respond, which spends tokens on every connect. Worth deciding whether this lands as a submitted message or as an unsubmitted draft the panel reads only when it next acts.

---

## 5. Stop a browser agent and ask it for status 🔴

The user is still deciding whether they want this. Recorded now so the idea is not lost.

**What happened**

A dispatched browser agent runs until it finishes. There is no way to interrupt it, and no way to ask what it is currently doing. If it is halfway through the wrong task, or has been working for minutes with no output, the only options are to wait or to take over the browser by hand.

**What should happen instead**

| # | Check                                               | Why it matters                                      |
|---|-----------------------------------------------------|-----------------------------------------------------|
| 1 | Any terminal agent can stop a running browser agent | A wrong task should cost seconds, not a full run    |
| 2 | Any terminal agent can ask what it is doing now     | Silence currently means both "working" and "stuck"  |
| 3 | Asking for status must not disturb the work         | A status check that types into the panel derails it |

**The rule**

Work you can start, you should be able to stop. An agent that cannot be interrupted or questioned is not being supervised, it is being hoped at.

**Open question**

Stop and status are different mechanisms. Stop most likely sends Escape to the panel over CDP, which Claude for Chrome treats as cancel. Status is harder, because reading the panel mid-run without typing into it means scraping its visible text rather than asking it a question. Worth deciding whether status means "the last thing it printed" or "an answer it composes on request", because the second one costs a turn and slows the work it is reporting on.

---

## 6. Replies are lost when the panel compacts its conversation 🔴

**What happened**

A browser agent finished a seven-row verification task and printed a full report into the panel. The report never reached the terminal. `browser-bridge read /br0` kept returning the *previous* batch's reply, because the server's `/panels/<id>/last-reply` still held it and was never updated.

The report was recovered by attaching to the side panel over CDP and reading `document.body.innerText` directly. The recovered text ended with `Conversation compacted`, and the panel had re-rendered the *dispatch prompt* as the newest visible turn. That is what the poller saw as `panel chat appears RESET/CLOSED — reply area empty for 45s`.

So the reply existed, was fully composed, and was discarded because the panel compacted between the agent finishing and the daemon capturing.

**Why it matters**

The failure is silent and it mimics success. `read` returns text, the text is well-formed, and nothing marks it as stale. A terminal agent that does not remember what it dispatched will write the previous batch's answers against the current batch's rows. On this task that would have put wrong vendor names into a reconciliation sheet.

**What should happen instead**

| # | Check                                                        | Why it matters                                    |
|---|--------------------------------------------------------------|---------------------------------------------------|
| 1 | Every reply carries the dispatch id it answers                | Stale text stops being indistinguishable from new |
| 2 | `read` refuses, or warns, when last-reply predates the send   | The caller cannot silently consume the wrong reply |
| 3 | The daemon captures the reply before compaction can drop it   | Fixes the loss instead of only detecting it       |
| 4 | Compaction is reported as its own state, not as RESET/CLOSED  | "Compacted" and "panel closed" need different fixes |
| 5 | A CDP DOM scrape is available as the documented fallback      | Recovery should not require improvising a script  |

**The rule**

A reply must be tied to the request that caused it. Without that link, `read` is not reading an answer, it is reading whatever happens to be in the box.

---

## 7. Archive each browser session as a readable transcript with its screenshots 🔴

**What happened**

A browser agent's work lives only in the panel. It scrolls away, it compacts, and the screenshots the daemon already captures sit in `/tmp/bridge-screenshots/<tab_id>/` under generated names with nothing tying them to the step that produced them. When a run is finished there is no record of what the agent actually saw, only the text it chose to summarise.

Across the Hubdoc verification runs this cost real evidence. Six batches of document comparisons were made against Hubdoc and Drive pages that no longer exist in any readable form, so the verdicts cannot be re-checked without redoing the browsing.

**What should happen instead**

| # | Check                                                       | Why it matters                                        |
|---|-------------------------------------------------------------|-------------------------------------------------------|
| 1 | Every dispatch writes one folder under a permanent path      | `/tmp` is wiped, and the record must outlive the run  |
| 2 | The transcript is HTML, prompt and reply in order            | It has to be readable months later without the panel  |
| 3 | Each screenshot sits inline at the step that produced it     | An unanchored image proves nothing                    |
| 4 | Images are downscaled and capped per dispatch                | The archive must not grow faster than it is useful    |
| 5 | Naming is consistent and sortable, by timestamp and tab      | An archive nobody can navigate is not an archive      |
| 6 | Writing it costs no measurable time in the dispatch path     | Archiving must never slow the work it is recording    |

**The rule**

A run that cannot be reviewed after the fact was never verified, only asserted.

**Open question**

Where the write happens. The daemon already holds the screenshots and both halves of the conversation, so it is the obvious place, but it is also on the latency path for every dispatch. Writing the transcript after the reply is posted, rather than before, keeps the cost off that path.


## 8. New panels announced to a stale pinned pane, not the agent being talked to 🟢

**What happened**

The user messaged pane `%0`, then opened a new Claude panel. The "connected" announcement went to `%1`. Two causes stacked:

1. `~/.config/claude-web-bridge/announce-pin.json` still held `{"pane": "%1"}` from Aug 30. `pick_last_active_pane()` returned the pin before looking at any heartbeat, and tmux had since recycled `%1` for a different agent. A 13-day-old pin silently owned every announcement.
2. The announcement typed into `%1` fired that pane's `UserPromptSubmit` hook, which posted a heartbeat. So `%1` became the "most recently prompted" pane, and every later panel followed it. The bridge was feeding its own routing signal.

**What should happen instead**

| # | Check                                            | Why it matters                                              |
|---|--------------------------------------------------|-------------------------------------------------------------|
| 1 | Pin yields to any heartbeat newer than the pin   | The operator typing to another agent means they moved on    |
| 2 | Bridge-injected prompts never heartbeat          | Only the operator typing counts as "talking to" an agent    |
| 3 | The pin file records when it was set             | A pin without a timestamp cannot lose to anything           |

**The fix (2026-09-12)**

- `server/server.py`: `load_announce_pin` / `save_announce_pin` carry `set_at` (legacy files use the file mtime). `pick_last_active_pane` keeps the pin only when no other live pane has a heartbeat newer than `set_at`, and logs the override. `/tmux-pane/announce-target` stamps `set_at`.
- `~/.claude/hooks/comm-contract.sh`: reads the hook's stdin JSON and skips the heartbeat POST when the prompt starts with `[browser-bridge` or `[tmux-bridge`.

**Verified**

With the stale `%1` pin still on disk, two new panels (`/br14`, `/br15`) announced to `%0`. Server log: `announce pin %1 (set 1077455s ago) overridden by newer heartbeat from %0`.

**The rule**

The agent the user last typed to gets the panel. A pin is an override only until they type to someone else.



## 9. A panel that can talk to the terminal cannot be talked to 🟢

**What happened**

New panels greeted pane `%0` ("connected as /br19"), yet every `browser-bridge message` to them failed with `unknown panel`, `browser-bridge list` showed them one moment and not the next, and `browser-bridge name <tab_id>` refused them. Half an hour went into chasing a "connection" that was already half there.

**Cause**

The bridge has two channels that share no state. Panel to terminal runs through the CDP daemon, which reads Chrome directly and needs no token. Terminal to panel runs through `/send`, which only accepts tabs the extension has pushed into the registry, and those pushes carry the bearer token. Three things starve the registry while the panel is plainly open:

| # | Starvation                                              | How it shows                                          |
|---|---------------------------------------------------------|-------------------------------------------------------|
| 1 | One Chrome profile's extension holds a stale token       | `POST /tabs 401` and `POST /panels/discovered 401` looping in `/tmp/bridge.log`, that window's panels never register |
| 2 | Side panels are tab-scoped                              | switching tabs in a window drops that tab's panel from the next push, so `list` flaps |
| 3 | A new panel greets before any push has named it         | it can reach the terminal, `/send` says `unknown panel` |

**The fix (2026-09-12)**

`server/server.py`: `cdp_sidepanel_tab_ids()` asks Chrome (`http://<wsl-gateway>:9334/json/list`, cached 3 s) which `sidepanel.html?tabId=` targets are open. `resolve_panel_name` step 2b: a numeric tab id that is missing from the registry but present in that list resolves to a live entry, logged as `resolve: tab N not in registry, found live via CDP`. `/send`, `/panel/read`, `/panel/type` and `/panel/keys` all go through the resolver, so a tab id works whenever the panel actually exists.

Operator side: a `401` loop in the log means one profile's bridge extension needs the token pasted again (popup, Bearer token, Save). It is harmless otherwise.

**Verified**

With tab 1635162023 absent from `browser-bridge list` and present in CDP, `browser-bridge message --force 1635162023 ...` dispatched, and the log carried the `found live via CDP` line. A standalone harness of `cdp_sidepanel_tab_ids()` returned both open panels.

**The rule**

If Chrome has the side panel open, the terminal can dispatch to it by tab id. The registry is a convenience for names, not a gate.



## 10. Announce loop: panels the daemon cannot drive, and panels that only looked closed 🟢

**What happened**

Pane `%2` got `[browser-bridge /brNN → %2] connected` followed by `error: no Claude side panel with tabId=... in agent 'fedbot' Chrome instance` every one to three minutes for hours, with no user action. `/br12` (tab 1635161988), a real drivable panel, was re-announced eleven times and spent a turn acknowledging each one. `browser-bridge list` flapped between two-row sets, and `/brNN` aliases pointed at a different tab from one call to the next.

**Cause**

One extension instance runs per Chrome profile and each pushes only the panels it can see to `POST /panels/discovered`. The handler replaced `discovered_panels` wholesale on every push, so each profile's panels vanished and reappeared every second push. Two consequences stacked:

1. Panels in the normal Chrome profile entered `new_tab_ids` repeatedly and were announced as "connected", then greeted over CDP. Only side panels inside the chrome-debug profile have a CDP target, so every greeting to them ended in the daemon's `no Claude side panel` error, which was relayed back to the pane.
2. Registered panels absent from the other profile's push accumulated `panel_missing_since`, were forgotten after `PANEL_GRACE_S`, then re-discovered and re-announced. That is the repeat binds on `/br12`, and the alias renumbering behind the flapping list.

**The fix (2026-09-13)**

`server/server.py`, three changes:

- `/panels/discovered` merges pushes instead of replacing. Entries carry `last_seen`; a tab is evicted only after `PANEL_GRACE_S` with no push mentioning it. Entries whose tab id is in the current push are replaced, so renames still take effect.
- `announce_new_panel` checks `cdp_sidepanel_tab_ids()` first. A tab with no side panel in the chrome-debug instance is never announced as connected and never greeted; it produces one `unreachable: this panel is not in the chrome-debug Chrome, so the bridge cannot drive it` line to the pane, once per tab id (`unreachable_noted`), then silence.
- The dead-panel sweep treats a tab that Chrome still shows over CDP as present, so absence from one profile's push can no longer forget a live panel.

**Verified**

Server restarted 2026-09-13 12:47. `browser-bridge list` identical across three calls five seconds apart, all three panels in one list. `bridge-doctor`: 0 failures. `browser-bridge message --force /br0` round trip returned `pong` into pane `%7`. In the following two minutes, 2294 new log lines and zero `announced panel`, `greeted panel`, `no side panel` or `forgot dead panel` entries.

**Not fixed here, needs the user**

- Ticket E3: connecting a panel to a pane in the popup does not set that tab's relay target, so `browser-bridge message` from that pane still returns `forbidden: owned by 'orchestrator'` and needs `--force`. The owner comes from `relay_targets[tab]` or the default, and only `POST /relay-target` writes it. That is an extension change plus a `chrome://extensions` reload.
- Ticket E4: the `401` loop from one profile's stale token is still there. It cannot trigger announces (rejected before the handler), so it is log noise. Fix is the token pasted again in that profile's popup.

**The rule**

Chrome decides whether a panel exists, not the last push that happened to arrive. A push is one profile's partial view, and absence from it is not death.

## 11. Dispatches died at the door: chat moved into an iframe, forwarder unsupervised, replies left as drafts 🟢

**What happened**

Between 2026-09-18 and 2026-09-19 every dispatch to a side panel failed, each
time with a different message: `reply text never changed from baseline`, then
`no Claude side panel with tabId=...`, then `pre-send setup failed: editor not
found`. Doctor was green for most of it. One reply that did come back read
`Thought process / Thought process / READY`, and it sat pasted but unsubmitted
in pane `%0` until the user pressed Enter themselves.

**Cause**

Four independent faults, each hiding the next:

1. The Windows forwarder (`windows/chrome-debug-forwarder.py`, 9334 -> Chrome's
   9333) had died. Nothing supervises it. Doctor reported `CDP unreachable` and
   hinted at Chrome's launch flags, which were fine.
2. The daemon's dispatch path resolved the CDP host as `DEBUG_HOST` alone. In
   WSL that was `127.0.0.1`, which is refused, and the fallback list was never
   walked on that path.
3. The September 2026 Claude for Chrome update moved the chat UI out of
   `sidepanel.html` into a cross-origin iframe at `https://claude.ai/cic/...`.
   That iframe is its own CDP target (`/json` lists it with `parentId` equal to
   the panel page's `id`). The daemon evaluated its selectors in the panel
   page, which has no composer at all. Selectors were also renamed
   (`data-testid="chat-input"`, `chat-input-send`, `assistant-message`).
4. The reply poller finalized on any `Good response` button in the document,
   so an earlier turn's button marked the new reply final mid-stream, and the
   capture took the collapsed thinking headers plus the first word. Delivery
   then pressed Enter once and never checked that the submit took.

**The fix (2026-09-19)**

- `daemon/cdp_daemon.py`: `chat_frame_target()` returns the `claude.ai` iframe
  child of a panel and is used for dispatch, the reply watch loop and late
  capture. `_candidate_hosts()` puts the WSL gateway first and `127.0.0.1`
  last and remembers the host that shows a panel; the dispatch path walks it.
  Every selector is a fallback list, newest first. `POLL_JS` finalizes on the
  current turn's own action bar, reads only `.font-claude-response`, and drops
  `Thought process` lines. Errors name the URL they looked at.
- `server/server.py`: a mid-turn agent no longer blocks delivery, since Claude
  Code queues input typed during a turn; only unsent operator input does.
  After Enter, delivery re-reads the prompt line and re-sends Enter up to
  twice if the header is still sitting there. The panel's own copy of the
  `[browser-bridge /brN → %P]` tag is stripped so headers are not doubled.
- `scripts/browser-bridge doctor`: on `CDP unreachable` it asks Windows which
  of 9333/9334 listen, restarts the forwarder itself when that is all that is
  missing, and says "Chrome is not running" only when 9333 is silent too.
  Counts daemons by argv from `/proc`, warns on duplicates.
- `scripts/browser-bridge message`: a tmux sender no longer polls `/reply`
  (those replies go to the pane, never the buffer) and prints where the reply
  will land instead of `404 not found`.
- `scripts/daemon-restart` (on PATH as `bridge-daemon`): `status|stop|start|restart`.
  Finds the daemon by argv and skips its own ancestors. `pkill -f
  "cdp_daemon.py run"` killed the calling shell three times that day.
- `ui/extension/content.js`: new selectors at the head of each list.

**Verified**

Doctor all green, one daemon, one server. Round trip to `/br14`: dispatch
logged `using chat iframe`, panel typed, sent, replied; `DONE ... ok=True`
(58 chars). Two replies then landed in pane `%0` mid-turn, submitted, clean:
the greeting acknowledgement and `OK Shot 6 Keyframe Description`.

**Still open**

- Nothing supervises the forwarder or the daemon across reboots.
- The ⌛ status prefix is not cleared when a dispatch fails.
- From ticket #10: E3 (popup connect does not set the relay target) and E4
  (stale-token 401 loop in one profile) still need an extension reload and a
  token paste.

**The rule**

Find the target by structure (`parentId`), not by assuming the chat lives in
the page you can name. And when a check fails, say which layer failed, not
which layer you guessed.

---

## 12. A closed panel tells the pane it was bound to 🟡

**What happened**

The user closed `/br14` (tab 1635164807). Nothing said so. The next dispatch to
that panel came back as `no Claude side panel with tabId=1635164807 in agent
'fedbot' Chrome instance`, which reads as a bridge fault rather than "you
closed it". The arrival path has announced panels since ticket 3; the
departure path only ever forgot them silently in the dead-panel sweep.

**What it does now**

A watcher thread polls Chrome every 1 s and, when a side panel that was
previously open is gone, delivers one line to the pane that owned it:

```
[browser-bridge /br16 → %0] closed
```

One line, once per panel, to that pane and no other.

**How it avoids ticket 10**

| Guard | Why |
|---|---|
| Reads `_cdp_probe_sidepanels()` only, never the extension push | A push is one profile's partial view; absence from it is not death |
| A failed probe is skipped, not read as an empty set | Chrome down would otherwise report every panel closed at once |
| 2 consecutive successful probes missing the tab (~2 s) | A single miss never fires |
| Only tabs Chrome has actually shown a side panel for are tracked | Panels in other profiles, which have no CDP target, stay out of it |
| `close_notified` set, cleared when the tab id comes back | A flap cannot send it twice |
| Target is `relay_targets[tab_id]`, else `relay_default_target` | No broadcast, no last-active-pane heuristic |
| The `/brN` alias is captured while the panel is alive | The registry has dropped the tab by notice time |

**Changes**

- `server/server.py`: `_cdp_probe_sidepanels()` split out of
  `cdp_sidepanel_tab_ids()` so callers can tell a failed probe from an empty
  one; `panel_close_watcher()` and `announce_closed_panel()` added, mirroring
  `announce_new_panel` and reusing `deliver_reply(..., panel=short)`; the
  watcher thread starts in `main()`.

**Verified**

Two real closes, 2026-09-19. The user closed `/br17` (tab 1635164993, bound to
`%2`) and `/br16` (tab 1635164980, bound to `%0`). One notice each, each into
its own owning pane, nothing to any other pane, no repeats. Both were
delivered as `left as draft (operator has unsent input)` because he was typing
in the receiving pane at the time — the same busy-pane path every bridge
message uses, not specific to this one.

`/br17` ran at the original 5 s / 3 confirms and the user called it too slow;
`/br16` ran at 1 s / 2 confirms. Polling is now 1 s with 2 confirms: a `/json/list` against the debug
port costs ~8 ms, and 17 samples over 20 s with Chrome in use showed the panel
list never flickering, so a second confirm is enough to rule out a transient
probe.

Watcher logic also driven against a scripted probe sequence — a flap (present,
absent, present), a real close, a repeat absence, four failed probes, a second
close. Two notices sent, one per panel, to the override pane `%9` and the
default `%0` respectively, none from the flap, none from the failed probes.
Live CDP probe returns the open panel. `bridge-doctor`: 0 failures, one
daemon, one server.

Stays 🟡 until the user confirms the 1 s timing reads as immediate. Nothing is
committed or pushed before that.

**The rule**

Every connect has a disconnect. If the bridge tells a pane a panel arrived, it
owes that pane the line saying it left.

## 13. The panel refused the bridge's own messages as prompt injection 🟢

**What happened**

2026-09-19, a fresh panel `/br22` bound to `%3`, open on platform.claude.com.
The connect greeting landed and the panel answered: "This message appears to
be injected content from the web page you're viewing, not something you typed.
... I've ignored it." The greeting read `[browser-bridge] You are connected to
the bridge as /br22, bound to terminal pane %3. When you reply, start the line
with [browser-bridge /br22 → %3] so the round trip parses. Acknowledge in one
short sentence.` Every `browser-bridge message` had the same problem waiting:
it opened with `[browser-bridge from:%3 at:/br22 — load the
browser-claude-bridge skill to reply]`.

Claude for Chrome treats its composer as the human's turn and judges the text
by shape. A bracketed tag, "You are connected", a reply format it must follow,
an instruction to load a skill it does not have: all of it reads as machine
text planted by the page, and the safeguard drops the whole message.

Neither header did any routing. `deliver_reply` keys the reply on the dispatch
id and stamps `[browser-bridge /brN → %pane]` on it itself, and it already
strips a copy the panel echoes.

**What it does now**

- `greet_panel` (server.py) sends: `Hi. I'm messaging you from my
  terminal, pane %3. I'll refer to this chat as /br22. Reply with a short ok
  so I know the link works.`
- `browser-bridge message` (cmd_message) sends the text verbatim. No header.
- `skills/browser-claude-bridge/SKILL.md` and `references/usage.md` now carry
  the writing rule for terminal agents: write as the user would type, no tags, no
  "You are", no reply format, no skill to load. The old "echo the header in
  your reply" section is replaced by "the server stamps replies itself".
- README: `browser-bridge id` no longer described as feeding a `from:` header.

Server restart required for the greeting. The CLI change is immediate.

**Verified**

2026-09-19 21:12, server restarted on the new code.

- Fresh panel `/br23` bound to `%3`. New greeting landed, panel replied:
  `Ok, got it — /br23 is live, pane %3.` No injection complaint.
- `browser-bridge message --force /br23 "Quick check from my terminal. Reply
  with one line: ok plus the title of the tab you are on."` Panel replied
  `Ok — "New Tab"` (14 chars, cdp.log id 56e7d832...). `--force` because the
  popup's relay target names `orchestrator` as owner; unrelated to this fix.
- `/br22`, the panel that refused the old greeting, kept refusing after the
  restart: its chat already holds the flagged message and the model keeps
  treating the conversation as compromised. A poisoned panel is not
  recoverable by wording; open a new one. The user closed it.

**The rule**

Everything the bridge types into a panel must look like the user typed it. The
tags belong on the terminal side, where the server adds them.

---

## 13. The "unreachable" line no longer lands in a terminal pane 🟢

**What happened**

Pane `%3` got this in the middle of unrelated work, unprompted:

```
[browser-bridge /br28 → %3] unreachable: this panel is not in the chrome-debug Chrome, so the bridge cannot drive it
```

Two problems with it. It interrupts an agent that never asked about panels,
and it is often wrong: a side panel that is still opening has no CDP target
yet, so it trips the check a second before it becomes drivable. That is how
`/br17` produced the same line yesterday while it was in fact fine.

**What changed (2026-09-20)**

`server/server.py`, `announce_new_panel()`. The branch for a tab with no side
panel in the chrome-debug instance still logs to `/tmp/bridge.log` and still
refuses to announce or greet the panel. It no longer delivers anything into
the pane. `unreachable_noted` is kept, so the log line stays once per tab id.

The operator still learns a panel is undrivable at the moment it matters: a
dispatch to it fails with `no Claude side panel with tabId=...`.

**How to undo this**

Inside the `if int(tab_id) not in cdp_sidepanel_tab_ids():` block in
`announce_new_panel()`, immediately before its `return`, put back:

```python
        if first:
            deliver_reply(pane,
                          "unreachable: this panel is not in the chrome-debug "
                          "Chrome, so the bridge cannot drive it",
                          panel=short, wait_ready=True)
```

`first` and `short` are still computed above it, so nothing else has to
change. Then restart the server:

```bash
cd ~/agent-editor/tools/bridge
kill $(ps -eo pid,args | awk '/python3 server\/server\.py/ && !/awk/ {print $1}')
setsid nohup python3 server/server.py >> /tmp/bridge.log 2>&1 < /dev/null &
```

Never `pkill -f server.py` — it matches the shell running it.

**What this does not touch**

The `connected` announcement, the panel greeting, and the `closed` notice from
ticket 12 all still deliver into the owning pane. Only the unreachable line is
gone.

**Verified**

Restarted at pid 2040306. `grep "cannot drive it" server/server.py` matches
only the comment that documents the revert. `/panels/all` answers.

**The rule**

The bridge speaks into a pane when that pane asked for something or owns the
thing that changed. A panel the bridge cannot drive is neither, so it belongs
in the log.


## 14. `keys Enter` deleted the text it was supposed to send 🟢

**What happened**

`browser-bridge type /brN --force "<text>"` returned a dispatch id and
`[type-only dispatch ok]`, and the follow-up `browser-bridge keys /brN --force
Enter` was refused:

```
error: keys-only Enter (click-send) refused: {'ok': False, 'error': 'editor empty — nothing to send'}
```

Reported by pane %3 on 2026-09-20 against `/br29` (tab 1635165646) as a size
threshold: a 32-byte line landed and stayed in the composer, 2 KB and 4 KB
vanished. That reading was wrong. Two 12-byte chunks failed the same way once
The user cleared the composer by hand, and the pattern was "exactly one dispatch
ever reached the composer".

**Cause**

`dispatch_to_sidepanel()` runs `PRE_SEND_JS` before every dispatch. That
snippet selects the whole composer and deletes it, which is right for a normal
dispatch (type then send) and wrong for a keys-only one. A keys-only Enter
exists to submit what a previous `type` left sitting there, so clearing first
destroys the payload and the click-send check then correctly reports the editor
as empty. The 32-byte line only survived because nothing pressed Enter after it.

Reproduced here: typed 1994 chars, the daemon verified 1994 chars in the
composer, the very next `keys Enter` reported `editor empty`.

**The fix (2026-09-20)**

`daemon/cdp_daemon.py`, two changes:

1. `PRE_SEND_NOCLEAR_JS`, derived from `PRE_SEND_JS` with the selection, the
   `execCommand("delete")` and the `innerHTML = "<p></p>"` reset removed. It
   still focuses the editor and snapshots the reply baseline. `keys_only`,
   `auto_submit` and `keys` are now read before step 1, and a keys-only
   dispatch gets this probe instead of the clearing one.
2. The type path reads the composer back after `Input.insertText` and compares
   it (whitespace-squashed) with what was sent. `Input.insertText` reports
   success whenever CDP accepted the call, including into a document nobody is
   looking at, so without a readback a no-op looked identical to a success. A
   mismatch now fails with the frame URL and the character count, and a success
   returns `[type-only dispatch ok: N chars in composer]`.

A third change in the same file, `chat_frame_target()`: when more than one
`claude.ai` iframe is listed under a panel (the panel navigated and the old
frame is still in the target list), each is probed for a composer and
`visibilityState === "visible"`, newest first, instead of taking the first
match. Single-frame behaviour is unchanged and costs no extra CDP call.

**Verified**

Daemon restarted with `CDP_HOST=<wsl gateway>`. Against `/br30`
(tab 1635165667): `type` of a 2039-char brief logged `typed 2039 chars,
composer holds 2039 chars`; `keys Enter` logged `editor empty = False` and
returned `[keys-only dispatch ok]`; the brief is in the archive at
`~/bridge-archive/2026/09-September/20/C-002-4.27PM/C-002.html`. The panel's
own answer was not captured: the side panel dropped out of Chrome's CDP target
list right after the submit (see "Still open" below).

**How to undo this**

In `daemon/cdp_daemon.py`:

- revert step 1 by passing `PRE_SEND_JS` unconditionally again:
  `pre = _eval_value(client, PRE_SEND_JS, timeout=10)`. The `PRE_SEND_NOCLEAR_JS`
  definition can stay, it is inert once unused.
- revert step 2 by deleting the `READBACK_JS` block through the `log(f"typed
  ...")` line and restoring `return True, "[type-only dispatch ok]"`.
- revert the frame probe by restoring the original loop body of
  `chat_frame_target()`: return the first iframe whose `parentId` is the panel
  and whose URL starts with `https://claude.ai/`, else the panel.

A pre-change copy of the file is at `/tmp/cdp_daemon.py.bak-*` for this session
only. Restart after any revert:

```bash
cd ~/agent-editor/tools/bridge
kill $(ps -eo pid,args | awk '/python3 daemon\/cdp_daemon\.py run/ && !/awk/ {print $1}')
CDP_HOST=$(ip route show default | awk '{print $3}') \
  setsid bash -c 'exec python3 daemon/cdp_daemon.py run >> /tmp/cdp.log 2>&1' < /dev/null &
```

**Still open**

- The side panel disappears from Chrome's CDP target list while the panel looks
  open, twice in this session: once with Chrome sitting on
  `claude.ai/login?reauth=1`, once immediately after a submit. While it is gone
  every dispatch fails with `no Claude side panel with tabId=...` and
  `bridge-doctor` reports `zero live side panels in Chrome`, though the panel
  stays listed in `browser-bridge list` because the extension keeps pushing it.
  Not diagnosed. Its own ticket if it recurs.
- Ticket 2026-09-18 (a 9.5 KB `bridge-image` dispatch never reaching the model)
  blamed size too. It used `message`, not `type` + `keys`, so this fix does not
  cover it and it stays open.
- Panels are still owned by `orchestrator` in the popup, so every dispatch from
  a non-owning pane needs `--force`. Unchanged by this fix, extension-side.

**The rule**

A dispatch that only presses a key must not touch the composer's contents, and
typing is not done until the composer has been read back.

## 15. Agents open, claim, close and delete panels themselves 🟢

**What happened**

Opening a panel needed the user's click on the extension icon. A new panel was
announced and greeted from whichever pane the user spoke to last (%0 on
2026-09-26), so the agent that opened it needed `--force` to send to it and %0
got `/br54 connected` lines it never asked for. Nothing closed a panel's tab
group or deleted its chat.

**Cause**

No command drove the extension, and the only way to claim a panel,
`/browser/open-tab`, also queued a `tabs.create`, so it opened a second tab.

**The fix (2026-09-26)**

- `browser-bridge open-panel` (`scripts/bridge-open-panel`): Ctrl+T then
  Alt+W in the named bridge window. First run per account sets Alt+W in
  chrome://extensions/shortcuts. Claims the panel for the caller first.
- `server/server.py` `/browser/open-tab` takes `claim_only: true`: records the
  pending claim without queuing a tab. A claimed panel is bound to that pane
  and gets no announce and no greeting (existing claim path).
- `browser-bridge close-panel <target>` and `delete-chat <target>`
  (`scripts/bridge-close-panel`): close the whole tab group from the
  extension's service worker. `delete-chat` first deletes the chat in the
  panel's claude.ai iframe (focus the title's More options, ArrowDown, D,
  click Delete in the alertdialog).
- Shared helpers in `scripts/_panel_cdp.py`. `windows/window-keys.ps1` presses
  keys only after the named window is verified in front (three tries), and
  only focuses when given no keys.

**Verified**

Fresh panel from %8, claimed (`auto-claimed new panel ... relay_target=%8`,
no line in %0), Gmail task sent without `--force` and answered, then
`delete-chat`: chat deleted, 2-tab group closed in 2.6 s, tabs gone per
`chrome.tabs.get`, deleted chat's claude.ai/cowork URL redirects to /new.
`close-panel` closed a group in 0.3 s and that chat still opens at its
cowork URL.

**Still open**

- The bridge Chrome running on 2026-09-26 lacked the occlusion flags
  (commit ac4c72d). A panel then reads hidden and never finishes opening the menu when
  the window is covered. `delete-chat` raises the window in that case.
  `bridge-ready --restart` fixes it for good.
- The daemon keeps retrying a dispatch whose tab was closed until its 30 min
  timeout and holds a worker meanwhile (ticket
  2026-09-26-cdp-sockets-drop-daemon-stuck).

**The rule**

An agent opens its own panel with `open-panel` and cleans up with
`delete-chat` (or `close-panel` to keep the chat). Windows keys are pressed
only by window-keys.ps1, after the target window is verified in front.

---

## 16. Browser-agent replies arrive as Answer plus numbered Actions 🟢

**What happened**

A reply pasted into the asking pane was the panel's raw scrape: the
"Used Claude in Chrome (N actions)" header twice, the answer, then the action
log as loose lines. The user asked for a structured reply that is quick to read.

**Cause**

`deliver_reply` only prepended the `[browser-bridge /brN → %pane]` tag and
dropped a duplicated tag. It never looked at the panel's text.

**The fix (2026-09-29)**

- New `server/reply_format.py`: `structure_reply(text)` removes the header
  lines, takes the trailing run of short action-verb lines as the action log,
  folds identical repeats to `xN`, and returns
  `Answer / <text> / Actions (N) / 1. ...`.
- `deliver_reply` (panel branch) calls it and puts the tag on its own line
  when the text was structured. Text with no header (the `connected` and
  `closed` notices) passes through unchanged, and a formatter exception falls
  back to the old one-line form.
- Tests in `tests/test_reply_format.py` (`python3 tests/test_reply_format.py`).
- Skill `browser-claude-bridge` documents the shape, how to relay it to the user,
  and when to use a browser agent (own research empty, then X and YouTube).

**Verified**

Unit tests pass, server restarted by PID and `bridge-doctor` clean, then a
real round trip to /br64: a two-page task came back as `Answer` plus `Actions (3)` (Opened example.com, Opened iana.org, Read page text). The first live try showed only the last action, because the scrape puts a private-use icon glyph (U+E082, U+E069) on its own line before each action. The formatter now strips those, with a test built from the real scrape.

**The rule**

Structure is applied on the receiving side only. Never ask the panel to format
its reply, Claude for Chrome refuses that as injection.

---

## 17. Images line in the reply, and replies no longer sit as a draft 🟢

**What happened**

1. The user wanted to see whether the screenshots of a task were kept.
2. A multi-line reply pasted into a pane whose agent was mid-turn stayed as
   an unsent draft until the user pressed Enter themselves.

**Cause**

1. The reply carried no screenshot information.
2. Reproduced 2026-09-29 by pasting a multi-line block into a busy pane: the
   first Enter was dropped, the text sat at the prompt for 6 s, a later Enter
   queued it. `_paste_into_pane` pressed Enter after 0.6 s and retried only
   twice, 0.9 s apart, so a busy TUI outlasted every retry. Its draft check
   also matched any "❯" line, so a queued message echoed above the prompt
   looked like a draft.

**The fix (2026-09-29)**

- The daemon adds `shots: {requested, count}` to its `/reply` POST. The
  server passes it to `structure_reply`, which appends
  `Images / Saved (N)` or `Not saved (none captured)` or
  `Not saved (screenshots off)`. The archive folder is created after the
  POST, so only the count is known.
- `_paste_into_pane`: settle is at least 1.2 s for a multi-line paste,
  `_draft_in_prompt` looks only at the last prompt line, and when two quick
  retries fail `_keep_submitting` keeps pressing Enter every 2 s for up to
  60 s from a background thread. It logs `reply into %N submitted after k
  extra Enter(s)` or a WARN.

**Verified**

Live replies with `Images` came back as `Saved (1)` and
`Not saved (none captured)`. The second is correct: the agent reused an
already-open tab, and the daemon only captures new tabs. Submit fix
verified with a reply that arrived while the receiving pane was mid-turn.
The old draft case is reproduced above, not re-triggered after the fix.

**The rule**

A reply that lands in a busy pane must end up submitted without the operator
touching it. The Images line reports what was kept, it does not promise a
screenshot of every task.


## 18. open-panel crashed on any PC or account it had not set up before 🟢

**What happened**

On the second PC, a clean clone of `feature/browser-bridge-cli` at `0ebae8d` plus
`./install.sh`, then:

```
browser-bridge open-panel
NameError: name 'ensure_shortcut' is not defined
```

`bridge-ready` on that PC reported server, forwarder, CDP and daemon all OK and
then `NOT READY: no Claude side panel`. `open-panel` is the only path that sets
Alt+W on a fresh profile, so the PC had no way to open a panel at all.

**Cause**

`492068a` added `ensure_shortcut`, `close_tab` and `forget_shortcut` to
`scripts/bridge-open-panel`. `0ebae8d` rewrote that file around the shared
`_panel_cdp` helpers and dropped all three definitions while keeping every call
site (lines 112, 113, 136, 141). `navigate`, used on the `--url` path at line
119, went the same way and was not in the ticket.

It never showed up here because `~/.config/claude-web-bridge/shortcut-ok`
already lists `you@gmail.com`, so `need_setup` is false and the setup
branch never runs. Any new PC, or a second account on this one, hits it on the
first call.

**The fix (2026-09-30)**

`scripts/bridge-open-panel`: restored the four definitions, adapted to the
helpers `0ebae8d` moved into `_panel_cdp`.

- `ensure_shortcut(host, target, email)` — same body as `492068a`, using
  `connect()` instead of the removed local `page()`, and recording the account
  in `shortcut-ok`.
- `navigate(c, url)`, `close_tab(host, target)` (now a one-liner over
  `close_target`), `forget_shortcut(email)`.
- `GET` / `SET`, the two `chrome.developerPrivate` expressions the setup path
  evaluates on `chrome://extensions/shortcuts`.
- A local `evaluate()` wrapper, because `_panel_cdp.evaluate` raises
  `RuntimeError` on a JS exception while this tool wants `die()`.

**Verified**

- An AST pass over the file resolves every global name (only `__file__` and an
  `except ... as e` binding show as unresolved, both false positives).
- The restored functions driven directly against the live bridge Chrome on a
  scratch tab, no keystrokes: `ensure_shortcut` navigated to
  `chrome://extensions/shortcuts`, read back `Alt+W`, added a throwaway account
  to `shortcut-ok`; `forget_shortcut` removed it; `close_tab` closed the tab.
  `shortcut-ok` is byte-identical to before the test.
- `browser-bridge open-panel` returned tab `1635169077`, and
  `browser-bridge open-panel --check-shortcut`, which forces the crashing
  branch, returned tab `1635169080`. Both appeared in `browser-bridge list` and
  were closed afterwards.

**Not verified here**

The branch that actually *writes* a new binding. This PC already has Alt+W, so
`SET` was never called and only the read-and-record path ran. the second PC's first
run exercises it.

**How to undo this**

Delete the block between `claim()` and `main()` in
`scripts/bridge-open-panel` (from the `GET = ...` line through
`forget_shortcut`). That returns the file to its `0ebae8d` state, which crashes
on any account not in `shortcut-ok`. A pre-change copy is at
`/tmp/bridge-open-panel.bak-*` for this session only; `git show
492068a:scripts/bridge-open-panel` holds the original definitions permanently.

**The rule**

A rewrite that moves helpers into a shared module has to be run once on a path
that uses them. This file was only ever run on the one machine where the setup
branch is skipped.


## 19. A reply that repeated the previous one counted as no reply at all 🟢

**What happened**

Pane %1 got this right after a connect line, with no dispatch of its own:

```
[browser-bridge /br84 → %1] connected
[browser-bridge /br84 → %1] error: reply text never changed from baseline (2 chars) after 240.2s — prompt did not reach the model (stale chat? rate-limit? input not accepted?)
```

Three auto-intros to `/br84` (tab 1635170980) in a row failed the same way,
from panes %22, %18 and %1. Earlier dispatches to the same chat had worked and
returned 2142 and 2651 characters.

**Cause**

The panel answered every one of them. Reading the live chat frame showed five
assistant turns, the last three all `ok`, including the %1 intro from 18
minutes earlier. The intro asks for exactly that: "Reply with a short ok so I
know the link works."

The daemon's watch loop decides a reply has arrived by comparing the last
assistant turn's text against the baseline it snapshotted before typing:
`differs = txt != baseline_text`. Baseline was `ok` from the previous intro and
the new reply was also `ok`, so `differs` stayed False for 240 s and the
wedge detector fired. The reply was on screen the whole time, and the daemon
reported the prompt never reached the model.

The loop already tracked `last_turn_count`, but seeded it at 0, so the first
poll always looked like growth and it was only usable as a liveness hint,
never as proof of a new turn.

**The fix (2026-10-04)**

`daemon/cdp_daemon.py`, in `dispatch_to_sidepanel`'s watch loop:

- `baseline_turns = int(pre.get("baseline_count") or 0)` and
  `last_turn_count = baseline_turns`, so counting starts from what was on
  screen before this dispatch.
- `new_turn = turn_now > baseline_turns`, and
  `differs = txt != baseline_text or new_turn`. An assistant turn that did not
  exist before the dispatch is the answer, whatever it says.

Capture, streaming notification and the stuck detector all key off `differs`,
so they now see a repeated reply as the reply it is. A build that replaces its
single turn instead of appending keeps the old text comparison as the fallback.

**Verified**

`browser-bridge message --force /br84 "Reply with exactly: ok"`, the exact
shape that used to hang. Before: `iter#1: len=2 differs=False final=True`,
then 240 s and the error. After: `iter#14: CAPTURED len=2 (finalized + stable
11.05s)`, `DONE ... ok=True ... posting /reply (2 chars)`, and `ok` arrived in
pane %12.

**How to undo this**

In the watch loop, set `last_turn_count = 0`, drop the `baseline_turns` line,
and put `differs = txt != baseline_text` back. A pre-change copy is at
`/tmp/cdp_daemon.py.bak-*` for this session only. Restart:

```bash
cd ~/agent-editor/tools/bridge
kill $(ps -eo pid,args | awk '/python3 daemon\/cdp_daemon\.py run/ && !/awk/ {print $1}')
CDP_HOST=$(ip route show default | awk '{print $3}') \
  setsid bash -c 'exec python3 daemon/cdp_daemon.py run >> /tmp/cdp.log 2>&1' < /dev/null &
```

**Not changed**

The ticket's other ask, a specific error for an unsent composer, already
exists: patch-notes #14 made the type path read the composer back, and this
dispatch logged `typed 141 chars, composer holds 141 chars`, which is what
ruled out a typing failure within a minute.

**The rule**

A reply is a new turn, not new text. Two answers in a row can be identical and
both still be answers.

## 20. open-panel aborted when the bridge window had been closed 🟢

**What happened.** `browser-bridge open-panel --account you@gmail.com` failed 3 of 3 times with `ABORT: no window titled 'you@ - bridge pfl'` (ticket 2026-10-10-open-panel-no-bridge-window, pane %16). The bridge Chrome was running and CDP answered, but its windows were titled after their pages ("Sign into Codex", a Twitch tab).

**Cause.** `--window-name` fixes the title only on the window Chrome was launched with. Once that window is closed, the profile's other windows carry page titles, and `window-keys.ps1` finds windows by exact title. Second effect: each aborted run had already registered a panel claim and died without cancelling it, so for up to 5 minutes the next panel anyone opened was bound to %16 and refused other callers ("owned by '%16'").

**The fix (2026-10-10).** `scripts/bridge-open-panel`: when the window is missing, look up the account's profile folder in `bridge-profiles --list` and run `bridge-profiles --only <folder>`, which asks the running Chrome for a new window with the right name, then retry (up to 10 s). On any key-press failure after claiming, send `cancel-claim` before exiting. %16's leftover claims were cleared once by hand (`/browser/cancel-claim` from_pane %16).

**Verified.** With no named window open, open-panel printed "no window titled …, opening it (Default)" and returned a panel; bridge-doctor OK. An aborted run (unknown account) logged `open-tab` then `cancel-claim`. Fresh panel claimed by the caller, message round trip delivered and captured, `browser-bridge list` identical across 3 calls 5 s apart.

**The rule.** Never assume the launch window still exists; reopen it by profile. Anything that registers a claim must cancel it on every failure path.

## 21. Screenshots and the conversation archive removed 🟢

**What happened.** Every `browser-bridge message` photographed the pages the browser agent worked on and wrote an HTML transcript of each exchange to `~/bridge-archive`, plus a copy of every reply to `/tmp/bridge_replies`. The user decided the bridge should keep neither images nor transcripts (2026-10-25).

**Cause.** Not a bug: a feature removal on the user's request.

**The fix (2026-10-25).** `daemon/cdp_daemon.py`: removed screenshot capture (tab attribution, in-flight and final passes, thumbnails, `/tmp/bridge-screenshots` and its cleanup), the archive (`write_archive`, transcript CSS and viewer, `.sessions.json`, retention) and the `/tmp/bridge_replies` dump; 2,469 to 1,346 lines. `server/server.py`: no reply copies in `~/.bridge-replies` (the pre-delivery spill and the bash-mode fallback, which now drops the reply). `server/server.py` and `server/reply_format.py`: no `screenshots` flag on `/send`, no `shots` on `/reply`, no `Images` section in pasted replies. `scripts/browser-bridge`: `--no-shots` kept as a hidden no-op so older callers still parse. Deleted `scripts/bridge-shots`, `systemd/bridge-shots-check.{service,timer}`, `examples/send-with-screenshots.json`, `docs/CONVERSATION-ARCHIVE.md`; `install.sh`, `README.md`, `docs/NEW-PC-SETUP.md` and both skills no longer mention them. The installed timer and `~/.local/bin/bridge-shots` link are gone, and `~/bridge-archive` was deleted.

**Verified.** Daemon and server compile and restarted cleanly (the daemon's startup log no longer mentions the archive or screenshots); `tests/test_reply_format.py` passes; `bridge-doctor` passes every check except CDP, because the bridge Chrome was not running; `browser-bridge list` identical across 3 calls 5 s apart. Reviewed read-only by Codex (pane 18), clean after the `~/.bridge-replies` fix. Not verified: a live `browser-bridge message` round trip (Chrome stopped).

**The rule.** The bridge stores nothing about what browser agents do. A reply exists only in the pane it was delivered to.

## 22. 🔔 permission prefix stripped from panel names 🟢

**What happened.** Found by code reading (ticket 2026-10-25-bell-prefix-not-stripped, lead %20, RQ6 F4), not yet seen live. While Claude for Chrome shows a permission prompt it sets the tab group title, and with it the panel name, to `🔔<title>` (bundle 1.0.102, `addPermissionPrefix`). Name lookups would miss the panel for as long as the prompt waits.

**Cause.** The status-marker lists covered only ⌛ ✅ 🔄 ❌: `server/server.py` `_PANEL_STATUS_PREFIXES` (server resolver) and `scripts/browser-bridge` `_STATUS_PREFIXES` (CLI `_tab_id_for`, used by close-panel, delete-chat, resolve). `server/panel_meta.py` already had 🔔.

**The fix (2026-10-25).** U+1F514 added to both lists. Nothing else changed in those files (they also carry claude-pane-21's uncommitted A3 work, left as is).

**Verified.** Both strippers turn `🔔fix-test` and `⌛🔔fix-test` into `fix-test` and leave `🦅 #1` alone. Server restarted (bb-server, via bridge-watchdog), bridge-doctor: server OK. No live check: the bridge Chrome was closed (CDP unreachable), so no panel could show a prompt.

**The rule.** Every status marker the extension can prefix belongs in every stripper; panel_meta.py, server.py and browser-bridge must list the same set.

## 23. Windows load sampler and RAM admission check (P2, integration pending)

`scripts/bridge-load --samples N` streams NDJSON from one resident Windows
PowerShell collector at a default 2 s interval. It records system available
RAM, commit, CPU and paging, plus the chrome-debug browser process tree's
private resident/committed bytes and CPU. Process creation times protect
against reused PIDs. Missing/changing process data is marked incomplete.
It emits no page contents, URLs or complete command lines. Output goes only
to stdout unless the test caller redirects it.

`scripts/bridge-ram-check <task-name>` checks fresh Windows available RAM.
Exit 0 is silent at >=3 GiB. Exit 1 returns the user's low-memory message on
stdout. Exit 2 returns a plain measurement-failure message and blocks opening.
The open-panel caller must display nonzero messages with bridge-notify. The
check does not reserve memory or serialize simultaneous opens. No open-panel
or popup integration is included in this change.

Verified: three consecutive runs of six Python threshold/failure tests,
Windows process-tree fixtures, bounded live sampling and low-RAM/failure CLI
checks. Evidence: `notes/agent-system/evidence/p2-load-tests.json`. Actual
bridge attribution and G8/G9 remain unverified because bridge Chrome was
not running. No browser launch or service restart. Peer rerun pending.

P0 live follow-up: fixed Windows PowerShell choosing the integer overload
of `Math.Max` for fractional process CPU deltas. CPU normalization now forces
double arithmetic. Windows fixtures retain a 0.03125 s delta, and three live
samples matched independently recomputed per-process percentages (9 positive
deltas). Earlier no-Chrome samples did not exercise process CPU.

## 24. Open-panel memory check removed, media fade added, Skills section removed 🟢

**What happened:** `browser-bridge open-panel` refused to open a browser
agent when Windows had less than 3 GB of free memory. Separately, videos
stopped playing whenever another app covered Chrome.

**Cause:** `scripts/bridge-open-panel` called the RAM admission check from
#23 before every open. Video sites pause playback when the page is hidden
or loses focus.

**The fix (2026-10-29):**
- `scripts/bridge-open-panel`: the RAM check (`ram_gate()`) is removed at
  the user's request. The open lock stays, so two opens never press keys at the
  same time. `tests/test_open_panel_ram.py` is deleted. `bridge-ram-check`
  and `bridge-load` are unchanged. Ticket:
  `notes/issues/2026-10-29-remove-open-panel-ram-guard.md`.
- Media fade, new in the extension: `media_fade.js` and
  `media_fade_state.js`, registered by `background.js` for the sites in
  `MEDIA_FADE_SITES`. While no Chrome window has focus, videos keep playing
  and their volume fades to 12% in 0.25 s. It fades back in 0.5 s when
  Chrome returns. The site's own volume setting is not changed.
- Popup: a FADE button in the header turns media fade on or off (storage
  key `mediaFade`, on by default). Open tabs follow at once, no reload
  needed. The Skills section and its code are removed.

**Verified:** open-panel opened a panel with 1.5 GB free. The user confirmed
the fade works and that FADE OFF takes effect in open tabs. Windows audio recordings showed sound
continuing while another app was in front.

**The rule:** popup code must not assume an element exists. Use `?.` on
`getElementById(...)` for anything that can be removed from `popup.html`.

## 25. A signed-out panel now says it is signed out 🟢

**What happened:** the first message to a freshly opened `/br163` failed with
`error: pre-send setup failed: {'ok': False, 'error': 'editor not found at
chrome-extension://.../sidepanel.html?tabId=1635176912 (Claude for Chrome DOM
changed? run: browser-bridge discover)'}`. The panel was showing the Claude
"Log in" screen. Ticket: `notes/issues/2026-11-04-signed-out-panel-error.md`.

**Cause:** `__noEditor` in `daemon/cdp_daemon.py` (four copies: pre-send,
click-send, poll, keys-only click-send) had only two hints: "no conversation
yet" on `/cic/new`, else "DOM changed?". It never checked for the login
screen, the hint named a `browser-bridge discover` command that does not exist,
and the daemon returned the raw result dict as the error text.

**The fix (2026-11-04):**
- `__noEditor` now returns a `reason`: `signed_out` when a button, link or
  line reads "Log in", `no_conversation` on `/cic/new`, else `missing`. The
  `error` text still starts with "editor not found", so the 15 s wait for a
  fresh panel's editor (2026-10-04) is unchanged.
- New `_no_editor_text()` turns that into plain text, naming the panel by its
  `/brN` alias from `panel-shorts.json`. Used where pre-send, click-send and
  keys-only click-send fail. Pane output:
  `error: panel /br163 is signed out of Claude.` +
  `Click "Log in" in the side panel of the bridge Chrome window, then send the message again.`,
  or `error: panel /br163 has no text box to type into.` + `Run: browser-bridge doctor`,
  or `error: panel /br163 has no conversation yet: send one message in it first.`

**Verified:** the shipped `__noEditor` evaluated over CDP in the live panel
frame against synthetic documents returned `signed_out` for the ticket's login
screen, `no_conversation` for `/cic/new`, `missing` otherwise. The signed-in
`/br163` has its editor, so it is not misread as signed out. After
`bridge-daemon restart`: one daemon, `bridge-doctor` all clear, and
`browser-bridge message /br163` came back with
`[browser-bridge /br163 → %24] This tab is a blank New Tab page`.

**The rule:** an error the operator reads must name the fix they can do, as
plain text. Never print a raw result dict and never name a command that does
not exist.

## 26. agent-panel agents (/apN) plug into the bridge 🟢

**What happened:** Vega v1.0 built agent-panel (`OneDrive/Desktop/claude code/agent-panel`), one extension of our own whose side panel is the browser agent, to replace Claude for Chrome and the helper extension. Its agents need the bridge's pane delivery and CLI.

**Cause:** The server stamps replies with the speaking panel's /brN alias from its own registry; agent-panel agents are not in it.

**The fix (2026-11-06):** `server.py` `/reply` accepts `"panel": "/apN"` (only that pattern) for the header, so the hub's replies are pasted with the usual hold-while-typing rules as `[browser-bridge /apN → %pane]`. `scripts/browser-bridge` hands `/apN` targets (message, read, close-panel, delete-chat, stop) to `~/.local/bin/agent-panel`, `open-panel` too when `BB_BACKEND=new` or `~/.config/agent-panel/backend` says `new`, and `list` shows both. Without the agent-panel CLI installed nothing changes.

**Verified:** `BB_BACKEND=new browser-bridge open-panel --url https://example.com` opened `/ap1` with its side panel; `browser-bridge message /ap1 ...` from pane %365 came back as `[browser-bridge /ap1 → %365] Answer ...` (`/tmp/bridge.log`: "reply into %365: ok (paste-buffer, 187B, settle=1.2s, submitted)").

**The rule:** agent-panel owns `/apN`; the bridge only routes and pastes. Retiring the old path is the backend switch, reversible.

## 27. Server and daemon start in their own cgroup scope 🟢

**What happened:** Rudius's work-group freeze pauses a hidden group's idle agents with the cgroup freezer, per pane. A daemon started from an agent's tools stays in that agent's cgroup, so the pane that started the bridge server (Vega's) or the CDP daemon (Gordon's) could never be paused, or pausing it would freeze the bridge.

**Cause:** `setsid`/`nohup` leave a process in its parent's cgroup.

**The fix (2026-11-07):** every launcher starts them through `systemd-run --user --scope --quiet --collect sh -c 'exec "$@"' sh python3 ...`: `bridge-ready` (server, daemon), `bridge-up` (server, daemon), `bridge-doctor` (server, daemon), `daemon-restart`. The `sh -c exec` keeps argv as `python3 server/server.py`; plain `systemd-run python3` rewrites it to `/usr/bin/python3` and broke every `pgrep -f '^python3 server/server.py'` (watchdog, doctor, fixer restart). The agent-panel hub launcher does the same.

**Verified:** agent-panel hub restarted this way runs in `app.slice/run-r….scope` with argv `python3 -I …/hub.py`. The running server and daemon were not restarted (refused by Vega's permission check because other agents use them); they move to their own scope at their next restart through any of these launchers.

**The rule:** a long-lived process started by an agent goes through `systemd-run --user --scope` with the `sh -c 'exec "$@"'` wrapper, never plain `setsid`/`nohup`.

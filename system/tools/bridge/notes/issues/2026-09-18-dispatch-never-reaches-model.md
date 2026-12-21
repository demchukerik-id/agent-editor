# Dispatch accepted but prompt never reaches the model

Status: open
Reported: 2026-09-18 by pane %0 (claude)

## Symptom

`browser-bridge message /br6 --force "<long text>"` returns without error and
the panel shows the busy marker in `browser-bridge list`, but nothing is ever
sent to the model. After 240 s the bridge itself reports:

```
error: reply text never changed from baseline (0 chars) after 240.2s
— prompt did not reach the model (stale chat? rate-limit? input not accepted?)
```

`browser-bridge read /br6` returns `HTTP 404 ... no captured reply for /br6`.
The panel keeps the busy marker afterwards.

## Environment at the time

`browser-bridge doctor` was fully green while this happened:

```
[OK] token file present
[OK] server reachable at http://127.0.0.1:7777 (queued=0, tabs=7)
[OK] server bearer auth accepted
[OK] cdp_daemon running (1 process)
[OK] CDP reachable at 172.23.48.1:9334 (43 targets, 2 sidepanel.html)
[OK] all 2 reported panel(s) match a sidepanel.html in the daemon's Chrome
```

Panels registered: `/br6` tab 1635162600, `/br7` tab 1635162949.

## Reproduction

Sent through `~/.claude/skills/bridge-image/scripts/bridge-image.sh`:

```
bridge-image.sh --panel /br6 \
  --out "<abs>/guy-and-dog/frames/round2/shot02/ref-g02-v3.png" \
  --prompt-file "guy-and-dog/frames/round2/shot02/ref-g02-v3.txt" \
  --ref <abs>/shot02/noref-g02.png \
  --ref <abs>/shot03/ref-g03.png \
  --ref <abs>/shot02/rejected-v2-ref-g02.png \
  --timeout 900
```

The composed message is roughly 9,500 characters: a ~1,400 word image prompt
plus three `http://localhost:8765/` reference links and the standard
instruction wrapper.

Result: `FAILED timeout after 900s waiting for
/mnt/c/Users/<you>/Downloads/ref-g02-v3.png`. No file appeared.

## What to check

1. Whether a message above some size is silently dropped or truncated when
   typed into the panel composer. Earlier successful runs in this project were
   shorter. A size threshold would explain "input not accepted".
2. Whether the dispatch path confirms the composer actually contains the text
   before pressing submit, and reports when it does not, instead of returning
   success and leaving the caller to wait out the timeout.
3. Whether the busy marker is cleared when a dispatch fails this way. It was
   still set afterwards, which makes the panel look occupied.
4. Whether an earlier unanswered turn in that chat blocks new input, which is
   what "stale chat" in the error text suggests.

## Impact

The caller waits the full timeout for nothing. In this case 15 minutes. The
detection already exists at 240 s inside the bridge, but the dispatching
script is not told, so it keeps waiting for a download that can never arrive.
Surfacing that 240 s error to the caller would cut the failure time by more
than half.

---

## 2026-09-19: related failure, "editor not found"

Different panel, same subsystem. `browser-bridge message /br14 --force "..."`
returned:

```
error: pre-send setup failed: {'ok': False, 'error': 'editor not found'}
```

CDP was healthy at the time and doctor was green:

```
[OK] CDP reachable at 172.23.48.1:9334 (25 targets, 1 sidepanel.html)
[OK] all 1 reported panel(s) match a sidepanel.html in the daemon's Chrome
```

The panel target and its iframe, read straight from `/json`:

```
page   | Claude for Chrome | chrome-extension://fcoeoabgfenejglbffodgkkbkcdhcgfn/sidepanel.html?tabId=1635164807
iframe | https://claude.ai/cic/new | https://claude.ai/cic/new
```

Hypothesis worth testing first: the composer selector only matches an active
conversation view. This panel sat on the `/cic/new` splash with no conversation
started, and its title was the bare default "Claude". Every panel that has
accepted a dispatch in this project had a conversation already open and carried
a task-specific title, for example "Generate film keyframe image".

If that holds, two cheap improvements:

1. Detect the `/cic/new` state and return "panel has no conversation started,
   send one message in it first" instead of the generic "editor not found".
2. Start the conversation automatically, or wait and retry once after the
   composer mounts, rather than failing the dispatch.

## Separate finding: nothing restarts the CDP forwarder

The same evening, `browser-bridge doctor` reported
`[FAIL] CDP unreachable at 172.23.48.1:9334: <urlopen error timed out>` with
its hint pointing at Chrome's launch flags. That hint was misleading. The
chrome-debug Chrome was running correctly on `--remote-debugging-port=9333`.
What had died was `C:\Users\<you>\AppData\Local\chrome-debug-forwarder.py`, the
Windows-side TCP forwarder that exposes 9333 to WSL on 9334. Nothing restarts
it, and no check names it.

Fix by starting it:

```
powershell.exe -NoProfile -Command "Start-Process -FilePath 'python' \
  -ArgumentList 'C:\Users\<you>\AppData\Local\chrome-debug-forwarder.py' -WindowStyle Hidden"
```

Suggested: have doctor probe Windows port 9333 directly when 9334 fails, and
say "the forwarder is not running" instead of blaming Chrome's flags.

---

## 2026-09-19 afternoon: root cause found and fixed

Status: fixed for the daemon path. Verified with a live round trip: dispatch to
`/br14`, panel typed, sent, replied `READY`, daemon logged `ok=True`.

**Root cause.** The September 2026 Claude for Chrome update moved the chat UI
out of `sidepanel.html` into a cross-origin iframe at `https://claude.ai/cic/...`.
A cross-origin iframe is its own CDP target. The daemon connected to the panel
page target and evaluated its selectors there, where there is no composer at
all. So "editor not found" was true, for every panel, regardless of selector.
`/json` exposes the link: the iframe target's `parentId` equals the panel
page's `id`.

Three smaller faults sat on top of it and each hid the one below:

1. The CDP forwarder (`chrome-debug-forwarder.py`, 9334 -> 9333) had died and
   nothing restarts it. Doctor blamed Chrome's launch flags.
2. The dispatch path resolved the CDP host as `DEBUG_HOST` alone, which in WSL
   was `127.0.0.1`, and never walked the fallback list.
3. The composer, send button and reply containers were also renamed
   (`data-testid="chat-input"`, `chat-input-send`, `assistant-message`).

**Changes made.**

- `daemon/cdp_daemon.py`
  - `chat_frame_target()`: returns the `claude.ai` iframe child of a panel
    when present. Used at the three DOM sites: dispatch, the reply watch
    loop, late capture.
  - `_candidate_hosts()`: explicit `CDP_HOST`, else in WSL the default
    gateway first and `127.0.0.1` last; remembers the first host that shows a
    side panel. The dispatch path now walks that list instead of using
    `DEBUG_HOST`.
  - Every selector is a fallback list, newest first. "editor not found" now
    names the URL it looked at and says when the panel has no conversation.
- `scripts/browser-bridge doctor`
  - When 9334 is unreachable it asks Windows which of 9333/9334 listen. If
    only the forwarder is missing it starts it and re-probes. If 9333 is
    also silent it says Chrome is not running. No more flag advice.
  - Counts daemons by argv from `/proc`, not by `pgrep -f`, and warns on
    duplicates.
- `scripts/daemon-restart` (on PATH as `bridge-daemon`): `status|stop|start|restart`.
  Finds the daemon by argv and skips its own ancestors. Three shells were
  killed on 2026-09-19 by `pkill -f "cdp_daemon.py run"` matching the shell
  that typed it.
- `ui/extension/content.js`: new selectors added at the head of each fallback
  list.
- `~/.claude/skills/bridge-image/scripts/bridge-image.sh`: runs doctor first
  and stops on failure; after sending, watches `/tmp/cdp.log` and exits the
  moment the daemon reports a dead dispatch instead of waiting out `--timeout`.

**Still open.**

- `browser-bridge message` waits 60 s on `/reply?id=..&wait=60` and then
  prints `404 {"error":"not found","pending":false}` even when the daemon
  posts the reply seconds later (this round trip took longer than 60 s
  because the panel showed two "Thought process" blocks first). `pending`
  should be true while a dispatch for that id is in flight, and the CLI should
  say "still working, read later with: browser-bridge read <panel>".
- The ⌛ marker on a panel is not cleared when a dispatch fails.
- Nothing supervises the forwarder or the daemon across reboots. A Windows
  scheduled task at logon for the forwarder and a systemd user unit for the
  daemon would remove the two manual restarts seen this week.

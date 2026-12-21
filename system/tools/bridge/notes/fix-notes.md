# Patch Fix Notes

Bugs found, their cause, and whether they are fixed. Newest first.
Status: 🔴 open · 🟡 fixed on disk, not yet live · 🟢 fixed and verified live

---

## FIX-006 — Every panel dispatch failed; one reply sat unsubmitted in the pane 🟢

**Reported** 2026-09-18 and 2026-09-19 by the user: "our connection should be
perfect without any issue", then, after a reply appeared only when he pressed
Enter himself: "(this) message was not send to you, so fix that".

**Symptom**

`browser-bridge message` returned `editor not found` (or earlier `reply text
never changed from baseline`, or `no Claude side panel with tabId=...`) while
`browser-bridge doctor` was green. The one reply that came back was
`Thought process / Thought process / READY` and was left as a draft.

**Cause**

Four faults stacked. The forwarder that exposes Chrome to WSL had died. The
dispatch path used `127.0.0.1` in WSL. The Claude for Chrome update moved the
chat into a cross-origin iframe, a separate CDP target the daemon never
connected to. And the reply poller finalized on an older turn's action bar
while delivery never checked that its Enter was accepted. Full write-up in
patch-notes #11.

**Fix**

Daemon: connect to the iframe found by `parentId`, walk the host list gateway
first, fallback selector lists, finalize on the current turn only, strip
thinking headers. Server: deliver during a mid-turn (Claude Code queues it),
verify the submit and re-send Enter, strip the panel's duplicate header.
Doctor: restart the forwarder itself and name the layer that failed. New
`bridge-daemon` restart script. CLI: no more misleading 404 for tmux senders.

**Verified** 2026-09-19 15:12: two panel replies arrived in `%0` mid-turn,
submitted, clean text, daemon `ok=True`, doctor green, one daemon, one server.

---

## FIX-005 — Announcements went to the wrong terminal agent 🟢

**Reported** 2026-08-30 by the user: "the system confuses to which terminal agent
to go to. I want that agent to go to you, but it does to my other terminal
agent." Then: "I prompted you last and it still goes to the other agent."

**Symptom**

Every panel announcement landed in `%1` even when the user had just prompted `%2`.

**Cause — two independent faults stacked**

*1. The heartbeat never fired.* `pick_last_active_pane` ranks panes on
`max(heartbeat, tmux window_activity)`. The heartbeat is the precise signal, so
the ranking depends on it. Measured state:

```
pane   heartbeat age   activity age
%1          57921s            1s
%2               -            1s      <- no heartbeat at all
```

`bb-heartbeat` worked when run directly. Through the `UserPromptSubmit` hook it
did not, because the hook backgrounded it with a bare `&` and then ran `exit 0`
immediately, killing the child before its curl completed.

Replacing `&` with `setsid` made it worse: `setsid` detaches the process from
the tmux process tree, and the tree is exactly what `bb-heartbeat` walks to
work out which pane it belongs to, so it resolved no pane and exited silently.

*2. Output outranked prompts.* With no usable heartbeat, ranking fell through
to `window_activity`, which tracks OUTPUT. A pane running a long tool call
keeps its activity at "now" continuously, so the busiest agent won rather than
the one being spoken to. `%1` was mid-reconciliation and always won.

**Fix**

- Heartbeat resolution moved inline into `~/.claude/hooks/comm-contract.sh`:
  the pane is resolved in the hook's own process, where the ancestry is intact,
  then POSTed synchronously. A localhost POST is fast enough not to need
  backgrounding, which removes the race entirely.
- `pick_last_active_pane` now ranks on fresh heartbeats alone when any exist
  (`HEARTBEAT_FRESH_S`, default 1800s), falling back to activity only when none
  are fresh, so non-Claude agents stay reachable.
- New override for when the heuristic is not wanted at all:
  `POST /tmux-pane/announce-target {"pane": "%2"}` pins the destination,
  `{"pane": null}` clears it. Persisted in
  `~/.config/claude-web-bridge/announce-pin.json`, ignored if the pane is dead.

**Verification**

```
heartbeat ages : {'%1': '58087s', '%2': '46s'}
pinned target  : %2
routing picks  : %2
with pin removed, routing picks: %2     <- ranking alone is now correct
```

Hook verified to do both jobs: heartbeat timestamp advances, and the comms
contract text is still emitted.

**Status** — fixed and live (server pid 2306715).


## FIX-004 — Placeholder hint text read as operator input 🟢

**Reported** 2026-08-30 by the user: "this feature now feels ready buggy, before it
was working perfectly." A regression I introduced in FIX-002.

**Symptom**

Every panel announcement was left as a draft and never submitted. Server log,
three times in a row:

```
announced panel ... -> %1: ok (paste-buffer, 38B, left as draft (operator has unsent input))
```

`%1` had typed nothing.

**Cause**

Claude Code draws greyed hint text on an EMPTY prompt line, for example
`❯ Press up to edit queued messages`. The `_pane_ready` probe from FIX-002 read
any text after the marker as unsent operator input, so a pane showing a hint
looked permanently busy and nothing ever auto-submitted.

**Fix**

`_PROMPT_HINTS` prefix list, matched lowercase. A prompt line whose text starts
with a known hint counts as empty.

**Verification**

| Prompt line | Blocked |
|---|---|
| `❯ Press up to edit queued messages` | no |
| `❯ Try "fix the bug"` | no |
| `❯ ` | no |
| `❯ how many folders in hubdoc` | yes |

**Status** — fixed and live (server pid 2286969).

---

## FIX-003 — Readiness wait broke reply delivery 🟢

**Found** 2026-08-30 in the server log while investigating FIX-004. Also a
regression from FIX-002.

**Symptom**

`BrokenPipeError` on every browser reply, repeatedly:

```
File "server/server.py", line 2115, in do_POST
  return self._json(200, {"delivered": True, ...})
BrokenPipeError: [Errno 32] Broken pipe
```

**Cause**

FIX-002 applied the readiness wait to ALL deliveries. `/reply` is handled
synchronously on the HTTP request thread, so a busy pane blocked that thread
for up to 20 seconds. The client gave up and closed the socket, and writing the
response then raised.

The gate was only ever meant for unsolicited traffic. A reply the operator is
waiting on should never be delayed.

**Fix**

`wait_ready` flag, default `False`, threaded through `deliver_reply` into
`_paste_into_pane`. Only `announce_new_panel` passes `True`. Default wait also
cut from 20s to 8s.

**Status** — fixed and live (server pid 2286969).

---

## FIX-002 — Panel announcement interrupts the operator's terminal agent 🟢

**Reported** 2026-08-30 by the user, with a screenshot of pane `%1`.

**Symptom**

`[browser-bridge /br2 → %1] connected` landed in `%1` while the user was mid
conversation. The pane showed `Interrupted · What should Claude do instead?`
three times, once per injected message, and his own question about Hubdoc
folder counts was disrupted.

**Cause**

`_paste_into_pane` in `server/server.py` pastes the message and then sends
`Enter` unconditionally. It never checks the state of the target pane. Two
distinct failures follow from that:

| # | State of target pane | What the Enter does |
|---|----------------------|---------------------|
| 1 | Agent mid-turn | Acts as the interrupt key, cancelling the running turn |
| 2 | Operator has half-typed input | Submits their text concatenated with ours |

The routing itself was correct. `pick_last_active_pane` chose `%1` because that
is the pane the user had most recently prompted, which is what patch note 3
specifies. The defect is in delivery, not in target selection.

**Fix**

New `_pane_ready(pane)` probe reads the pane's own rendering:

- `esc to interrupt` anywhere in the last 14 lines means the agent is mid-turn
- a prompt line carrying text after the marker means unsent operator input

`_paste_into_pane` now waits up to `PANE_WAIT_S` (default 20s, override with
`CLAUDE_BRIDGE_PANE_WAIT_S`) for the pane to become ready. If it is still busy
it pastes the message but does NOT press Enter, leaving it as a draft the
operator submits themselves. Losing the auto-submit is better than interrupting
a running turn.

**Gotcha found while fixing**

Claude Code separates the `❯` prompt marker from the typed text with U+00A0,
not a plain space. The first version of the probe matched `"❯ "` and therefore
never fired on draft text. Normalise U+00A0 before matching.

**Verification**

Probed against the three live Claude panes:

| Pane | Rendering | Probe result |
|---|---|---|
| `%0` | `❯ run A2 and A3` | `(False, 'operator has unsent input')` |
| `%1` | `❯ Press up to edit queued messages` | `(False, 'operator has unsent input')` |
| `%2` | `esc to interrupt` in status line | `(False, 'agent mid-turn')` |

**Status** — live since server pid 2279758. Shipped with two regressions of
its own, recorded as FIX-003 and FIX-004.

---

## FIX-001 — NameError in every browser-format delivery 🟢

**Found** 2026-08-30 while investigating FIX-002. Not reported by anyone.

**Symptom**

None visible yet, because the running server predates the code that contains
it. It would appear on the next server restart as panel announcements that
land in the pane but never complete, and panels that are never greeted.

**Cause**

`_paste_into_pane` reads `spill_path` on its success path:

```python
spill_note = f" spill={spill_path}" if spill_path else ""
```

`spill_path` is a local of `deliver_reply`, not of `_paste_into_pane`, and not
a module global. The `except` clauses catch `CalledProcessError`,
`FileNotFoundError` and `TimeoutExpired`, so a `NameError` propagates to the
caller.

The paste and the Enter both happen before that line, so the message arrives
and only the return raises. `announce_new_panel` would therefore die after
delivering, and never reach `greet_panel`, leaving the browser panel unaware
it is connected.

**Verification of the bug**

Called `_paste_into_pane` against a scratch tmux pane:

```
RAISED: NameError name 'spill_path' is not defined
```

**Fix**

`spill_path` is now an optional parameter of `_paste_into_pane`, defaulting to
`None`. Re-ran the same scratch-pane test:

```
delivery -> True ok (paste-buffer, 40B, settle=0.5s, submitted)
```

**Status** — fixed and live since server pid 2279758.

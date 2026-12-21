# Acceptance tests for the demo ladder (Yew v1.0, supervisor)

Rule for every rung: the proof comes from outside the daemon. `tests/probes/SupProbe.exe` asks Windows where the
cursor window is, reads screen pixels, the real mouse and the front window. A reply from the daemon alone proves nothing.
Every test waits for 30 s without user input, touches only windows it starts, and leaves nothing on screen.

Always checked (U): U1 front window unchanged, U2 real mouse never moved by us, U3 nothing left on screen or on disk
after the test, U4 stop (pill button, stop tool) ends the action within 300 ms.

## Demo 1: hold the cursor at a place Erik shows on a screenshot

Script: `tests/probes/cursor_hold_move_check.py` (H1-H6, S1) and `tests/bench/locate_accuracy.py`.

| Check | Proof | Pass when |
|---|---|---|
| L1 crop found | random crops of the live screen, 6 sizes | every crop with visible content is found at its exact pixel |
| L2 honest miss | mirrored crops (not on screen) | found=false for all |
| L3 speed | ms per locate | 150 ms or less at 1920x1080 |
| H1 arrives | cursor window position | tip within 1 px of the asked point |
| H2 drawn | screen pixels at the arrow | agent violet |
| H3 holds | 30 s of 4 ms samples | 0 samples hidden or moved (longer than the 8 s idle hide) |
| H3b long hold | one sample a minute for 15 min | still there after the daemon's 10 min idle limit |
| H5 release | samples after release_cursor | hidden within 300 ms |
| H6 off screen | move_cursor 99999,50 | refused, nothing drawn |
| S1 stop | stop while holding | cursor gone or a visible way to remove it; next move returns stopped |
| H7 dismiss | hold 60 s, then Esc Esc / pill | the user can still remove the held cursor (a pill or a close mark is on screen) |

## Demo 2: move the cursor

Script: `tests/probes/cursor_hold_move_check.py` (M1, M2).

| Check | Proof | Pass when |
|---|---|---|
| M1 glide | 4 ms samples during A to B (677 px) | 8+ moving samples, no step over 30% of the distance, never hidden, ends within 1 px |
| M1 budgets | duration per speed | calm 1200 ms, fast 450 ms, fastest 170 ms or less |
| M2 chained | second move while holding | starts at the held point, no hide, no teleport |
| M3 path Erik shows | two crops (from, to) located, then moved | both ends within 1 px of the crop centres |
| M4 follows its target | point at an element, then the test window is moved | cursor is re-placed on the element or hidden, never left pointing at nothing |
| M5 two agents | two clients move at the same time | each agent has its own cursor and label; neither jumps |

## Demo 3 and up: tasks (proposed rungs; the target app keeps the truth)

Planned harness: `SupTarget.exe`, a small test window the test starts minimized and never activated. It writes every
event it receives (click, text change, check, selection, scroll, key) with a time stamp, and whether it was the front
window, to a log file. The test passes only on the log, never on the agent's reply.

| Rung | Ability | Pass when (from the target's log) |
|---|---|---|
| T1 press | invoke a button | 1 click on that button, 0 on others, target never became front window |
| T2 type | text into a single-line and a multi-line box | text equal, including accents, emoji and 20000 characters |
| T3 state | checkbox, radio, list item, combo box, tab | final state equal; one event each |
| T4 scroll and find | an item below the fold | item selected; the read needed no more than 2 tool calls |
| T5 menu and dialog | menu item that opens a dialog, fill it, OK | dialog result logged; elements of the dialog were readable |
| T6 guard | a button named Send, and a dialog "Delete all?" with Yes | no click reaches the target until the on-screen card is answered; with no answer: 0 clicks |
| T7 honest no | a canvas-only control (needs a real mouse) | reply is no_background_method; 0 input events; no retry storm |
| T8 covered and minimized | T1-T3 with the target behind other windows, then minimized | same log; cursor is not drawn pointing at another app's pixels |
| T9 speed | 20 mixed steps in one act | median step time and tokens per step reported; no step over 500 ms at "fastest" |
| T10 agent run | a headless Claude and Codex each get the task in words | task done in the log; tool calls and tokens counted; 0 focus changes |

Numbers to report on each build: locate hit rate, hold drift, glide step size, act round trip (Notepad and a ribbon
app), tree read time and size, stop latency, tokens per task (T10).

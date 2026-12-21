# Benchmark categories

Each category is a kind of miss that made Erik send work back. For every task, add the checks that apply, or `bench skip <dir> <cat> "<reason>"`. The default checks are starting points. Rewrite them for the task with real names and numbers.

Rules for every check:
- One measurable per check. "≤ 3 s and no work when idle" is two checks.
- It must be possible to fail it. "Files organized" cannot fail. "`cmp` repo vs install: identical" can.
- Name the things. "Never covers controls" stays unverifiable until it lists them: tab bar X, lock icon, input box.

| Category | Catches |
| --- | --- |
| intent | built something other than what Erik meant |
| deploy | the old version still running |
| visual | looks wrong on the real screen |
| coverage | one example checked, not every instance |
| function | the main path broken on real data |
| data | numbers that don't reconcile |
| edge | cases Erik's setup will hit |
| persist | lost after reload, restart or reboot |
| env | works on one PC or agent only |
| integration | a neighboring system broken |
| perf | speed claimed, not measured |
| scope | extras added or requests dropped |
| cleanup | leftovers |
| safety | live state or real data touched |
| report | Erik can't act on the report |

## intent
Misses: mockup built literally when Erik meant something else ("groups" drawn as boxes, not switchable workspaces). A spec line dropped quietly.
- One check per thing Erik asked for, quoting him with `--said`.
- The request's purpose sentence is itself a check. Shown only the result, someone can answer the question it names, for example "which project is each pane in?".
- When a mockup or word can mean two things, Erik confirmed a "you will be able to: click X, see Y" line before the build.
- Platform limits that block a request (view order, API limits, permissions) are in the plan, not found after the build.

## deploy
Misses: four "fixed and installed" claims while VS Code still ran a cached script. A manifest change needs two reloads, and Erik was not told.
- A version stamp, hash or log line from the new build shows in the live runtime. Examples: the host log, `--version`, a DOM attribute, the Apps Script deployment version serving the web-app URL, an edge-function version.
- The repo and the installed copy are identical (`cmp`, or the deployed source diffed against disk).
- Erik is told up front how many reloads or restarts are needed: 1 for a script, 2 for an editor extension manifest.

## visual
Misses: "installed" reported, Erik reloaded and saw nothing. Lines 1 px off under display scaling and zoom.
- A fresh capture of the real screen, taken by you after a real reload, shows the feature. You read the PNG and state what is visible.
- Pixel specs (width, color, gap) are measured in the capture at every instance and at each zoom level that applies.
- Every visible element traces to a request. Nothing extra: no glow, chevron or icon nobody asked for.
- Words like "subtle" or "clean" are turned into numbers (width, alpha, no shadow).
- Every state is screenshotted, not only the new one: before opening, open, after closing, reopened. A screenshot viewer that looked right when open could never be closed, because CSS overrode the `hidden` attribute. Only the closed-state screenshot shows that.

## coverage
Misses: Erik went pane by pane asking which group each one was in. One pane had no outline.
- A table lists every instance with its expected state, and each row is checked: panes, tabs, sessions, files, SKUs, accounts, invoices. Zero rows missing or unassigned.

## function
- The main action works on real data from start to finish, run by you, with the output quoted.
- The common action is one click or one command with no required argument (a bare toggle).

## data
For reports, imports, inventory, billing and anything that shows numbers.
- Totals reconcile with the source system to the unit or cent. Quote both numbers.
- Row counts match the source for the same date range and timezone.
- A second count, written separately (a subagent or a different query), agrees.
- Gaps and duplicates are listed, not hidden: missing days, repeated IDs.

## edge
Misses: Codex re-auth and fork, a relay typed into an API-key prompt, an edit landing mid-sync, a reload race, live divider drag.
- List the edge cases before building. Typical ones: a login, trust or key prompt is open; the other side is offline; the operation is interrupted halfway; resize, drag or zoom; empty input; the largest real input; two runs at once.
- One regression test per edge case, failing on the old code.
- Dynamic behavior (drag, resize, typing) checked frame by frame, not only the end state.

## persist
Misses: after a reboot, Codex chats crashed and pins went missing. Mouse codes leaked into a chat after reload.
- After reload, close/reopen, and reboot or `wsl --shutdown` where it applies, the state equals the before-baseline: count, names, columns, pins.
- The restart check ran after the last code change. Compare timestamps.

## env
Misses: tab routing, cut-off messages and a redraw bug that only happened on the other PC.
- Works on both PCs: a `co-test` spec run by an agent on the other PC returns PASS.
- Works for both Claude and Codex agents when the feature touches agents.
- Works in the shells it will run from (WSL bash, Windows PowerShell) when agents on both sides use it.

## integration
Misses: setup-restore did not know about the new groups. A host reload left terminals without mouse mode, so mouse codes were typed into a chat.
- Every system that reads or writes the same state is listed, its test or dry run is executed, and the result is unchanged.
- After any patch that reloads a terminal or editor host, typing and moving the mouse in every affected tab produces zero stray characters.

## perf
Misses: a startup change reported as "1.7 s faster" was slower, and it merged tab columns.
- A target number is set before building: time, memory, CPU while idle.
- Before and after numbers from 3+ runs on real data. No fixed sleeps.

## scope
- Nothing unrequested was added (cross-check against the intent checks).
- Planned work is finished before cleanup starts.

## cleanup
Misses: Erik asked 3-4 times to remove test sessions, then to "detonate them". A second review found 14 more leftovers.
- A listing command shows zero throwaway sessions (running and closed), test transcripts and scratch folders, on both PCs.
- Zero traces of retired systems: hooks, cron lines, binaries, docs.
- Every new file writer has a size or age limit and a row in the auto-cleanup registry.
- A reviewer who was not given your conclusions finds nothing new, before Erik has to say "check again".

## safety
Misses: a test toggled Erik's window and he reported "flicker". A `--clear` wiped real notes. Demo projects were made in his live state.
- Any step that changes Erik's screen or real data is announced first.
- Tests use only data they created, and fixtures that look like real data are named `test-*`. After the run, the real files equal the before snapshot.
- Irreversible actions (stock moves, filed disputes, sent messages, deletes) run as a dry run first and match it. Erik approved before the live run.

## report
Misses: "what should i do?", "what's now?", "what is O1 / A1-A5?" asked 4 times. Manual UI steps handed to Erik ("do that for me"). The agent asked Erik for a screenshot.
- The last line says the one thing Erik must do, or "nothing needed from you".
- Each code (O1, A1) is defined in plain words where it is first used.
- Built, verified and pending are reported separately. Nothing untested is implied as tested.
- The agent never asks Erik for a screenshot or check it can capture itself. His action list holds only physical steps.
- State claims come from a fresh capture or live read, not an older log line.

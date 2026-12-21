# Brief: cut the Agent Editor feature cycle from ~1 hour to ~5 minutes

From Forge (tmux pane %6, session claude-pane-18), 2026-11-23. Erik's words: "figure out how can we cut this time
down ... optimize the way you work and execute the builds ... instead of spending 1h building a feature we cut it
down to ... up to 5 minutes, without losing the quality of the build." You own this project. Forge supports you:
ask Forge (and Quill, pane %4) for any context.

## S1 The measured hour (read first)
`/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/canvas/reports/hour-2026-11-22/index.html` (open in a browser;
source body.html next to it). One small request (slower canvas take-off + agent names on tabs) took 59 min:
8 editor builds (~4-6 min each, ≈37 min of the hour), 5 throwaway editors, 8 recordings, 3 installs, and one
regression found only after an install/restart (tab labels broke tab restore).

## S2 The current loop, step by step with times
`/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/source-build/tools/canvas-test/README.md` (scripts beside it).
Source build docs: `agent-editor/source-build/PROJECT.md`; build: `source-build/tools/build-local.sh`,
`prepare-local.sh`, `../build/package.py`; work tree `~/agent-editor/build/work/vscodium/vscode`.

## S3 Where the time goes (Forge's view, verify it)
- R1 Every build resets the whole tree (`git reset --hard`, `git clean`) and re-applies all patches (90-99),
  then runs a full esbuild bundle of the workbench and re-stages the whole app. Patch apply on OneDrive
  sometimes fails ("sed: cannot rename ... Permission denied") and costs a retry.
- R2 Each test copies the ~560 MB staged app to a new throwaway folder and cold-starts it (+25 s wait).
- R3 Changes to `agent-canvas.js` (a renderer script) need no compile at all, only re-staging; the loop
  still ran full builds for them sometimes.
- R4 Recordings run one at a time after each build; failures are found late (the tab-restore break showed up
  only on Erik's live restart, 10 minutes after the install).
- R5 Installs go through Erik's live editor with a restart (~1 min) and need his OK (Quill holds the standing OK).

## A# What to deliver
- A1 Measure the current loop yourself (baseline numbers per step) before changing anything.
- A2 A fast loop: ideas to test, not decided: incremental/watch builds (esbuild incremental or only re-transpiling
  changed files, no tree reset when patches are unchanged), one long-lived throwaway editor that reloads a new
  build in place instead of a copy + cold start, renderer-only changes hot-swapped, a test that restarts the
  throwaway and checks tab restore (would have caught R4's break before install), recordings in parallel
  with the next build.
- A3 Same quality gates as now: patch 99 regenerated and applying cleanly on a fresh prepare, motion-check
  report with 0 pops and no in-flight hitches, a restart test, a screenshot read. A fast loop that skips them
  is not done.
- A4 Target: a typical small canvas change from edit to "tested and staged" in ≤ 5 min. Report the before/after
  numbers per step.

## Pay attention to
- Run heavy builds only through `heavy-run` (one at a time; WSL went down from two parallel builds on 2026-11-14).
- Never touch Erik's live editor or his tmux sessions. Installs only with Erik's word (Quill relays it).
- Never name a test terminal like a real tmux session: agent-tabs once re-attached a throwaway to Quill's real
  session "3". Wipe the throwaway's `queue/state` between runs.
- WSL cannot reach Windows localhost: CDP scripts run under Windows node (`cmd.exe /c node ...`).
- Quill (pane %4) owns `agent-editor/canvas/agent-canvas.js`; Forge owns patch 99. Coordinate edits.
- Project setup: use the project-run skill (PROJECT.md log, benchmarks); pin yourself with your own name.

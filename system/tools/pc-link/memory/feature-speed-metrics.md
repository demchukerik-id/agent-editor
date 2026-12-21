---
name: feature-speed-metrics
description: How feature speed is measured (since 2026-11-23): the `speed` tool's 5 numbers, what records them automatically, and the 3 calls agents make when no bench task exists.
metadata:
  type: reference
---

`speed` (`~/.claude/scripts/speed`, linked into `~/.local/bin`) keeps one event log per PC (`~/.local/state/speed/events.jsonl`). `speed show` prints the numbers, `speed page` writes the HTML page.

Numbers: request → done (minutes, from Erik's prompt to his OK), bugs after install (target 0), one round (median loop run), rounds per feature, waiting share (loop time ÷ feature time). The page adds S1 first-try acceptance and S3 Erik's minutes from the task-benchmark ledger.

Recorded automatically: every Agent Editor fast-loop run (pass or fail, step times), every Agent Editor install (package.py), and task-benchmark `init` / `round --cause bug` after done / `close`. Projects match by folder: a task in a subfolder counts the runs of its parent's loop.

**How to apply:** for feature work without a bench task, call `speed start <folder> "<feature>"` at Erik's request (the request time is read from the transcript), `speed done <folder>` when he accepts, `speed bug <folder> "<what>"` when a problem shows after an install. A new project loop calls `speed run <folder> --total S --result pass|fail --steps ...` once per run. Related: [[auto-cleanup-systems]] row C24, [[agent-editor-installs-no-ask]].

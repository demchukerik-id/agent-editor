# Resource safety

WSL has 12 GB of RAM and Erik runs many agents at once. Anything that runs by itself (hooks, plugins, timers, indexers, watchers, background subagents) can take the whole machine down, and then Erik has to restart his PC.

## Rules for anything that runs on its own

1. **Measure at the worst case.** Run it on the largest real input (the biggest transcript, the longest chat), not a sample. `scripts/measure.sh -- <cmd>` prints time and peak memory.
2. **Cap it.** Run it under a memory cap and a time limit, so a bug fails alone instead of crashing WSL:

   ```bash
   (ulimit -v 2000000; timeout 60 <cmd>)
   ```
3. **Never overlap.** A hook that fires every turn and is not awaited can start a second run before the first ends. Use a lock:

   ```bash
   flock -n ~/.cache/<tool>/.lock <cmd>
   ```
4. **Read incrementally.** Keep an offset per file and read only new bytes. Store the offset and check it is a byte offset, not reused for something else (Oliver v4.1's offset became a timestamp, so every run reread whole transcripts).
5. **Bound every growing list.** Deduplicate and cap. Watch for a copy and its copy back (`a` to `a.bak` and back), which doubles a list on every pass.
6. **Idle cost is zero.** Prefer event-driven (file watch, hook) over polling. If polling, say the interval and its cost.
7. **State the budget to Erik** in numbers: "0.1 s and 17 MB per reply, nothing while idle".
8. **Clean up what you write.** Every log, cache, snapshot, message folder or state file the system writes gets a limit, enforced by the same code that writes it, on its normal run (no extra timer):
   - logs: trim to the last N lines past a size (pc-link: 2000 lines past 512 KB)
   - files that pile up: delete past an age (remote-bridge inbox: 14 days) or keep the newest N (setup-restore: 20 snapshots)
   - state per window, process or session: delete when its owner is gone plus a grace period (agent-tabs: 24 h)
   Write a test with an old file and a too-big file. Things a timer cannot judge (a test still running) are cleaned on demand by the `project-cleanup` skill instead. Then add one row to `~/agent-editor/tools/pc-link/memory/auto-cleanup-systems.md`: what, rule, when it runs, which code. That file answers "what cleanup systems do we have".

## Where not to look

- Never grep, rg or walk all of `~/.claude/projects` or `~/.codex/sessions`. Several GB; one rg lagged the PC for 5 minutes.
- Do not `find /` or walk `/mnt/c` without `-maxdepth` and a timeout. The Windows mount is slow.

## If the PC is already lagging

```bash
free -m; cat /proc/pressure/memory
ps -eo pid,etime,rss,args --sort=-rss | head
```

Kill the runaway process first, then disable what starts it (rename its command, for example), then fix. Re-enable only after a capped test run passes.

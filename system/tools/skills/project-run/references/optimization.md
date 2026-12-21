# Optimization

What "efficient and optimized" means on Erik's PCs, as checks. Each rule says how to measure it. Caps, locks and overlap are in `resource-safety.md`; this page covers cost and speed.

Numbers marked [measured] were taken on desktop-fpco25a on 2026-11-02 (WSL2 Ubuntu 24.04, 12 GB, 8 CPUs, under normal agent load). They vary about 2x run to run; re-measure before quoting one. Numbers marked [source] come from the linked page.

## The machine

- WSL has 12 GB of 16 GB and 8 CPUs, and runs 5-10 Claude and Codex agents at about 300-470 MB RSS each [measured]. A new background piece competes with them, so its cost is judged at idle, not only per run.
- The system already spawns about 22 processes per second at idle [measured: `/proc/stat` processes delta over 30 s]. Do not add to that from a loop.
- Not installed: `strace`, `perf`, `hyperfine`, `inotifywait`, `pidstat`. Use the commands below, or ask Erik before installing one (`sudo apt install strace hyperfine inotify-tools`).

## Rules

1. Idle cost is the first number. A process that waits should use no CPU and wake as rarely as possible. Event-driven (inotify, a hook, a blocking read on a socket or FIFO) beats polling. A `sleep 1` loop in bash costs 1 wakeup/s, 0 ms CPU and 3 MB [measured], but each pass that runs a command adds a process spawn.
   Measure wakeups, CPU and RSS of a running process over 10 s:

   ```bash
   idle(){ p=$1; s(){ awk '/ctxt/{n+=$2}END{print n}' /proc/$p/status; }; c(){ awk '{print $14+$15}' /proc/$p/stat; }
     a=$(s); x=$(c); sleep 10; echo "$(( ($(s)-a)/10 )) wakeups/s, $(( ($(c)-x)*10 )) ms CPU/10s, $(awk '/VmRSS/{print $2/1024}' /proc/$p/status) MB"; }
   idle <pid>
   ```

2. If you must poll, state the interval and the cost per pass, and poll the cheapest thing. One `stat` of a file or one `listdir` of a small directory per pass, not a read or a walk. Check the modification time and skip work when nothing changed. Do not poll faster than a person would notice: 1 s for something Erik is waiting on, 5-60 s for anything else.
   Measure: time one pass with the loop timer under rule 10, multiply by passes per hour.

3. inotify does not see Windows-side changes under `/mnt/c` [source: microsoft/WSL#4739, discussion #41816]. A watcher on `/mnt/c` only fires for writes made from Linux. If Windows programs write the file, either poll it or move the watched file to ext4. `fs.watch` in Node and `watchdog` in Python inherit this.
   Measure: write the file from Windows (`cmd.exe /c "echo x>>C:\path\f"`) and confirm the event arrives within 2 s.

4. Keep hot files on ext4 (`~`, `/tmp`), not `/mnt/c`. `/mnt/c` is a 9P network mount [source: learn.microsoft.com/windows/wsl/filesystems recommends the Linux file system for Linux tools]. Per file it is about 30-50x slower [measured, 500 small files, python]:

   | Operation | ext4 | /mnt/c |
   | --- | --- | --- |
   | `os.stat` per file | 0.04 ms | 1.4 ms |
   | open + read small file | 0.05 ms | 2.3 ms |
   | write small file (bash `echo >`) | 0.3 ms | 2.2 ms |
   | read 200 MB sequential | 8 GB/s (cached) | 225 MB/s |
   | `git status`, small repo | 5 ms | 67 ms |

   Put state, caches, locks, queues and logs on ext4. Use `/mnt/c` only for files a Windows program must read (editor extension files, files Erik opens). Never walk `/mnt/c` without `-maxdepth` (see resource-safety.md).
   Measure: `python3 -c "import os,time;t=time.time();[os.stat(p) for p in PATHS];print(time.time()-t)"` on the real path set.

5. Call Windows programs as rarely as possible. `powershell.exe -NoProfile` costs about 190-210 ms per call and `cmd.exe /c` 30-70 ms [measured, warm]. `wslpath` is 1-2 ms and stays in Linux [measured]. Never call `powershell.exe` or `cmd.exe` inside a loop, a per-turn hook or a poll. Batch work into one PowerShell script per action, or keep one long-running PowerShell reading commands on stdin. Call `.exe` from a Windows cwd (`cd /mnt/c`) to avoid the UNC warning and its delay.
   Measure: `t powershell.exe -NoProfile -Command exit` with the timer under rule 10, three runs.

6. Count process spawns. Each spawn costs at least 1-4 ms, `python3 -c pass` about 18 ms and `node -e 0` about 20 ms warm, 250 ms cold [measured]. A shell loop that runs `jq`, `grep` or `date` per line spawns per line. Do the work in one process: one `awk`, one python script, one `tmux` call with a format string.
   Measure: system-wide spawns per second, before and with your piece running:

   ```bash
   a=$(awk '/^processes/{print $2}' /proc/stat); sleep 30; b=$(awk '/^processes/{print $2}' /proc/stat); echo $(( (b-a)/30 ))/s
   ```

7. tmux calls cost about 4 ms each [measured: `tmux display -p`]. With 10 panes, reading each pane per pass is 40 ms plus the capture size. Get many values in one call (`tmux list-panes -a -F '#{pane_id} #{pane_title} #{pane_current_command}'`) instead of one call per pane. Prefer a tmux hook (`set-hook -g pane-exited ...`) over polling `list-panes`. Capture only the lines you need (`capture-pane -p -S -20`).
   Measure: time one pass, count tmux calls in it.

8. Git on `/mnt/c` is 10-15x slower than on ext4 [measured, rule 4 table]. Do not run `git status` per poll or per turn. Use `git rev-parse HEAD` or the mtime of `.git/index` to check for change first, then the expensive command.
   Measure: `t git -C <repo> status --porcelain` on the real repo.

9. Latency to Erik: a click or keypress should answer in under 100 ms to feel instant, under 1 s to keep his flow, and anything over 10 s needs progress shown [source: Nielsen Norman Group, "Response Times: The 3 Important Limits"]. A path that calls PowerShell already spends 200 ms of that. Measure the full path from his action to the screen change, not only the script.
   Measure: timestamps in the log at both ends, or a screenshot sequence for UI changes.

10. Measure before and after every optimization, with the same input, and report both numbers. A change with no measured gain is reverted. Time and peak memory of one run come from `scripts/measure.sh -- <cmd>` (wraps `/usr/bin/time -f '%e %M'` with caps). For more detail, `/usr/bin/time -v <cmd>` adds context switches and file system I/O. For repeated short calls without hyperfine:

    ```bash
    t(){ local s=$(date +%s%N); "$@" >/dev/null 2>&1; echo "$(( ($(date +%s%N)-s)/1000000 )) ms: $*"; }
    for i in 1 2 3; do t <cmd>; done   # report the median; drop the first if it was cold
    ```

11. Disk I/O: write only what changed, append instead of rewriting, and rewrite whole files with write-to-temp then `mv` (atomic, one write). A background piece that rewrites a state file every pass also wakes every reader and watcher of that file, including OneDrive sync for files under `OneDrive/`.
    Measure: `awk '/^write_bytes/{print $2}' /proc/<pid>/io` gives bytes written; sample it over 60 s. `cat /proc/pressure/io` shows whether the system is waiting on disk.

12. Peak memory is measured on the largest real input (resource-safety.md rule 1). Stream instead of loading whole files: read line by line, use an offset, never `json.load` a multi-GB transcript.
    Measure: `scripts/measure.sh` peak MB, and `free -m` plus `/proc/pressure/memory` while it runs.

## Existing pollers worth knowing

- agent-tabs (editor extension host, Windows side): `core.js` drains the queue every 1000 ms, writes the layout every 5000 ms and a heartbeat every 60 s. `borders.js` loads every 2000 ms and draws every 150 ms. `extension.js` stats `core.js` every 2000 ms for hot reload. Any new poller adds to these.
- setup-restore watch (one per tmux server): one tmux call and a few stats every 60 s.
- cron: `pc-link watch` every minute under `flock` and `nice -n19`, `pc-link sync` every 10 min, `agent-reaper` every 5 min (calls Windows programs), `chats-by-name.py` hourly under `nice -n19 ionice -c3`. Copy that pattern: `flock -n`, `nice -n19`, `timeout`.

## Budget defaults

State the real number in PROJECT.md. Go over a default only with a reason Erik accepts.

| Item | Default budget |
| --- | --- |
| Idle background process | under 1 wakeup/s, under 0.1% CPU, RSS under 50 MB (python) or 100 MB (node) |
| Poll interval | 1 s if Erik waits on it, else 5 s or more; one `stat` or `listdir` per pass |
| Cron job | every 5 min or slower unless it is a cheap guard; each run under 1 s and under 100 MB, `flock -n`, `nice -n19`, `timeout` |
| Per-turn hook | under 100 ms and 50 MB, no `powershell.exe`, no `git status` on `/mnt/c` |
| Windows interop | at most 1 `powershell.exe` per user action, none in loops |
| UI action | under 100 ms to visible response, progress if over 1 s |
| One-off run | peak under 500 MB, capped per resource-safety.md |
| Hot files | ext4 only; `/mnt/c` only for files Windows reads |
| Spawns from a loop | at most 1 per pass, 0 per line of input |

## Report

Give Erik the numbers in one line, for example: "idle 0 wakeups/s and 12 MB, 40 ms per click, one PowerShell call per spawn". List any optimization not done as `O#` with measured cost and expected gain.

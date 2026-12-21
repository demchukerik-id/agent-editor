# mem-guard

Keeps one runaway build from taking WSL, and every agent in it, down.

On 2026-11-14 at 21:26 a TypeScript compile grew to 5.5 GB while other builds ran. WSL (12 GB memory, 8 GB swap) ran out of both, the kernel ended the compile, and systemd then failed `init.scope`, the group that holds the tmux server and every agent session. The whole WSL session dropped and the PC was restarted.

| Command | What it does |
|---|---|
| `heavy-run <command...>` | runs a heavy build one at a time on the PC, at the lowest CPU and disk priority and on at most 4 cores (`HEAVY_CORES`); a second one waits |
| `mem-guard ensure` | starts the watcher unless one runs |
| `mem-guard run` | the watcher: every 2 s it reads `/proc/meminfo`; under 700 MB available and under 1500 MB swap free it ends the largest process of this user that is not an agent (`claude`, `codex`, `tmux`, shells) and is at least 500 MB, logs it and puts a note on every agent's pin |
| `mem-guard status` | thresholds, memory now, whether the watcher runs, the last log lines |
| `mem-guard check` | one pass, prints what it would end, ends nothing |

State: `~/.local/state/mem-guard/` (`log`, trimmed to 300 lines; `lock`; `heavy.lock`).
Tests: `tests/test-mem-guard.sh` (decisions against a fake `/proc`, and `heavy-run`). The path that really ends a process is not covered by an automated test.

Rule for agents (`~/.claude/global-rules.md`): every compile, bundle or type check of a large project goes through `heavy-run`.

Not done by this folder, needs root: `OOMPolicy=continue` for `init.scope`, so that a process ended by the kernel no longer fails the whole group.

# cleanup-signal (retired)

Agent: Sweeper v1.0 · 2026-11-07 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/claude code/cleanup-signal`

## Goal

Each agent tells Erik, through a note in its pin, when its work is ready for a cleanup, decided by objective signals learned from past cleanups.

## Outcome

Built and tested the same day: 23 unit tests, and live cron ticks at 13:52 and 14:00 that took 0.17 s and 25 MB. Retired on Erik's call, because Argus's agent-audit (Complete % and Clean %) already answers "is it finished, and how clean is it". The code, tests, replay and installer were deleted. This file keeps what was learned.

## Learnings

**Data.**
- 19 past cleanups in 13 named-agent sessions: Rudius, Twin, Oliver v6.0, Roster, Cadence, Forge, Vega, Argus, Snapper v1 and v2, Tempo, Keeper, Castor. In the Codex sessions of 11-01..07, only Castor had cleanups.
- A replay of every quiet gap in those sessions, 2026-11-01..07.

**Findings.**
- **L1 Idle time measures Erik's absence, not finished work.** "No code change for 90 min" would have posted 35 notes in the week. New work followed 30 of them, and a cleanup followed 11. The first plan's "0 of 19 wrong" came from sampling only cleanup moments. Always replay a rule over the whole history, not just the positive events.
- **L2 Cleanups that came too early had a code edit 0.3-16 min before.** Work resumed after all 7 of them. Cleanups that held came 3-13 h after the last edit, while Erik had been silent for hours.
- **L3 Erik's approval words do not mark the end.** "Perfect", "good" or "works" followed by "but", "now" or "can you" started a new task every time. A status question after a long gap ("update me on the status") came right before 4 of 8 real cleanups.
- **L4 Passing tests, commits and GATE PASS did not separate ready from not ready.** Tempo had 12/12 PASS 6 s before a premature cleanup. Commits mostly happen during the cleanup, so uncommitted files are work for the cleanup, not a sign it isn't time.
- **L5 The agent's own answer separated best.** "Nothing is waiting" meant ready. "About half built" and "No, not a full cleanup" meant not ready. Ask the agent, then check its answer against the leftovers.
- **L6 Broadcast cleanups hit busy agents.** One "clean up now" sent to every agent reached 1 ready agent and 2 mid-build. Removing scratch files is safe at any time. The text, code-review and restart passes need finished work.
- **L7 Shell writes are three times as common as editor writes.** Counting only Edit/Write tool calls misses most changes. The Agent Files index (`paths[].when`) has write times from the transcripts for editor writes, shell writes, Codex patches and repos outside the cwd. Filter out notes, scratch, `/tmp` and tool state.
- **L8 Cleanups write files too.** A rule keyed on "new work since the last cleanup" fires again after every cleanup, unless writes made during the cleanup (until Erik's next prompt) are ignored. Agents often clean up from memory without calling the skill, so the cleanup itself is hard to detect.
- **L9 Matching "GATE PASS" as plain text also catches code and git logs.** Count only bench's own result line: `(^|\n|")GATE PASS(\n|"|$)` on JSON-dumped tool output.
- **L10 Peer files do not mark throwaway sessions.** Every live link in `~/.claude/agent-peers` was `relation: extend`, a real project agent. So "child sessions still open" is not a leftover signal.
- **L11 Final reports are rare.** Only about 4 a week, across 13 agents, used project-run's report lines (`Open:`, `Tested:`). A rule that waits for them fires rarely.
- **L12 Note mechanics.** `pinned-buddy-note --id X` on an existing note reopens it even after Erik closed it, so check the pin's `closed` list first. There is no way to remove a single note, only `--clear`, which once wiped Erik's notes.

**Measured costs** (9 live agents):
- Reading the pins, the Agent Files index and the last 2 MB of each transcript took 0.16-0.28 s and 25 MB.
- `git status` on `/mnt/c` costs 150-190 ms per folder with a pathspec, and 560-620 ms without one.
- The tmux pane option `@tmax-agent` gives working or waiting per pane, for Claude and Codex.

**Design that was built** (for reuse):
- A cron job every 10 min reads each live named pin.
- An agent gets a note in its own pin when a finish signal (bench's GATE PASS line, or a final report) comes after its last work change and leftovers exist. Leftovers: PROJECT.md open items, uncommitted files, `*.bak` or `__pycache__` files, or an audit Clean % under 100.
- Agents that are only quiet go into one shared note on the main session.
- Each note is posted once per piece of work and removed when work resumes.

## Cleanup

- **Deleted:** `cleanup_signal.py`, `test_cleanup_signal.py`, `replay.py`, `install-cron.sh`, `README.md`, `BENCH.json`, the scratchpad research files, `~/.cache/cleanup-signal/`, and row C20 in `~/agent-editor/tools/pc-link/memory/auto-cleanup-systems.md`.
- **Reverted:** `pinned-buddy-note --remove` and its CHANGELOG line, in the pinned-buddy repo.
- **Removed by Erik's uninstall:** the `# cleanup-signal` crontab block and `~/.local/bin/cleanup-signal`.

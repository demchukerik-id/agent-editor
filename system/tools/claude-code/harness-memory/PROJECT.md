# harness-memory

Agent: Sable v1.0 · Started: 2026-11-26 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/claude code/harness-memory`

## Start here (for the project agent)

You are Sable v1.0, the agent for this project only. Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

Agent Editor's agents keep a structured memory of every change to their own harness (skills, hooks, gates, rules): root cause, change and why, predicted effect written before, observed result after, and read it before changing the harness again (SIM, arXiv 2611.18856).

Erik, 2026-11-26: "setup memory and rules." The practice-task benchmark (replayable evolve set) is out of scope for v1.

## Source: the paper (arXiv 2611.18856, read 2026-11-26)

- One JSON per run: `problems[]`, each `{id, name (root-cause hypothesis), opened_round, attempts[]}`; attempt `{round, accepted, backfilled, what, files, predicted, fixed, missed, passed, total, domain}`, plus provenance (domain, benchmark, policy model).
- Predictions written before evaluation, fixed/missed after. Only accepted edits recorded, also when they regress.
- Proposer gets the whole SIM in its system prompt, no retrieval. Proposer decides match-or-new; identical root-cause text merges.
- Prompt rules (D.2): prior experience not orders; check domain/model of each entry; start from a matching diagnosis; reassess after a model or benchmark change; revise or override on new evidence; revisit a tried direction only with new evidence; open a new problem when none fits; trust records less when both benchmark and model changed.
- Results: Full SIM beat harness-only carry-over in all 10 comparisons; coding paired study +2.36, 9/10, p=0.003. Problem-only memory was inconsistent, sometimes worse than none.

## Questions and answers

- Q1 What counts as the harness: default `~/agent-editor/tools/skills/**`, `~/.claude/hooks/**`, `~/.claude/scripts/**`, `~/.claude/global-rules.md`, `~/.claude/settings.json` hooks, `~/.codex/hooks.json`. Not project code, not memory files.
- Q2 Reminder or block: default a reminder (non-blocking) injected the first time a session touches the harness, with the matching records. Blocking gates caused six false alarms on Argus in one evening.
- Q3 Seed the memory from `project-run/references/lessons.md` (about 25 incidents, each already "what happened + rule"): default yes, marked `backfilled`.
- Q4 Observed results: default filled by the agent with `sim observe`; records still waiting show up in the reminder. Automatic fill from audit/speed data is v2.

## Decisions

- D1 Lives as a skill `~/agent-editor/tools/skills/harness-memory/`: both Claude Code and Codex already read agent-skills, and it ships with Agent Editor's agent setup. Store path from the script's location, overridable with `HARNESS_MEMORY_DIR` (product rule: no personal paths).
- D2 One JSON file per problem under `records/`, ids `P-<yymmdd>-<4 hex>`: agent-skills is live-synced between PCs, so one shared file would conflict when both PCs write.
- D3 `sim list` prints the whole memory compactly (paper: whole SIM in prompt, no retrieval) with a token budget; `sim list --match <path>` puts records touching that file first.
- D4 Hook: one shell script on PreToolUse for Claude and Codex. A `grep -F` on stdin for the harness roots runs first (3 ms measured vs 21 ms for python), python only on a match. Fails open, never blocks.

## Plan

- Architecture: skill (SKILL.md with the 8 paper rules adapted, `scripts/sim.py` CLI, `records/`), PreToolUse reminder hook, backfill from lessons.md. Lost: P1 skill text only (agents skip it: the reminder is what makes it happen); P3 blocking gate (false alarms, Argus lesson); P4 single JSON file (sync conflicts).
- Budget: hook 3-5 ms on tool calls outside the harness, under 60 ms on a harness edit, 0 idle cost, no background process. `sim list` output under 4,000 tokens; above that, oldest closed problems collapse to one line.
- Tests: unit tests for sim.py (open/attempt/observe/merge/list budget), hook tests with recorded Claude and Codex payloads, a live run on this session and one Codex session.
- Files: this folder for drafts and tests; final copy into `~/agent-editor/tools/skills/harness-memory/` in one go (live-synced).

- D5 (2026-11-26, Erik "go ahead"): Q1-Q4 defaults accepted.
- D6 Hook reminder capped at 1,500 tokens: Claude Code moved the first 10.4 KB reminder to a file and showed a 2 KB preview (recorded in the memory as P-261126-57fe attempt 2).
- D7 Codex hook not trusted on my side: Codex runs a new hook only after the user approves it (`hooks.state` in config.toml). Writing a trusted hash myself would bypass that prompt.

## Files outside this folder

- `~/agent-editor/tools/skills/harness-memory/` (skill, 33 records), linked by install.sh into `~/.claude/skills/` and `~/.agents/skills/`. Untracked in git: agent-skills has not auto-committed it; commit waits for Erik.
- PreToolUse entry in `~/.claude/settings.json` and `~/.codex/hooks.json` (backups in the session scratchpad).
- `~/.local/state/harness-memory/seen/` session markers, pruned after 7 days (registry row C25 in `~/agent-editor/tools/pc-link/memory/auto-cleanup-systems.md`).
- `scripts/backfill_lessons.py` here: one-time seed, stays in this folder.

- Agent Editor package: `agent-editor/release/payload/manifest.json` (2 items) and `payload/install.sh` (skill links for Claude and Codex, PreToolUse hook in `~/.claude/settings.json` and `~/.codex/hooks.json`, tagged `agent-editor/current`). Backups in the session scratchpad. App installs keep records in `~/.local/share/harness-memory/records`.
- This PC keeps its manual hook entries until the app installs here; both then run and the session marker keeps it to one reminder.

## Test results

| Rung | Result | Numbers |
| --- | --- | --- |
| Unit + hook tests (`test_sim.py`) | PASS on live copy after review fixes and the legacy-layout fix | 61/61 |
| Live Claude session | reminder injected once, inline | about 6 KB |
| Live Codex session | reminder received after the user trusted the hook | fresh codex exec |
| App install, throwaway home, run twice | all STEP ok, one hook entry each, records outside the version folder | 0 personal hits |
| M1 hook cost, non-harness call | 2.3 ms | target 5 |
| M2 whole memory | 3,648 tokens | target 4,000 |

## Open items

- Erik, 2026-11-26: no commit or sync; other PCs get it by installing Agent Editor. Shipped in the app package (see Files).
- Q5 open: ship the user's 33 records with the app, or start each install empty (default: empty).
- From 2026-11-27: observe P-261126-57fe attempt 1 prediction 2 (8 of 10 harness edits recorded).
- v2: fill observed results from audit and speed data; replayable practice-task set.

## Log

- 2026-11-26 late: two review rounds and three audit rounds; fixed 11 review findings, a save_head bug that dropped inline attempts (attempts 1-2 restored), migrated all records to one file per attempt; Codex verified after the user trusted the hook.

- 2026-11-26: watched the AI Search video, read the paper, project started. Plan and benchmarks written.

### 2026-11-28 scope fixes (Lark's check)
- F12 false reminder: a heredoc writing /tmp/p.md plus a later run of bench.py reminded. The code-write scan now reads only the inline script (heredoc body or `-c`/`-e`) and its own command line. Heredoc bodies are data unless fed to an interpreter (code) or sh/bash (shell).
- F13 missed roots: roots now also come from the scripts that hooks in ~/.claude/settings.json and ~/.codex/hooks.json run (their folder, or the file itself in a bin folder; logs skipped), and from plugins installed from a local folder. `sim roots` lists them. hook.sh caches them in ~/.local/state/harness-memory/roots.txt and rebuilds it when settings.json, hooks.json or installed_plugins.json is newer.
- F14 found on the way: multi-line commands were parsed as one line (shlex treats a newline as a space).
- Tests 75/75 (14 new, all fail on the old code). Non-harness hook call 3.3 ms warm (was 1.9; target 5). Recorded as attempt 7 of P-261126-57fe, observed.
- Open (Sable, due 2026-11-28 about 1 h after the scope fix): check whether harness edits made since the fix got a sim attempt. Marker file ~/.local/state/harness-memory/check-from-2026-11-28; compare files under `sim roots` newer than it with new attempts in `sim list`. Pinned reminder note id sim-check.

### 2026-11-28 end-of-turn nudge and daily check (Erik approved)
- Real use after the scope fix: 6 of 9 changed harness files recorded; the 3 misses were docs beside a recorded change.
- PreToolUse now notes each harness file a session writes (~/.local/state/harness-memory/touched/<session>). `hook.sh stop` (Stop hook, Claude and Codex, also in the app installer) names those no attempt from the last 24 h lists, once, via decision block. New: `sim files` (add files to an attempt), `sim gaps` (changed harness files without a record; skips ~/.codex/config.toml, which Codex rewrites itself; tolerates records written with a guessed folder).
- Tests 85/85. Stop hook with nothing to check 3.3 ms. Live headless Claude session got the nudge once and answered it (it judged the scratch test file not worth a record).
- Daily check, local to this PC: daily/daily.sh, cron 09:00 marked `# harness-memory daily`, 2026-11-29 to 2026-12-05. Opens one agent (daily/brief.md) only when gaps exist, after 3 min with no Windows input; on 2026-12-05 it writes the week result into attempt 8 and removes its cron line. Log: daily/daily.log.
- Codex runs the new Stop hook only after Erik approves it once in a Codex tab (/hooks).

### 2026-12-05 daily check week result (Cairn)
- Week 2026-11-28 to 12-05: 108 harness files changed, 102 recorded by the agent itself (94%, prediction at least 90%), 1 by the daily check, 2 by the owner after the check asked, 3 never recorded (voice-clone-server, indexer sessions.py and test_sessions.py). Written into P-261126-57fe attempt 8.
- The check ran on 3 of 8 days (no daily.log line 11-30 to 12-04, cause unknown). `sim gaps` flags ~/agent-editor/tools/skills/AUDIT.json, which the agent-audit cron rewrites every 5 min.
- Cron line `# harness-memory daily` removed, brief-*.md files deleted.

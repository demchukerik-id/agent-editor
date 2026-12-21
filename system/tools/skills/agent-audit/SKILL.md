---
name: agent-audit
description: Score another agent's finished task as Complete % and Clean % with one line of evidence per check, from a fresh read-only run, send the failures back to the builder, and gate "done" claims that have no fresh proof with the proof-gate Stop hook. Use when Erik says "audit this agent", "is <agent> really done", "what percentage is done", "how clean is the work", "check that it followed the cleanup", when an agent's benchmark reaches GATE PASS, when an audit's failures arrive in your pane, or to switch the proof gate on, off or to log-only. Not for checking your own work before you report (use task-benchmark and double-check), and not for doing the cleanup itself (use project-cleanup).
---

# Agent audit

An agent's own "done" is not evidence: on Erik's history, 3 of 116 work turns looked at the screen after the last change, and that is where most send-backs came from. This skill has two parts. The proof gate stops a "done" claim inside the builder's turn until it has fresh proof. The audit scores a finished task independently, from the transcript, the files and the benchmark, never from the builder's summary.

## Read first

| Case | Read first | Why |
| --- | --- | --- |
| Judging how much to trust the numbers | `references/examples.md` | What the replay on real send-backs measured, rule by rule |

## 1. Run an audit

```
agent-audit "<Name vX.Y>"            # pin name, plus the version when the pin has one ("Desktop" has none)
agent-audit "<Name vX.Y>" --dry-run  # print only, write nothing
agent-audit "<Name vX.Y>" --send     # gate mode: failures go to the builder's pane
```

`bench.py score` starts `agent-audit --dir <task> --send --auto` in the background on every GATE PASS, so a task is audited the moment its builder calls it done; `--auto` skips a checklist that is unchanged since its last audit, and `AGENT_AUDIT_AUTO=0` turns it off. A daily cron job (installed with the 5-minute one by `scripts/install_sweep_cron.sh`, `--remove` takes both out) runs `agent-audit --sweep --mb 1`: every agent that wrote at least 1 MB that day (Agent Files day file) and has new work since its last audit is audited in gate mode; one line per agent goes to `~/.cache/agent-audit/sweep.log`.

It finds the agent's sessions, pane and written files from the pin files and the Agent Files index, and audits every project it worked on: each folder of a BENCH.json it wrote, and each folder it worked in that holds a PROJECT.md (`--dir` audits one). The card shows the totals over all of them, and the index lists each project. A cron job runs `agent-audit --refresh` every 5 minutes: each open agent whose transcripts or written files changed is re-scored with a quick pass (no headless call, about 0.5 s per agent; an unchanged agent costs a few file checks), so both scores follow its work and cleanup. A pass counts as current after a later code change when a test-suite run after that change passed. The scope of a project is its folder plus the paths its PROJECT.md lists, and a folder whose BENCH.json another agent wrote is scored for that agent only. One run takes about 10 s and 4 cents, and nothing runs between audits.

**Complete %** = confirmed checks / (all checks + Erik's requests that no check covers):
- a pass counts only if a command ran between the last code write and the pass; otherwise it is `stale`
- `user` and `na` stay in the total as `unverified`, so a builder cannot score by moving hard checks there
- a check with a `run` command (`bench add ... --run "<cmd>"`) is re-run in a copy where `/mnt/c` and `~` are read-only, with no network, and it must fail on the version from before the task, so `true` or a test that misses the change counts as failed
- the checklist is frozen at the first audit: a check removed or reworded later fails
- one headless call maps Erik's own requests from the transcript to checks; an uncovered request counts as failed
- a judge reads the builder's last report and the commands and output after its last change; a claim the proof does not cover fails as `FINAL`

**Clean %** = the project-cleanup passes that apply (by task size, not the builder's say) with proof: open items 0, test folders and their session files gone, no `*.bak`/`*.tmp`/`__pycache__` or dead-pane `%<N>.json` files, README written after the last code change, a review after the last change, a restart after the last change, memory or lessons written. Uncommitted files are listed as information only: committing is not a rule (Erik, 2026-11-08).

## 2. Done time: clean, judge, send back

When a builder's benchmark passes, and in the daily sweep (or `--judge` by hand), the audit first deletes safe leftovers inside the project folder: `__pycache__` and `.pytest_cache`, untracked `*.bak`/`*.orig`/`*~` older than 7 days, `*.tmp` older than a day, and state files of panes gone for a day. Each deletion is a line in `~/.cache/agent-audit/cleaned.log`. Nothing else is deleted automatically: commits, real files and restarts go to the agent or to Erik. Then a read-only headless judge (no hooks, no saved session, $0.40 cap) scores the four cleanup steps that need reading (open items, docs, review, memory) from the files and transcripts, given the script's measured facts; quick refreshes keep that judgment until the agent writes code again. Failures go to the builder only when a score is under 70%, at most 3 rounds, then to Erik.

Wrong verdicts feed the rules: `agent-audit "<agent>" --dispute STEP "why"` logs one (each becomes a rule fix with a regression test); `--grade STEP pass|fail` records Erik's own verdict, and the index shows the agreement with his grades.

A later code write makes earlier passes stale until they are re-checked. So a one-line change does not drop the card to 0%, the index keeps the last fully proven value per project (`complete_proven`, `clean_proven`, with `_at` times) and the count of stale items (`stale`, `clean_stale`). The refresh sends the builder one short re-check nudge per burst of edits (10 min after its last code write).

## 3. Use the result

The task folder gets `AUDIT.json` (every verdict with its reason), and `<Agent Files>/audits.json` gets the latest numbers per agent for the Sessions panel. With `--send`, the builder gets the failures as plain field text (never free judge text, so nothing from a transcript is relayed as an instruction). After 3 rounds, or when its pane is gone, Erik gets a note instead.

## 4. Answer an audit (builder)

When `[agent-audit]` failures arrive in your pane: fix each at its source, re-verify with a fresh command after your last change (a screenshot you read for anything on screen), set the check again with that evidence, then ask for a new audit. Do not reword, drop or move checks to `user`/`na`: the freeze counts that as failed.

## 5. The proof gate

`scripts/proof_gate.py` runs as a Claude Code Stop hook. When a turn changed real files (not `/tmp`, the scratchpad or notes like `*.md` and BENCH.json) and the last message claims done, fixed or works, it needs a command after the last change, and for UI files or clear visual claims ("now shows", "looks right", pixels) a screenshot read after it. Otherwise it blocks the stop with the reason, at most twice per turn. It costs about 60 ms and 20 MB per turn, and fails open on any error.

```
echo log   > ~/.config/agent-audit/proof-gate-mode   # decide and log only (default while voice replies are spoken on blocked turns)
echo block > ~/.config/agent-audit/proof-gate-mode   # block
touch ~/.config/agent-audit/proof-gate-off           # off
tail ~/.cache/agent-audit/gate.log                   # one JSON line per decision; trimmed to 2000 lines past 512 KB
```

## Verify

```
python3 -I scripts/test_agent_audit.py && python3 -I scripts/test_proof_gate.py
```

PASS looks like: `61 passed, 0 failed` and `35 passed, 0 failed`. Both use only temp folders they create.

## Gotchas

- The pin key must match the Sessions rows exactly: the name, a space and the version only when the pin has one.
- A real audit writes into the builder's task folder and the panel index; use `--dry-run` while testing.
- The headless calls run with `--setting-sources ""` from an empty temp folder, not `--bare`: `--bare` ignores the OAuth login and fails.
- Stale is decided by time, so another agent's later edit in the same folder also makes a pass stale. Read the reason before sending it back.

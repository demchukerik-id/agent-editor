# agent-self-close

Agent: Dusk v1.0 · Started: 2026-11-28 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/claude code/agent-self-close`

## Start here (for the project agent)

You are Dusk v1.0, the agent for this project only. Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

Any agent (Claude or Codex) closes itself fully on request, and can schedule its own reopen ("close yourself and reopen in an hour") that fires even while it is closed and resumes the same conversation where it left off.

## Questions and answers

- Q1 Editor closed at reopen time: decided (agent-autonomy rule, 2026-11-28), start the agent in tmux and queue its tab, it shows when the editor opens.
- Q2 Erik typing at reopen time: decided (agent-autonomy rule, 2026-11-28), wait for 30 s with no input (up to 10 min), then open the tab without focus.
- Q3 PC asleep or off at reopen time: decided (agent-autonomy rule, 2026-11-28), run as soon as the PC is awake again, never wake it.
- Q4 Plain "close your session" while a build or job of that agent runs: decided (agent-autonomy rule, 2026-11-28), close anyway, the agent says what it stops before closing.
- Q5 Scope: decided (agent-autonomy rule, 2026-11-28), one-shot reopens only (no daily schedules), and roll out to mmh-012 by co-test once it works here.

## Decisions

- D1 Name: Dusk v1.0 (the brief's "Agent v1.0" is a role word, the pin already said Dusk).
- D3 One command with subcommands (close, list, cancel, fire) instead of separate tools.
- D4 Skill only, no global-rules line: the skill's description triggered on plain "close your session" in fresh Claude and Codex chats (tested), so a rule adds nothing.
- D5 Codex: run with escalated permissions (its sandbox blocks the tmux socket). Adding a Codex prefix rule was blocked by the safety check; that is Erik's call.
- D2 Timer: Windows Task Scheduler, not WSL cron. WSL2 stops its VM once no wsl.exe client is attached (every tab closed), and cron dies with it. A scheduled task runs `wsl.exe ... agent-reopen <id>`, which boots WSL if needed. State (what to reopen, the note) stays in WSL.

## Plan

- Architecture: one script `agent-self-close` in the shared skill `~/agent-editor/tools/skills/agent-self-close` (live-synced to mmh-012). Close: find chat id (CLAUDE_CODE_SESSION_ID / CODEX_THREAD_ID) and pane (pinned-buddy pin), double-forked closer waits for the reply to end (@tmax-agent hook state, or 3 s still screen for Codex), runs existing `agent-close`. Reopen: one-shot Windows task `\AgentReopen\<id>` -> `fire <id>` -> wait 30 s user idle (max 10 min) -> `agent-spawn <agent> <dir> --resume <id> --context-file <note>`. Lost: WSL cron (dies with the VM), `at` (same), a WSL daemon (idle cost).
- Budget: 0 cost while idle (no process; Windows task only). Close: 1 schtasks.exe call (0.3 s) to register, then 5-11 s to fully closed. Fire: ~0.6 s per idle poll, 8-15 s to a reopened tab.
- Tests: real end-to-end on throwaway Claude and Codex chats (rung: live), list/cancel on test records.

## Files outside this folder

- `~/agent-editor/tools/skills/agent-self-close/` (SKILL.md, scripts/agent-self-close): the code. Live-shared to mmh-012.
- Symlinks: `~/.local/bin/agent-self-close`, `~/.claude/skills/agent-self-close`, `~/.agents/skills/agent-self-close` -> the skill.
- State: `~/.local/state/agent-self-close/` (pending/, log capped at 400 lines, closer.out).
- Windows: Task Scheduler folder `\AgentReopen\` (one task per pending reopen, deleted when it fires or is cancelled).
- Harness memory: problem P-261128-4e8d.

## Test results

| Rung | Result | Numbers |
| --- | --- | --- |
| Claude close + reopen (told the command) | PASS | closed 5.5 s, 0 of 5 processes left; fired on time, waited 26 s for idle, same chat followed its note |
| Codex close + reopen (told the command) | PASS after 2 fixes | closer had no hook state (fixed: still-screen check); sandbox blocks tmux (fixed: escalation); closed 8.7 s, 0 left; idle wait 113 s |
| Fresh Claude + Codex, plain "close your session and reopen in 2 minutes" | PASS | skill found unprompted; closed 5.9 s / 10.5 s, 0 left; both reopened and followed the note |
| Plain "Can you close your session?" on both | PASS | both gone in 14 s, 0 left, no task left |
| list / cancel (by name, by id) | PASS | Windows tasks 2 -> 0 |
| Review round (independent subagent) | 9 findings, all fixed | stale pins could name another agent's pane (pins now trusted only if newer than the tmux server); editor-closed reopen held WSL; failed reopens now flagged in list; no task time limit; close waits for the Stop event; re-check open before resume; reject past times; quoted path |
| Retest after fixes, fresh Claude + Codex, plain words | PASS | PowerShell task registration timed out under load (ten agents closing) -> switched to schtasks.exe /XML, 0.31 s; closes 6.0/9.3 s, 0 left; both reopened and followed the note; no task left |
| Cold WSL start, PC asleep at reopen time, editor closed | NOT TESTED | would need wsl --shutdown (kills every agent) or closing Erik's editor |

## Open items

- mmh-012: skill arrives by live sync; links in ~/.claude/skills and ~/.agents/skills there need agent-skills/install.sh; co-test pending.
- Codex auto-review must approve the escalation each time; a Codex prefix rule for agent-self-close would remove that (Erik decides).
- Not tested: cold WSL start, PC asleep at reopen time, editor closed at reopen time.

## Log

- 2026-11-28: project started. Dusk pinned, questions Q1-Q5 asked; Erik's reply did not answer them, so the defaults stand as decisions per the agent-autonomy rule. Research started.
- 2026-11-28: built and tested on desktop-fpco25a (all PASS, see Test results). Code moved into the shared skill.

## Erik's request (2026-11-28, verbatim)

"I want to be able to say to any of my agents, either you or other agents, 'Can you close your session?' It should close its session. It should literally close, quickly and efficiently, and be fully closed so nothing runs in the background, because that takes memory and compute from the computer and slows it down. That's not ideal.

I also want to be able to ask for automations like 'close yourself and then reopen within one hour.' The agent should reopen itself. Scheduling should work even when it's fully closed, and when it reopens, it should return to where it was before. Let's build that."

## What exists already (check, do not rebuild)

- `agent-close <pane> [--dry-run]` (~/.local/bin): four-layer close (quit the agent, tmux kill-session, HUP both shells and kill leftovers, stop the orphaned Windows terminal host so the editor tab goes away). Documented in the agent-rename skill. An agent closing ITSELF must run it detached (setsid/nohup), since the first layers kill its own shell.
- `agent-resume claude|codex <id or title>` reopens a past conversation in its own editor tab, with `--context-file` for a brief and a kickoff. `agent-spawn` is the underlying launcher.
- Agent Editor tabs come from the agent-tabs extension (request files). Erik's PCs: WSL2 + Windows; cron runs in WSL (pc-link uses it). WSL may be shut down while Windows runs: decide whether the reopen timer must live on the Windows side (Task Scheduler) or whether WSL cron is enough, and say why.
- Rules: no focus stealing (open a reopened tab only when Erik has had no input for a short while, or say why not), heavy work via heavy-run, never kill another agent's processes, test on throwaway sessions only.

## Expected result

1. Saying "close your session" to any Claude or Codex agent closes it fully within seconds: no agent, shell, tmux session, child process or editor tab left. Proven with a process list before and after.
2. "Close yourself and reopen in <time>" schedules the reopen, closes fully, and at that time the same conversation reopens in an editor tab, with a short note to the agent saying it was reopened and what it was doing, so it continues.
3. Works for every agent, not just the ones you set up: a skill or global rule all agents load, plus Codex.
4. A list of pending reopens and a way to cancel one.
- 2026-11-28 10:20: review fixes and retest PASS; throwaway sessions and their files removed; cleanup row C29; closing on Otter's relay of Erik's wrap-up instruction.

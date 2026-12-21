# Fast actions

Agent: Quarry v1.0 · Started: 2026-12-01 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/actions`

## Start here (for the project agent)

You are Quarry v1.0, the agent for this project only. Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

Fast, accurate actions: the user's repeated requests (open what he asks to see, start a new Claude or Codex session, and more) run through a direct, tested path inside Agent Editor and the agents, so they are done quickly and almost always right.

## What the user asked (2026-12-01, voice, relayed by Mica v1.0 who was recording his editor)
"I want to find out how I can open these things you see when I request something to be opened. I want to find out how we can make this action as quick as possible, and also make sure the accuracy of my request being followed is as close to 100% as possible. There are some actions I do repeatedly, like 'create me a new cloud [Claude] session' or other types of actions. I'm not going to remember all of them right now, but they're there. Yes, it's an agent doing the actions, but I want these actions done in an efficient, fast way where I make the request, the action is done, and then the response comes back, in some cases fast as well. So let's build it inside our system."
"What I expect is for you to create a plan for optimizing how the actions get done, and use subagents to research if you need help. Then implement it."
"Keep in mind this system will eventually be used by other users, so it needs to work well on their machines as well as mine."

## Context from Mica (handover)
- "These things you see when I request something to be opened": agents' pin notes carry buttons (Read note, Open video, open page); files and pages open in the editor's file panel (`agentEditor.filePanel.open`, terminal path clicks); HTML pages open in his browser (review-page `open_review.sh`). Find every kind of "open" he asks for in recent transcripts (agent-files and extract-context skills; never grep all of ~/.claude/projects).
- Repeated actions to mine from his transcripts: new Claude / Codex session (`agent-spawn`, /create-claude, /create-codex), resume or close an agent (`agent-resume`, `agent-close`), rename, install a tested build, record (`rec start`, Ctrl+Alt+R), open a page or file, screenshots ("look at my screenshot"), check what agents are doing (`agent-board`). Measure how long each takes today from request to done, and how often an agent got it wrong.
- Start with project-run step 2 (pin, read this file and lessons.md), then step 3/4: research with 2-4 subagents, a plan with numbers (time per action before/after, accuracy), mockup first for anything he sees, build after his OK.
- Report to the user yourself. Mica (pane %1477) keeps the recording system; ask her about rec/pin-note buttons if needed.

## Questions and answers

- Q1: Which actions are in scope first? Default: the top 5-8 by how often Erik asks, mined from the last 7 days of transcripts (research R1), not a guessed list.
- Q2: May an action run with no model turn at all (prompt hook acts on its own, ~0.1 s), or must the agent always see it? Default: no-model path only for unambiguous, harmless actions (open, show, look at screenshot, new session); anything that closes, installs or sends goes through the agent with the exact command handed to it.
- Q3: Is "done" for an open action "the window/tab is visible", checked by the action itself? Default: yes, each action verifies its own result and prints one line.
- Q4: Other users: ship it inside Agent Editor (built-in) rather than Erik's ~/.local/bin? Default: yes, catalog + runner shipped with the editor; Erik-only extras stay in his setup.

## Decisions

- D1: Research first with 3 parallel subagents (R1 transcript mining with timings and error rate, R2 inventory of existing action paths and latency, R3 architecture options), then plan with numbers, mockup for anything Erik sees, build after his OK.

## Plan

- Architecture:
- Budget (time per run, peak memory, idle cost, how often):
- Tests (rungs from testing.md):

## Files outside this folder

Anything this project put elsewhere (symlinks, configs, installed copies), so cleanup and other PCs can find it.

-

## Test results

| Rung | Result | Numbers |
| --- | --- | --- |

## Open items

-

## Log

- 2026-12-01: project started.
- 2026-12-01: R3 architecture back: pick = one `act` catalog CLI + prompt hook (run-and-block for strict, harmless matches; hint injection for medium; nothing otherwise). Prompt block pattern proven by agent-voice `is_repeat` (checked). Codex block support unverified live.
- 2026-12-01: R2 inventory back: no catalog, 3 separate WSL->editor channels (agent-tabs queue 55-74 ms, agent-files open.json single slot no ack, recorder queue 0.6-1 s). No shell command opens a file in the file panel. Screenshot rule hard-codes Erik's path, `ls -t` takes 4.3 s on 1,243 files. Spawn to tab 2.4-8.6 s.
- 2026-12-01: R1 transcript mining back (581 real prompts, 14 days, Claude only; Codex had none from Erik). Speed is not the main loss: pure actions already take 10-20 s median. Losses: (a) every confirmed wrong reopen/message came from not knowing which agent owns a feature (Forge vs Quill, Finch vs new fixer); (b) 7 "open it" asks only because the agent built a page and never opened it; (c) misheard app names (Parsec as "paces"); (d) "look at my screenshot" is 10% of all prompts (61), each costing an `ls -t` of 4.3 s. Scripts and data: /tmp/claude-1000/quarry-research/ (erik_dedup2.json = labelled-set source).
- 2026-12-01: draft plan (not yet shown to Erik): one `act` CLI catalog (open, spawn, reopen, who-built, screenshot, app with alias table, record, board) + one prompt hook (run-and-block for strict harmless matches, hint for medium, else nothing) + auto-open of pages an agent builds + owner index from pins/agent-files. Accuracy measured on a labelled set from the 581 prompts with a blind held-out part.
- 2026-12-01: side effects of research: R2 ran `build/package.py --help` (ignores --help) which re-staged ~/agent-editor/build/stage-source; install refused because the editor was running, installed app unchanged. R3 ran agent-voice prompt hook with a fake session id once.

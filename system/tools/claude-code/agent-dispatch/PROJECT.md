# agent-dispatch

Agent: Fjord v1.0 · Started: 2026-11-28 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/claude code/agent-dispatch`

## Start here (for the project agent)

You are the agent for this project only (keep the random pin name you got). Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

When Erik asks any agent to 'find me an agent for this issue, or open a new session', it picks the best existing Claude/Codex session or starts a new one with a proper starter brief, and opens it in an editor tab.

## Brief from Lark v2.0 (2026-11-28) — you report to Erik yourself

Erik's words (verbatim, trimmed): "This is one of the features I use often: asking my agents to open other agents, or presenting an issue and sending it to any of my agents ... I can message them, give them an issue and a description of that issue, and say, 'Can you find me another agent, or open a new session?' ... I want the session I'm messaging to open another existing session or a new session, depending on the issue and which is the better choice ... I want you to be really precise about finding the good session ... Let's say a session has had one compaction and is about half done. That's a good session ... If he runs into more than two compactions, you should not use him, usually, depending on the problem ... If nothing is applicable, let's create a new Claude session and give it the skills and context of our app, the whole setup. It can include skills and hooks ... I want you to organize that within Claude and within Codex ... we give proper context to a new Claude or Codex session first, and then we move on to the work, making sure the agent is prepared to do it, especially when it's new." And: "do the work at a high quality, really high quality. Things should be done fast, with no bugs, and in an efficient way ... make the best decisions, think through more things than you normally would, do better research, and send out more agents."

Worked example of today (what you are automating): Erik showed the Agent Sessions panel with misplaced mascots. Lark checked candidates: Otter v1.0 owned the panel (last writer of sessions.js per `agent-files who`, redesign subline), 54% context, 0 compactions, open -> sent Otter the precise issue; Otter fixed it. Earlier: "find the agent that built the camera panning" -> `agent-files who --words dota camera` -> Forge v2.0 (closed) -> resumed with its full chat, index run, tab opened in Sable's column.

Inputs ready for you: `research/findings.md` (inventory P1-P12, data fields, gaps G1-G8, vendor guidance F1-F14 and a synthesized reuse rule), `starters/agent-editor.md` (a verified 98-line starter brief for new Agent Editor sessions).

Build (your plan decides the details; write it here first, then benchmarks with task-benchmark):
1. One command any agent runs, Claude or Codex (e.g. `agent-dispatch "<issue text>" [--files ...] [--open]`): ranks named sessions for the issue (relevance from files/words/subline/project/cwd; health from context % and compactions per Erik's rule and R-B; busy/open/last active), prints the top candidates with one line of why each, and a decision: message an open session, resume a closed one, or start a new one. With `--open` it does it: brief an open session safely (G3), resume with brief + index + confirmed tab (G2), or spawn new with the starter brief + the issue (both Claude and Codex). Fast (target < 1 s for the ranking; measure).
2. A skill (`agent-dispatch`, in ~/agent-skills, live-shared to the other PC: finish edits in one go; harness-memory first) that tells every agent when and how to use it, the decision rule, and how to write the issue brief (Objective / Context / Constraints / Done when / Report to). Make Codex see it too (~/.agents/skills).
3. Starter briefs: install `starters/agent-editor.md` where the tool picks it up for Agent Editor work; design it so other apps can get their own starter later. Fix contradictions C1-C9 only where they would mislead a new session.
4. Fix G4 (the missing `handoff` skill that /create-claude and /create-codex reference) the simplest correct way.
5. Placement: open next to the agent who asked, or stacked in a named tab's group (never by column number).
Rules: read ~/agent-editor/tools/skills/project-run (you are the project agent) and its lessons; harness-memory before skill/hook edits; heavy-run for big builds; no commits/pushes without Erik's OK; test with throwaway sessions (`zz-` names) and close them; co-test for mmh-012 planned, not run. Your name: keep the random pin name you got, and set the subline "agent dispatch". Report to Erik yourself (voice).

## Questions and answers

- Q1 Placement: new or resumed tab stacks under the asking agent's tab (by tab name). Default yes.
- Q2 Autonomy: the asking agent runs `--open` itself when the top pick is clear, and asks Erik only when the top two are close. Default yes.
- Q3 Health: 0 compactions fine; 1 only for the same unit of work; 2+ never (new session gets a pointer to the old transcript). Context over 50% counts against a session. Default yes.
- Q4 New session kind: Claude unless the issue or asker says Codex (`--codex`). Default yes.
- Q5 Busy session (working now): message it only if it clearly owns the issue, queued through the inbox; otherwise next candidate. Default yes.
- Q6 G4: write the missing `handoff` skill in ~/agent-editor/tools/skills (the ~/.agents symlink already points there). Default yes.

## Decisions

- D1 Placement: new/resumed tab stacks under the asking agent's tab, found by tab name (Q1 default).
- D2 Autonomy: the asking agent runs `--open` itself when the top pick is clear; asks Erik only when the top two are close (Q2 default).
- D3 Health (Erik's rule, via Lark 2026-11-28): 0 or 1 compaction and up to about half the context = good. 2 compactions only when the session clearly owns the issue. More than 2 never: new session with a pointer to the old transcript.
- D4 New session kind: Claude unless the issue or asker says Codex (Q4 default).
- D5 Busy (working) session: message only if it clearly owns the issue, through the inbox; otherwise next candidate (Q5 default).
- D6 G4: write the missing `handoff` skill in ~/agent-editor/tools/skills (Q6 default).
- D7 The tool's installed copy lives in the skill (`~/agent-editor/tools/skills/agent-dispatch/scripts`), so the other PC gets it with the skills; the project folder keeps the source and tests; a release is one copy, checked with cmp.
- D8 The tool shortlists and prints evidence cards; the asking agent makes the final pick. Measured: tool alone 21/30 on blind sets, agent judging the cards 26/30 (twice), right session in the top 5 in 20/22 blind reuse cases.
- D9 The co-test is drafted (docs/co-test-spec.md), not sent: it needs the browser-claude-bridge commit and agent-skills sync first, both the user's call.

## Plan

- Architecture: one Python script `bin/agent-dispatch` (symlink in ~/.local/bin), no daemon. Reads read-only: pins, per-chat stats, Agent Files `index.json` (files each agent wrote), the prompts FTS db + inbox (Erik's own words per chat), `agent-projects.json`, one `tmux list-panes`. Scores relevance (named files > path/basename mentions > Erik's words > subline/project/name > cwd), applies health (D3), busy (D5) and recency, prints the top 5 with one line of why and a decision (message / resume / new). `--open` executes it:
  - message: brief written to `~/.local/state/agent-dispatch/briefs/<time>-<slug>.md`, one line through `tmux-bridge message` pointing at it (long text never typed, lesson 2026-11-01), `agent-spawn retab` if the session has no tab.
  - resume: new `agent-spawn --resume <id>` (claude --resume / codex resume) so a resumed chat gets the same peer file + brief, trust answer, kickoff, index run and confirmed tab as a new one (fixes G2). `agent-resume` hands its resolved id to the same path.
  - new: `agent-spawn claude|codex <dir> --fresh --context-file <starter + issue brief>`.
  - placement: `AGENT_TAB_BELOW=<asker's tab name>` (D1); asker pane from `tmux-bridge id` (correct under Codex, lesson 2026-11-28).
  - Lost: LLM ranking (slow, costs tokens; the calling agent already judges the printed top 5); extending `agent-files who` (another project's code, writes caches); bash (scoring too complex).
- Starters: `starters/<app>.md`, chosen by matching the issue/files/dir to the app's paths (`starters/apps.json`); agent-editor first.
- Skill: `~/agent-editor/tools/skills/agent-dispatch/SKILL.md` (Claude via ~/.claude/skills, Codex via ~/.agents/skills symlinks); `handoff` skill for G4.
- Budget: ranking under 0.5 s (cap 1 s), peak RSS under 100 MB, 0 cost idle (runs only on demand), brief files capped at 14 days / 200 files, pruned by the tool itself.
- Tests: unit tests on fixtures (health rule, busy rule, decision); real-data eval set of labelled issues (precision of the top pick); real end-to-end for message, resume and new (Claude and Codex) on throwaway sessions, then closed.

## Files outside this folder

Anything this project put elsewhere (symlinks, configs, installed copies), so cleanup and other PCs can find it.

- `~/agent-editor/tools/skills/agent-dispatch/` (SKILL.md, scripts/agent-dispatch, scripts/test_dispatch.py, assets/starters/) — installed copy, untracked in git until the user commits
- `~/agent-editor/tools/skills/handoff/SKILL.md` (G4, written by a subagent) — untracked
- `~/agent-editor/tools/skills/install.sh` +2 lines (links ~/.local/bin/agent-dispatch)
- links: `~/.local/bin/agent-dispatch`, `~/.claude/skills/agent-dispatch`, `~/.agents/skills/agent-dispatch`, `~/.claude/skills/handoff`
- `~/agent-editor/tools/bridge/scripts/agent-spawn` (--resume, kickoff count) and `agent-resume` (through agent-spawn, any-folder id, --context) — uncommitted
- `~/.local/state/agent-dispatch/` (briefs/, project-words.json)
- `~/agent-editor/tools/pc-link/memory/auto-cleanup-systems.md` row C28
- `~/agent-editor/tools/skills/project-run/references/lessons.md` one lesson (a ranker tuned to 100% scored 57% blind)
- harness-memory problem P-261128-60ab (attempts 1-2), P-261128-e55d (handoff)

## Test results

| Rung | Result | Numbers |
| --- | --- | --- |
| Unit (tests/test_dispatch.py) | 17 passed | health 0/1/2/3 compactions, busy owner/non-owner, close call, prune, starter match |
| Tuning set (tests/eval-cases.json, 23 cases, built by an independent agent) | 23/23 after tuning | first run 18/23 |
| Held-out (tests/holdout-cases.json, 16 cases, blind) | 13/16 | first run 10/16; fixes were general (project ownership, healthy-owner rule); the 3 misses all start a new session, none picks a wrong agent |
| Ranking time | 0.2-0.3 s, 25 MB | /usr/bin/time, 3 runs |
| e2e message open session | pass | throwaway Pilot got the one-line pointer, replied GOTIT |
| e2e prompt guard | pass | zz pane on a (y/n) prompt: tmux-bridge refused, rc=1 |
| e2e resume closed session | pass | Pilot resumed via agent-spawn --resume: kickoff sent, tab confirmed, agent-tabs log `below done claude-pane-1225` under the asker, PrintWindow capture shows "Pilot v1.0" tab under Fjord |
| e2e new Claude | pass | Camber: 104-line brief = starter + issue, relation fresh, kickoff sent, replied "NEWREADY Agent Editor starter brief" |
| e2e Codex runs the ranking | pass | Sumac (Codex) ran agent-dispatch, `tmux-bridge id` gave its own pane |
| Blind agent-judge (30 cases) | 26/30 twice | holdout 16/16, validation 10/14 |
| Review round 1 | 10 findings fixed | regression tests fail on old code, pass now (22 tests) |
| e2e new Codex | pass with note | Nutmeg: brief received, replied CODEXREADY; kickoff unconfirmed because Codex showed "1 hook needs review" (R1) |

## Open items

- R1 (the user) Codex shows "1 hook needs review" at start (a new Stop hook awaits the user's approval); it swallows the kickoff Enter. Esc then Enter submits it. Only the user approves hooks.
- Test chats Pilot, Camber, Nutmeg, Sumac: removed (pins, stats, transcripts, briefs) 2026-11-28.
- B2 blind accuracy 87% vs target 90%: the remaining misses are paraphrases with no shared words and labels the labelers marked unsure; more tuning on these sets would only fit them. O1: log every real dispatch (issue, top 5, pick) to measure on real use.
- Commit/push: browser-claude-bridge (agent-spawn, agent-resume) and agent-skills (agent-dispatch, handoff, install.sh) wait for the user's OK; then send the co-test.

## Log

- 2026-11-28: project started.
- 2026-11-28 Fjord: pinned, read brief, findings and lessons; questions Q1-Q6 sent to Erik.
- 2026-11-28 Fjord: review round 2 fixes (wrapper-started agents seen as open, Windows and relative paths, cache flag, kickoff capture, skill busy rule); reinstalled, 24 tests.
- 2026-11-28 Fjord: review fixes F1-F10, evidence cards (D8), installed to ~/agent-editor/tools/skills/agent-dispatch with links; README; test chats removed.
- 2026-11-28 Fjord: built bin/agent-dispatch, agent-spawn --resume, agent-resume via agent-spawn, starters/apps.json; handoff skill (subagent, sim P-261128-e55d); tests and eval sets.
- 2026-11-28 Fjord: Lark relayed Erik's call: go with defaults, Q3 per Erik's words (D1-D6). Building.
- 2026-11-28 Fjord: cleanup. Removed the test folder's trust entry, scratch files and caches. Kept `backup/` (agent-spawn and agent-resume as they were before this project, with the two diffs) until the browser-claude-bridge commit; delete it after. Moved the resumed-tab screenshot to `img/`. Not done: a restart check (other agents were working).
- 2026-11-28 Fjord: Erik: no commit needed. Everything stays installed and uncommitted (agent-resume in browser-claude-bridge; agent-dispatch, handoff, install.sh, lessons entry in agent-skills). agent-spawn's change went in with another agent's commit 7554b24. Keep `backup/` while agent-resume is uncommitted.

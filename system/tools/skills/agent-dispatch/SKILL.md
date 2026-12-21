---
name: agent-dispatch
description: Send an issue to the best agent session, or start a new one prepared for it. Ranks the named Claude and Codex sessions by how well they fit the issue (files they wrote, the user's words to them, their subline) and how healthy they are (compactions, context, busy), then messages an open session, resumes a closed one, or starts a new one with the app's starter brief, in an editor tab under yours. Use when the user says "find me an agent for this", "give this to another agent", "send this issue to whoever built X", "which agent should fix this", "open a new session for this", "find the agent that built X", or hands you an issue that belongs to another agent's area. Not for helper subagents inside your own task (use your Agent tool), not for starting a whole new project (project-run), and not for handing over your own work (handoff).
---

# Agent dispatch

The user hands an issue to any agent and expects it to land with the agent that knows that code, or with a new agent that is prepared for it. One command does the ranking, the decision and the opening. Your job is the brief and the judgment.

## 1. Write the issue brief

Write it to a file (any path, e.g. the scratchpad). A brief that is short in words but complete in these five lines beats a long one:

```
Objective: <the symptom in the user's words, and what fixed looks like>
Context: <files, error text, screenshot paths, what was already tried, a past session's name or transcript>
Constraints: <what not to touch, files another agent owns, the user's rules that apply>
Done when: <the exact check: a command and its output, a screenshot showing X>
Report to: <you: tmux-bridge message <your pane> "...">, and/or "report to the user yourself"
```

- Your pane: `tmux-bridge id` (right under Codex too, where `$TMUX_PANE` is wrong).
- A new agent knows only this brief and its starter, so restate any rule the user gave only in your chat. Recast earlier discussion as a few lines of narrative, not a pasted transcript.
- Find the files when the user names none: `agent-files who --words <2-3 words of the issue>` (the chats where the user talked about it), or grep the project folder. Name files by absolute path.
- Without a brief file the tool writes a plain one from the issue text (Objective, Context with the files, default Constraints and Done when, Report to you). `--report-user` adds "report to the user yourself".

## 2. Rank

```bash
agent-dispatch "<the issue in one line>" --files <abs path>[,<abs path>] --brief <brief file>
```

`--files a,b` (comma-separated, absolute) is the strongest signal: pass every file the issue is about. `--dir <folder>` helps when no file is known. Not on PATH: `~/agent-editor/tools/skills/agent-dispatch/scripts/agent-dispatch`. Without `--open` (or with `--dry`) it only ranks; `--brief` is used only when it acts.

It reads only and takes under a second. Output:

```
 #  session                state      ctx cmp last   fit  why
 1  Otter v1.0             open       56%   0  36m  0.42  built 9/12 files of agent-files; paths: mascot, session; ...
 2  Oliver v5.1            closed      0%   2  18d  0.21  ...  [2 compactions: only for its own issue]
not usable: Oliver v5.1 (2 compactions: only for its own issue)
decision: message Otter v1.0 (open, idle; context 56%)
close call: the next session fits almost as well; ask the user which one ...     (only when it is one)
```

`state` open / working / closed, `ctx` context used, `cmp` compactions, `last` time since its last work, `fit` how well it matches (above about 0.3 is a real match, over 1 means it built that code). The signals, strongest first:
- who built the project folder the issue is about (share of its files, recent work counting more; the agent its PROJECT.md names)
- who last wrote the files you pass or the issue names
- the words of the files each session wrote, its subline and its PROJECT.md goal
- the user's own messages to that session (weak alone: a long chat holds almost every word)

Below the table it prints an evidence card per candidate: its subline and project, the user's first and latest message to it, and the files it worked on last. **You make the final pick from these cards**, not the tool: the ranking matches words and files and finds the right session in its top 5 almost always, but its own first pick was right only about 7 times in 10 on blind tests, against about 9 in 10 for an agent judging the cards. Pick the session that built or last worked on that area (a subline or project naming exactly this feature counts even with few files); choose a new session for an unrelated idea, and when the only owner breaks the health rule. Then act with `--to "<Name vX>"` or `--new`, and say in one line why.

## 3. Act

```bash
agent-dispatch "<issue>" --files ... --brief <file> --open          # or --to "<Name vX>" / --new, plus --open
```

- **Clear pick** (you agree with one session, or with a new one): run `--open` yourself, without asking the user. Routing the issue is what the user asked for, and it stays on this PC (a tmux message or a new local session), so it needs no extra OK.
- **Close call** (the cards leave two sessions equally likely, or the tool prints `close call`): ask the user which of the two, in one line each, unless the brief settles it.
- **New session**: Claude by default. Pass `--codex` only when the user asked for Codex.

What `--open` does:

| Decision | What happens | Success line |
| --- | --- | --- |
| message | brief saved under `~/.local/state/agent-dispatch/briefs/`, one line through `tmux-bridge message` points at it; tab reopened if the session had none | `[ok] <name> got the issue` |
| resume | `agent-spawn <kind> <its folder> --resume <id>`: brief at start, kickoff, Agent Files index, tab under yours | `[ok] ... tab open` |
| new | `agent-spawn <kind> <dir> --fresh` with the app's starter brief plus your brief | `[ok] ... tab open` |

Then tell the user in one line who got the issue, whether it was open, resumed or new, and where its tab is. If the decision was resume or new, agent-spawn's output names the new pane (`peer: claude-pane-N = %N`) and its kickoff log; check that log says `sent` within about a minute.

## 4. The rules it applies

- **Health:** 0 or 1 compaction and context up to about half is a good session; more context counts against it a little. 2 compactions, or context over 75%, only when it clearly owns the issue. More than 2 never: a new session gets a pointer to the old transcript instead.
- **Owner:** it built most of the project folder the issue is about, or last wrote a file the issue names, or it leads the next session clearly. An owner gets the issue even if a healthier session scores a little higher. Of two owners the healthy one wins, unless it fits much worse (under 70% of the other's fit).
- **Busy:** a session working right now gets the issue (it waits in its queue) when it owns it, or when no free session fits nearly as well (80% of its fit); otherwise the free one gets it.
- **Placement:** a new or resumed tab opens under your tab, found by tab name, never by column number.
- **Unrelated work** goes to a new session, even when an open one is idle (one chat per unit of work).

## 5. When something fails

| Line | Fix |
| --- | --- |
| `the user is typing in <name>'s input` | wait, or ask the user; never type over their draft |
| `shows a prompt or login screen` | that session waits on a question; tell the user, or `--to` another one |
| `[warn] ... tab` from agent-spawn | `agent-spawn retab <session>` |
| kickoff log `unconfirmed` on Codex | Codex is showing "hook needs review"; press Esc in that pane, then Enter to submit the kickoff. Only the user approves hooks |
| `cannot find the folder <name> ran in` | it starts a new session instead, with the pointer |
| a name is missing from the ranking | it has no pin or no stats yet (unnamed chats are not ranked); use `--to` with its name once it has one |

## Starters

A new session gets the starter brief of the app the issue is about: `assets/starters/apps.json` matches the issue's files, folder and words to an app, and `assets/starters/<app>.md` is its brief (map, build and test steps, rules, skills). To add an app, add its brief and one entry in `apps.json` (`paths`, `words`, `min_hits`). No match: the new session gets only your brief, so make it complete.

## Verify

```bash
python3 ~/agent-editor/tools/skills/agent-dispatch/scripts/test_dispatch.py     # last line: "N passed"
```

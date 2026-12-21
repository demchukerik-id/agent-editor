# agent-dispatch

Route an issue to the AI-agent session that knows that code, or start a new session that is prepared for it, and open it in an editor tab. For setups that run Claude Code and Codex chats in tmux, with pinned-buddy names and the Agent Files index.

## Use

Any agent (Claude or Codex) runs, when the user says "find me an agent for this" or "open a new session for this":

```bash
agent-dispatch "<issue in one line>" --files <abs path>,<abs path> --brief <brief file>
```

It prints the top 5 sessions (state, context, compactions, last activity, fit, why), a suggested decision, and an evidence card per candidate. The asking agent picks from the cards, then acts:

```bash
agent-dispatch "<issue>" --brief <file> --to "<Name vX>" --open     # message it if open, resume it if closed
agent-dispatch "<issue>" --brief <file> --new [--codex] --open       # new session with the app's starter brief
```

The skill `agent-dispatch` (in `~/agent-editor/tools/skills/agent-dispatch`) tells agents when and how, and how to write the brief (Objective / Context / Constraints / Done when / Report to).

## Rules

- Health: 0-1 compaction and context up to about half is good. 2 compactions or context over 75%: only for a session that clearly owns the issue and only when no healthy session also owns it. More than 2: never; a new session gets a pointer to its transcript.
- Busy: a working session gets the issue queued when it owns it, or when no free session fits nearly as well.
- Placement: new and resumed tabs open under the asking agent's tab (`AGENT_TAB_BELOW`, by tab name).
- An open session is messaged with one line pointing at the brief file; never typed into a prompt, a login screen or the user's draft.

## Parts

| Part | Where |
| --- | --- |
| Tool (source) | `bin/agent-dispatch`; installed copy `~/agent-editor/tools/skills/agent-dispatch/scripts/agent-dispatch`, on PATH via `~/.local/bin/agent-dispatch` |
| Skill | `skill/SKILL.md` -> `~/agent-editor/tools/skills/agent-dispatch/SKILL.md` |
| Starter briefs | `starters/apps.json` (which app an issue is about: paths, words) and `starters/<app>.md`; installed under `assets/starters/` |
| Resume path | `agent-spawn --resume <id>` in browser-claude-bridge; `agent-resume` uses it |
| Briefs written | `~/.local/state/agent-dispatch/briefs/` (14 days, 200 files) |

Add an app: write `starters/<app>.md` and one entry in `starters/apps.json`, then copy both to the installed `assets/starters/`.

## Tests

- `python3 tests/test_dispatch.py`: rules on made-up sessions (24 tests).
- `python3 tests/eval.py [eval-cases.json|holdout-cases.json|validate-cases.json]`: the tool's own decision on labelled real issues (real data, read-only).
- `tests/judge*-outputs.txt` / `judge*-picks.json`: the blind agent-judge runs (an agent picking from the evidence cards).

Results (2026-11-28): tool alone 21/30 on the two blind sets; agent judging the cards 26/30 (twice); right session in the top 5 in 20 of 22 blind reuse cases; ranking 0.38 s.

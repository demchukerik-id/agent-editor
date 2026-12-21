---
name: handoff
description: Write one handoff file from the current agent for a new agent that takes over part of its work, in fixed sections (What the project is, Current step, Done in this chat, Pay attention to, Key resources, Commands that worked, Next actions, Report to), then deliver it and wait for the new agent's ACK. Use when /create-claude or /create-codex runs with "extend" or "continue", when the user says "hand this off", "write a handoff", "give this part to a new agent", "let another agent continue", or when this session is near its context limit and the work must go on. Not for briefing an agent from several earlier sessions (use context-handoff), and not for starting a separate project (use project-run).
---

# Handoff

A new agent starts with nothing but its brief. This skill fixes what that brief holds, so the new agent can continue without asking the old one or redoing work. The file is written by the agent that did the work, from its own conversation, for one successor.

## 1. Write the file

Path: `<git root of cwd, else cwd>/handoffs/YYYY-MM-DD-<slug>.md`, slug naming the part handed over.

Rules, with the reason:
- Facts from this conversation only. The successor trusts the file, so a guess written as a fact becomes a bug.
- No secrets (passwords, tokens, API keys, personal data). Name where a key lives instead; handoff files are often committed or synced.
- Under ~150 lines, each fact once. The whole file lands in the new agent's first context.
- Absolute paths, exact IDs, versions and commands in backticks. The successor cannot ask what "the script" meant.
- Tag items with codes it can cite back: `S#` for steps done, `R#` for risks, `A#` for next actions.

Sections, in this order, all present (write `none` for an empty one):

| # | Section | What goes in it |
| ---: | --- | --- |
| 1 | What the project is | 2-4 lines: the goal, who it is for, where it lives, which part the new agent takes over. |
| 2 | Current step | The step in progress right now and its exact state (half-edited file, running job, test failing at X). |
| 3 | Done in this chat | `S#` items, finished and verified, with paths; mark each "do not redo". |
| 4 | Pay attention to | `R#` items: the user's rules and decisions, traps hit, things that look wrong but are intended. |
| 5 | Key resources | Files, repos, URLs, panes, accounts (names only) the work touches. |
| 6 | Commands that worked | Exact commands that built, tested or deployed it, with what success looked like. |
| 7 | Next actions | `A#` items in order, the first one specific enough to start without questions. |
| 8 | Report to | Who the new agent reports to and how: `tmux-bridge message <pane> "..."` to this agent or another one, or the user directly in its own chat; what to report (done, blocked) and when. |

## 2. Deliver it

Skip this step when `/create-claude` or `/create-codex` called the skill: their spawn delivers the file.

1. Spawn with the file as the brief, so it lands in the first context: `agent-spawn <claude|codex> --extend --context-file <absolute path>`. Trust only its `[ok]` line; repair a `[warn]` as the create-claude command describes.
2. Ask for an ACK: `tmux-bridge message <new pane> "Read <path>. Reply ACK with your first A#."`. An agent that got the file but never confirmed may be sitting at a prompt.
3. Wait for the ACK before telling the user it is handed off. On no ACK within ~5 minutes, report the handoff as unconfirmed, with the pane.

## Verify

Before delivering, check that the file has all 8 headings in order, no secret-shaped strings, and is under ~150 lines:

```bash
grep -n '^## ' <file>; wc -l <file>
```

## Example

```markdown
# Handoff: CSV export tests (2026-11-28)
## What the project is
Order export for the reporting tool in `~/work/reports`. The new agent owns the test suite; this agent keeps the exporter.
## Current step
`tests/test_export.py::test_empty_day` fails: expects a header row, gets an empty file.
## Done in this chat
- S1 Exporter writes UTF-8 with BOM (`src/export.py`), verified with `pytest -k bom`. Do not redo.
## Pay attention to
- R1 The user wants dates as `YYYY-MM-DD`, never locale format.
## Key resources
- `~/work/reports/src/export.py`, `~/work/reports/tests/`
## Commands that worked
- `pytest -q tests/` (28 passed, 1 failed before S1's fix)
## Next actions
- A1 Make `test_empty_day` pass by writing the header for zero rows.
## Report to
The agent in pane `<pane>`: `tmux-bridge message <pane> "A1 done: <result>"` after each A#; blocked ones too.
```

For several earlier sessions merged into one brief, use the `context-handoff` skill instead.

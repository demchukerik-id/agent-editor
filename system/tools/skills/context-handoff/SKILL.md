---
name: context-handoff
description: Give a new agent the working context of earlier agent sessions (on this PC or on MMH-012), so it can continue their work and look details up later. Summarize each session where its transcript lives, send only the summaries, merge them into one CONTEXT.md without repeats, then spawn the new agent with it. Use when Erik says "read the context of those agents and create a new agent", "the new agent should know what X, Y, Z did", "continue the work of <sessions>", or asks to brief an agent from several past chats.
---

# context-handoff

Proven 2026-10-04 on LAST_FETCH (9 agents, one PC) and mmh-work (4 sessions on MMH-012 + 1 at home).
Raw transcripts are 10-40 MB each. No agent can load them, so the new agent gets a short merged briefing
and looks details up in the raw transcript only when it needs one.

## 1. Find the sessions
- This PC: transcripts are `~/.claude/projects/<project-dir>/<session-id>.jsonl`. Find them by name with python
  (directory names start with `-`, so grep/ls globs break): read each file's `customTitle` records and first/last `timestamp`.
- MMH-012: `remote-bridge list mmh` shows its panes. Its agent in pane `%12` can find transcripts there by session name.
- Include earlier sessions the current ones were resumed or continued from. Skip sessions that became a separate project.
- Show Erik the list (name, id, PC, dates, size) before summarizing.

## 2. Summarize where the transcript lives
Never move raw transcripts between PCs. They hold company and personal data.
- This PC: one subagent per transcript, in parallel. It streams the JSONL with python and reads only `user` messages and
  assistant `text` parts (tool calls only to see which systems were used).
- MMH-012: send the same instructions to pane `%12` with `remote-bridge send mmh:%12 -`. Reading transcripts there needs
  Erik's approval typed in that tab (MMH-012's safety check). Tell Erik, give him the exact text to paste, and wait.
  Never try to get around that check (no passcodes, no relayed approvals, no auto-run scripts).
  There is no passkey for the bridge: the listener trusts the sender's Tailscale login (see shared memory
  `bridge-self-healing.md`, "Cross-PC trust"). Agents need nothing beyond the `remote-bridge` commands.

Every summary uses exactly these sections, under ~120 lines, each fact once, no secrets
(no passwords, tokens, API keys, customer personal data). File name `<YYYY-MM-DD>-<session name>.md`:
```
# <session name> (<session id>, <first date> to <last date>)
## Goal        what Erik asked this session to do, 2-4 lines
## Done        finished and verified work, with file paths and system names
## Decisions   Erik's decisions and rules (these matter most)
## Open        unfinished work and the exact next step
## Systems     tools, accounts (names only), files, sheets, URLs
## Look up     5-10 search terms that find details in the raw transcript, each with what it finds
```

## 3. Bring the summaries here
- From MMH-012: it runs `remote-bridge share <files>`, then here `remote-bridge get mmh:<name> <dir>` (list with `remote-bridge files mmh`).
  Fallback: Taildrop (`tailscale.exe file cp <files> desktop-fpco25a:`). Windows saves Taildrop files straight to `Downloads`; move them.
- Put everything where the project already lives, e.g. `claude code/mmh-projects/<project>/`:
  `CONTEXT.md` at the top, the summaries in `sessions/`. Leave nothing behind in Downloads or temp folders.

## 4. Merge into CONTEXT.md
Read every summary, then write one file. State each fact once. When sessions disagree, the newest status wins,
and finished items move to "Done (do not redo)". Sections, in this order:
1. What this work is (2-4 lines: whose work, which PC, where the files are)
2. Rules Erik set (numbered, merged from every Decisions section)
3. Open work, grouped by who it waits on (Erik, a colleague, an agent) plus dated deadlines
4. Done (do not redo)
5. Key systems (IDs that come up again; point to summaries for the rest)
6. Sessions table: summary file, session id, PC, dates, focus
7. Getting more detail: raw transcript path for this PC; for MMH-012, ask pane `%12` over the bridge with the session id and a Look up term

## 5. Spawn and brief the new agent
```bash
agent-spawn claude "<project dir>" --fresh --no-kickoff --context-file "<project dir>/CONTEXT.md"
```
- `--no-kickoff`: the CONTEXT.md brief arrives at session start, but the agent must not start on the open work
  by itself. Its first task comes from you, below.
- The spawn's last line must be `[ok] <editor> tab open in the window with <your tab>` (`Agent Editor` here, `VS Code` on mmh-012). On `[warn]`, repair as in
  `create-claude` (`agent-spawn retab <session>`). Then name it `<pane>cld-<what it continues>` with `agent-rename`.
- Send the first task. Wait at most 2 minutes for `agent-spawn composer <pane>` to print `empty`
  (`for i in $(seq 60); do [ "$(agent-spawn composer <pane>)" = empty ] && break; sleep 2; done`). `none` (a trust
  or approval prompt) or `draft` after that: stop and show Erik the capture, do not type.
- Type the task with `tmux send-keys -t <pane> -l "..."`, then `tmux send-keys -t <pane> Enter` as a separate call.
  The task: read CONTEXT.md, reply `ACK CONTEXT.md`, give Erik a short list of what is most urgent (deadlines first),
  and change nothing (no messages, sheet edits, deploys, pods) until Erik says so.
- Check it left the input: `agent-spawn composer <pane>` must not print `draft` with your text. If your exact text is
  still there, send Enter only (Codex while busy: Tab, which queues it). Never type the task again.
- Wait at most 5 minutes for the ACK. Report the agent as briefed only after it; on timeout report it as unconfirmed.

## 6. Report to Erik
Where the files are, the agent's name and pane, gaps the summarizers flagged (unreadable screenshots, unknown send status,
possibly stale items), and the nearest deadlines.

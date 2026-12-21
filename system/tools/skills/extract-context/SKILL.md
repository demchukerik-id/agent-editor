---
name: extract-context
description: Read another agent's full session transcript, Codex or Claude Code, and report what Erik said, what the agent replied, and every step it took. Use when Erik says "extract context from pane X", "get context from codex <name>", "what did claude-pane-2 do", "catch up on what the other agent did", or when taking over work another agent started.
---

# extract-context

Erik runs several agents side by side. This pulls one agent's whole
conversation into a readable file so you can answer for it without asking him
to repeat anything.

**Which agent did X?** ("who designed this panel", "which agent built that") Run this first, before
changelogs, git or transcript searches, which hold no names for uncommitted work:

```
agent-files who <file>      # agents that wrote it, newest first: name, subline, first message, resume command
agent-files who <words>     # chats where Erik wrote these words ("I like bracket"), best match first
```

Then read the top hit's chat with `--session <id>` below to confirm.

```
python3 ~/.claude/skills/extract-context/scripts/extract-context.py --agent codex-pane-4
```

Prints the output path and a count: `16 messages, 15 tool calls, 27 KB (source 34.4 MB)`.
Then Read that file. It is already stripped of image data and safe to read.

## Which agent

| Erik says | Command |
|---|---|
| "pane 4", "%4" | `--pane %4` |
| "codex-pane-4", "claude-pane-2" | `--agent codex-pane-4` |
| a session id or a path | `--session 01a0a846` or `--session /full/path.jsonl` |
| "the other claude", no name | `--claude` (newest Claude session in this cwd) |
| "the codex agent", no name | `--codex` |
| not sure which exists | `--list` first, then pick |

`--list` prints kind, last activity, size, id, cwd and path for every session
in the current directory. Add `--any-cwd` to see sessions from other projects.

## Options

| Flag | Effect |
|---|---|
| `--last N` | only the last N messages, for a quick catch-up |
| `--no-tools` | messages only, no commands or outputs |
| `--full` | do not truncate tool output (default caps each at 1200 chars) |
| `--out FILE` | write somewhere specific (default: your scratchpad, path printed) |
| `--any-cwd` | do not filter by working directory |

Start with `--last 20 --no-tools` when Erik just wants the gist. Use the full
run when you are taking over the work and need the commands.

## What you get

Markdown with a header naming the source file, the cwd and the last activity,
then the conversation in order: `### HH:MM:SS USER`, `### HH:MM:SS ASSISTANT`,
`#### HH:MM:SS TOOL <name>` with the command, `OUTPUT:` blocks, and short
`_thinking:_` lines where the agent reasoned.

## Why not just read the .jsonl

A Codex log is routinely 30 MB where 99.6 percent is base64 image data from
`view_image` calls. Reading it directly destroys a context window and tells
you nothing. The script strips those blobs first, which took one real session
from 34 MB to 27 KB. Never `cat` or `Read` a raw session log.

## Gotchas already handled

- **Times are stored in UTC.** The script converts to local. A session Erik
  worked at 20:33 is written as 03:33 in the file. Report local times or he
  will think it is the wrong session.
- **Codex tool calls are JavaScript wrappers.** The real shell command sits
  inside `tools.exec_command({cmd:"..."})`. The script pulls it out; several
  commands in one call are separated by `---`.
- **Picking the session by newest file is wrong** when two agents run at once.
  The script filters by working directory first, and resolves a bare pane id
  like `%4` to its tmux session name to learn whether it is codex or claude.
- **Claude and Codex store transcripts differently.** Codex in
  `~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl`, Claude in
  `~/.claude/projects/<dir-key>/<session-id>.jsonl`. One command covers both.
- **Claude sidechains are subagent transcripts** and are skipped, otherwise
  the main conversation gets interleaved with unrelated work.

## Reporting back to Erik

Say what he asked, what the agent answered, what it actually did, what files
exist on disk as a result, and what it is waiting on. Verify the files: an
agent can describe work it did not finish. Do not paste the transcript.

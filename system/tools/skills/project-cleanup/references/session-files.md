# What a Claude Code or Codex session leaves on this PC

`scripts/session_files.py` finds all of these. Use this list to check it, or to clean by hand.

| File | Agent | What it is |
| --- | --- | --- |
| `~/.claude/projects/<dir>/<id>.jsonl` and `<id>/` | Claude | transcript, subagent transcripts |
| `~/.codex/sessions/YYYY/MM/DD/rollout-*<id>.jsonl` | Codex | transcript |
| `~/.claude/session-env/<id>` | Claude | session environment |
| `~/.claude/file-history/<id>` | Claude | edit history for undo |
| `~/.claude/tasks/session-<id8>`, `teams/session-<id8>` | Claude | task and team state |
| `~/.claude/chats-by-name/*/*<id8>.jsonl` | both | named links to the transcript |
| `~/.cache/agent-files/<id>.json`, `stats/<id>.json` | both | Agent Files and Sessions panel cache |
| `~/.local/state/pinned-buddy/<id>.json` | both | the pin |
| `~/.claude/agent-peers/%N.json` | both | pane wiring (by pane id, not session id) |
| `~/.claude.json` `projects["<folder>"]` | Claude | trust for the test folder |
| `~/.codex/config.toml` `[projects."<folder>"]` | Codex | trust for the test folder |

A session that never got a message has no transcript, so only its pane wiring and trust entry remain. `<id8>` is the first 8 characters of the session id.

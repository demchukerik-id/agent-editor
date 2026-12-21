# Changelog

## 0.1.0 (2026-10-31)

- `/detonate-session` and the `detonate-session` command (`plan`, `go`, `go --all`, `sweep`): remove a Claude Code session's transcripts, subagent transcripts, session data, MCP logs, pin, index entries and prompt history, and close its tmux tab. With `--all`, also delete the files and folders it created, revert its edits from Claude Code's file-history backups, and remove its memory notes.
- Files Claude Code and hooks write while the session exits are found after it exits.
- A file counts as created only when it was born close to the session's own write to it; files it read, edited or named earlier, and calls that were rejected or blocked, never count.
- Works without pinned-buddy's `agent-files` (Write and Edit tools only) and without `agent-close` (closes the tmux window instead of the VS Code tab).
- `tests/e2e.sh [--all]`: an end-to-end test with a throwaway session.

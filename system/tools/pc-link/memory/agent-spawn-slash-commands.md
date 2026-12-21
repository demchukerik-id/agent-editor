---
name: agent-spawn-slash-commands
description: /create-claude and /create-codex spawn an agent as an editor tab (Agent Editor; VS Code on mmh-012) named after its tmux pane, and wire both agents' pane ids automatically.
metadata:
  type: project
---

`/create-claude [dir]` and `/create-codex [dir]` call `agent-spawn`
(browser-claude-bridge/scripts, symlinked to ~/.local/bin by install.sh).

Default placement (changed 2026-09-13): detached tmux session plus a terminal
tab in the running editor window, opened as an editor tab. `--tab` gives a
Windows Terminal tab, `--window`/`--here` the old in-session tmux window (it
hides the caller's conversation), `--no-tab` nothing attached — use `--no-tab`
when an agent or script spawns an agent.

The tab comes from the local agent-tabs extension, which polls
`C:\Users\demch\.claude\agent-tabs\` for request files. Source:
`~/agent-editor/tools/bridge/windows/agent-tabs/` (edit only there). Agent Editor has it
built in (`...\AgentEditor\resources\app\extensions\local.agent-tabs\`, updated by an
app rebuild); mmh-012 VS Code has a copy in
`%USERPROFILE%\.vscode\extensions\local.agent-tabs-0.0.1\`. Then reload the editor window.

Sessions are named after their pane: `%6` -> `claude-pane-6` (session, window,
tmux-bridge label and tab title all match). Erik's main session is
`claude-pane-0`.

Spawner and child learn each other instantly: the spawn output prints
`peer: claude-pane-6 = %6  (you are %0)`, and the child's SessionStart hook
`~/.claude/hooks/agent-peer-intro.sh` reads `~/.claude/agent-peers/<pane>.json`
and states its own pane, its label, and the spawner's pane.

`/create-claude extend` (bare word) makes the spawning agent write a zamena-style
handoff to `<git root>/handoffs/YYYY-MM-DD-<slug>.md` and pass it with
`--context-file`, so the new agent starts with the whole handoff in context.
`/create-claude fresh` spawns a separate-project agent told NOT to adopt the
spawner's work. Any other text is passed through as the brief verbatim.
First-source is already injected for both agents by load-communication.sh.

Reopen a PAST conversation the same way with `agent-resume`:
`agent-resume claude "mmh"` (title match, no picker), `--last`, `--list`, or a
bare call for the picker; `agent-resume codex "<id|name>"`, `--last`, or bare.

Full writeup: `~/agent-editor/tools/bridge/windows/agent-tabs/README.md`.
Related: [[mmh-it-projects]].

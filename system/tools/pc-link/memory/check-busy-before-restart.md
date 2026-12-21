---
name: check-busy-before-restart
description: restart the editor only through editor-restart, which asks every working agent first and tells them to continue afterwards; --sessions also restarts every agent chat and resumes it in its tab
metadata:
  type: feedback
---

Restart Agent Editor only through `editor-restart "<reason>"`. Never close it, Reload Window or run `package.py --restart` straight away.
The command asks every WORKING agent first (agents-busy). It restarts only when they all answer ok, and afterwards it tells them the editor is back, so they continue anything the restart cut into.
For an install, ask first with `editor-restart "<reason>" --ask-only`, then run `package.py --restart`.

**Why:** Erik, 2026-11-28: an install that restarts the editor interrupts agents, and he accepts installing later. Erik, 2026-12-06: before any restart the agent must ask the running agents whether it is a good time. The restart happens only when they confirm, and every agent continues after it. The communication must stay efficient.

**How to apply:**
- Run it in the background. It exits 0 when restarted (or all agreed with --ask-only), 2 when someone said wait or did not answer within 10 min. On 2: tell Erik who holds it and why, and retry later.
- When you get a `[editor-restart <id>]` question: answer with ONE command, no chat reply. Use `editor-restart ok <id>` when you are not using the editor right now. Use `editor-restart wait <id> "<why, how long>"` when you are (a throwaway, CDP, a drag, a recording, a test on screen). After a wait, run the ok command yourself once you are ready.
- When you get `[editor-restart <id>] Agent Editor is back`: continue what the restart interrupted. Otherwise nothing to do (reply `VOICE: -`).
- Idle agents are not asked, because a restart cannot cut into their work. Add `--all` to ask them too; a silent idle agent counts as ok after a minute.
- Still quick restarts with no OK from Erik ([[restart-without-asking]]); only when Erik has been idle 30 s ([[no-focus-stealing]]).
- Erik wants the editor AND the agent sessions restarted, everything back as it was (2026-12-13): `editor-restart "<reason>" --sessions` (run in the background). It asks every agent (idle too: background shells and monitors stop), saves the setup, then a runner outside tmux closes the editor, ends the agent sessions, reopens the editor and resumes each chat (`claude --resume` / `codex resume`) in the same tab, column and work group. A chat in a plain editor tab (no tmux) comes back in its own tmux session `claude-chat-<id>`. Pins survive (keyed by chat id). Your own chat restarts too and gets a message when it is back; then check `~/.local/state/editor-restart/<id>.log` and report. Other tmux sessions (servers) keep running.
- When Erik asks "which agents are running / busy / working", answer from `~/.claude/scripts/agents-busy`.

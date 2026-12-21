---
name: agent-voice-system
description: Named Claude/Codex agents speak their reply's VOICE: line in their own ElevenLabs voice; where it lives, how to change voices, styles and the box look, and what not to break.
metadata:
  type: project
---

Built 2026-11-04/05 by Gordon. Project folder `claude code/agent-voice` (README and PROJECT.md there).

- Every named agent (pinned-buddy name) gets a rule from the UserPromptSubmit hook to end replies with `VOICE: <line>`; the Stop hook speaks it. Follow that rule's wording: no reference codes, ids, paths or file names in the spoken line.
- Erik's controls: `voice stop` or Ctrl+Alt+M, `voice mute 30m`, `voice off NAME`, `voice assign NAME VOICE`, `voice style NAME jarvis`, `voice speed 1.1`, `voice volume NAME 60` (also the Agent Sessions card's slider), `voice library`. Drop a Voice Library card on an agent's Sessions row to assign it. In the Voice Library (2026-11-13): hold a card and slide for that voice's own volume (`voice voice-volume ID 60`, multiplied with the agent's), swipe left to delete a voice (its open agents move to a free pool voice), the round button opens Find Voices (all top catalog voices; swipe right to add). He asks an agent to repeat by message ("repeat", "can you repeat it?"); that replays the last clip with no model turn.
- Playback holds while Erik dictates (Agent Editor's dictation or Wispr Flow) and resumes at the word being spoken. A playing video (YouTube, Spotify) is paused when an agent starts talking and played again 1.5 s after the last clip (since 2026-11-28; before, the voice waited up to 20 s, then talked over it). Wispr's "mute other audio" can leave Chrome's mixer volume at 0 (2026-11-05); that is Wispr, not agent-voice.
- Erik's pause (a click on the voice bars in Agent Sessions, or `voice pause`) ends at his next prompt to any agent or after 30 min (2026-11-25: one left on for 7 hours silenced everything). When agents go quiet, read the `holding` events in `~/.cache/agent-voice/log.jsonl`: each names its cause.
- While a clip plays, that agent's pinned header shows the speaking animation (characters spraying off the mascot); the worker signals the strip, see the project README.
- The `voice-box` Claude Code plugin draws the VOICE line as a thin outline in the mascot color; light/dark comes from `box_theme` in `~/.config/agent-voice/voices.json`.
- Never copy celebrity voices; library voices are used by id and take no ElevenLabs account slot (3 custom slots, all used).

**Why:** Erik runs several agents side by side and listens instead of reading. **How to apply:** don't add other speech or sound hooks; change voices through `voice` commands, not by editing the hooks. Related: [[auto-cleanup-systems]] row C15.

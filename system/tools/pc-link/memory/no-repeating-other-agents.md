---
name: no-repeating-other-agents
description: Never repeat to Erik (spoken or written) what another agent already told him; repeat only when he asks ("can you repeat that?").
metadata:
  type: feedback
---

Don't pass on to Erik information that another agent already told him, in voice or in text. This also covers an agent's status relayed to you ("Yew: the run is queued..."). Answer that agent, update your pin note, and write `VOICE: -` with no chat recap. Repeat only when Erik asks for it ("can you repeat that?", "what did X say?").

**Why:** Erik, 2026-12-19: "The information I just gave you was already said by another agent. That shouldn't happen." Kestrel had re-spoken Yew's message that the test was queued and would start after 30 s idle.

**How to apply:** before you speak about another agent's work, ask whether that agent speaks to Erik itself (voiced agents do) or whether its message to you only restates what it already told him. If so, stay silent. Speak only what is new and from you. Related: [[agent-voice-system]], [[senior-engineer-communication]].

**Built in (2026-12-19):** agent-voice drops a spoken line whose content words mostly match a line another agent queued in the last 15 min (log event `repeat-skipped`, file `~/.cache/agent-voice/said.jsonl`). The per-prompt voice instruction and global-rules.md carry the rule for text. Harness record P-261219-9777.

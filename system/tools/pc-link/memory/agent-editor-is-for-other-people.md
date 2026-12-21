---
name: agent-editor-is-for-other-people
description: Agent Editor and the tools built for it (agent-trio, trio-watch, pins, sidebar) are meant for other users too, so product text and code must not be specific to Erik or his PC.
metadata:
  type: project
---

Erik, 2026-11-13: "Ultimately, we're building this Agent Editor system for other people, so while we build it, I want it to be more generalized. People shouldn't encounter information that's specific to me." His example: a builder brief said "The planner reports to Erik" and should say "the user".

**Why:** the system is a product in the making, not only his own setup.

**How to apply:** in anything that ships with Agent Editor or its tools (prompts, briefs, skills, command output, status names, comments, specs): say "the user", no personal names, no hard-coded home or Desktop paths (derive from the script's location or a config value), no dependence on his private hooks (the VOICE line, his memory files). His own rules files and memory stay personal. Also asked the same day: consolidate and shorten text, keep code organized and efficient. The three build plans of agent-trio were merged into one `SPEC.md` for that reason. See [[fable-autonomy]].

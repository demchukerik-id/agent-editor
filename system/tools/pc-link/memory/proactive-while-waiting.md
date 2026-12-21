---
name: proactive-while-waiting
description: Erik does not want a team that only waits - while something blocks the main path, start every piece of work that does not depend on it
metadata:
  type: feedback
---

On 2026-11-14, about 22:55, Erik said to the lead of the browser build (Guts v1, Fable): "right now we are fully waiting. I want to be more proactive where it's applicable." At that moment one builder was queued behind another project's long compile, a second builder had no task, and the lead was only checking in.

**Why:** his time is the scarce thing; an idle agent and an idle hour both cost him.

**How to apply:** when the main path is blocked (a build queue, a measurement, a question to him), list right away what does not depend on it and hand it out: tests and scripts for the step that comes next, docs and the skill, read-only research and inventories, review of what is already written. Ask whoever holds a shared resource whether a short job can go first. Say what is running in parallel in the status, not only what is waiting. This is not a licence to start heavy builds side by side: see the heavy-run rule in the global rules. (The reading "a blocked team should be given parallel work" is the lead's interpretation of one sentence.)

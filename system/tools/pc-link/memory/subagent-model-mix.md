---
name: subagent-model-mix
description: How to split work across subagents: Fable 5.2 (medium effort) for ideas, design, checking and bug-finding; Sonnet 5.5 for research; the main agent builds
metadata:
  type: feedback
---

Erik's split for subagents (updated 2026-12-20):
- **Fable 5.2, effort medium:** anything complex, that needs more ideas, design, or more checking: reviews, bug hunts, plan critique.
- **Sonnet 5.5:** research (reading code and docs, finding facts, measuring).
- **The main agent (you):** does the building work itself.
- Fable is limited: 1-2 Fable agents at a time, not a swarm (2026-12-16: "1 or 2 max").

**Why:** 2026-12-16 Dune spawned 3 Fable researchers at once and Erik corrected it; 2026-12-20 he spelled out the split: "complex, more ideas or more checking = Fable 5.2 on Medium; research = Sonnet 5.5; and you do the work."

**How to apply:** set `model` and `effort` explicitly on every Agent call: fable + effort medium for reviewers/critics/planners, sonnet for researchers; build yourself rather than handing implementation to subagents. Related: [[fable-autonomy]].

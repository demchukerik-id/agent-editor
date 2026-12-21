---
name: pin-note-when-waiting
description: When Erik must act (a push, an OK, a click), put it in a pinned-buddy note with status "waiting on you", and update that same note as the work moves on.
metadata:
  type: feedback
---

Erik, 2026-11-28, on a pinned-buddy note that read "Tern build blocked: the license fix is committed but not pushed. Say "push" in this tab." with status "waiting on you": "I like this ... keep a good job this was useful".

**Why:** he often misses chat text, and spoken lines are easy to miss. A note in the box beside the pin stays visible until he acts.

**How to apply:** whenever the work waits on Erik, set a pin note (`mcp__pinned-buddy__pin` with `note`, `note_id`, `note_status: "waiting on you"`). Say in one line what is blocked and the exact thing he must type or do, and where. Reuse the same `note_id` to move it to the next status ("building", "done") once he acts. Related: [[report-percent-done]], [[senior-engineer-communication]].

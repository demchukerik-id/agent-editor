---
name: record-motion-before-done
description: Any animation or transition gets a motion-check recording (frames + hitch/pop report) before it is called done.
metadata:
  type: feedback
---

When building or fixing an animation, transition or drag interaction, record it with the `motion-check` skill (~/agent-editor/tools/skills/motion-check) and fix what the report shows (hitches, pops, layout shifts) before reporting it done.

**Why:** 2026-11-22 Erik saw the canvas lift-off transition and said it still looked unpolished; screenshots miss motion. He asked for a system where an agent records the screen while doing the action and finds and fixes the rough spots itself, fast to read.

**How to apply:** after each change, re-record, compare report.txt with the previous run, look at sheet.png (pops in red). Done when hitches and pops are 0 or explained. Related: [[review-loop-before-done]].

---
name: recording-to-feature-owner
description: when Erik records or shows a bug and asks to hand it off, send the raw recording straight to the agent that built that feature (the one he names, else the last builder); don't analyze it yourself first or spawn a new session
metadata:
  type: feedback
---

Erik, 2026-12-01 (Violet recorded his silent demo of a drag-animation bug, analyzed the video herself, then started a new fixer session): "I actually wanted you to use a session that previously worked on this feature, because it will identify the issue more easily by looking at it. It would have been more efficient if you had just given it to him, the one who worked on the system previously, Finch, to watch the video, instead of you watching the video."

**Why:** the agent that built the feature knows the intended behaviour and the code, so it reads the video faster and better. A middleman's analysis costs time, and a new session has to relearn everything.

**How to apply:**
- Recording or screenshot of a bug plus "send it to the agent responsible": first find who built that feature. Use the agent Erik names. Otherwise take the agent whose subline or project covers that feature, checked on the board or with agent-dispatch's cards.
- Send that agent the recording path and Erik's words right away, and let it watch and diagnose. Add your own frame notes only if they are already made, and only as a pointer.
- Open or resume that owner; a new session only when no owner exists or the owner is unhealthy (see agent-dispatch health rules).
- If unsure which of two owners, ask Erik in one line before spawning anything. Related: [[efficient-debugging]], [[fable-autonomy]].

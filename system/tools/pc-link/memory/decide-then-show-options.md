---
name: decide-then-show-options
description: Don't ask Erik to choose between implementation options; decide, build, then show a visual HTML page of the options, the pick and why
metadata:
  type: feedback
---

Make the decision yourself instead of asking Erik which option he meant or wants. If the alternatives really differ and he may want to weigh in, build an HTML page that shows them visually (screenshots, or something custom-coded to make the point clear): the options there were, the one you chose, and why. Trial practice from 2026-11-28. If it works, Erik may roll it out to every session.

**Why:** Erik said it is hard for him to get into the context an agent already has. A question costs him more than it costs the agent, while a visual page makes the context easy to take in (2026-11-28, Quill session, after two clarifying questions about the editor's drag-and-drop lines).

**How to apply:** follow the `review-page` skill (~/agent-editor/tools/skills/review-page): research it, pick the option, and build or ship it (within the install rules). Then publish a local HTML page (not an artifact, see [[no-artifact-publishing]]) that shows the options side by side with the chosen one marked and a one-line reason each, and give him the clickable path. Still ask before anything hard to undo or outward-facing (see [[fable-autonomy]]).

---
name: maker-badge-on-html
description: Every HTML page or mockup an agent makes shows a small maker badge (mascot + agent name + version + what it is) on the page and on each section that agent made.
metadata:
  type: feedback
---

Erik, 2026-11-29, on the shared redesign mockup and Quill's sidebar-drop page: "I don't know who made it or which agent made it. Can you make sure it's easy for me to see whose section this is, and which agent actually made it?"

**Why:** several agents now build parts of the same pages. Erik wants to give feedback to the right agent without asking who built what.

Erik, 2026-11-29 (later): "Within the HTML files we built, there should always be a section showing who built it and when ... That should be the first thing on top of the HTML."

**How to apply:** the first thing at the top of every HTML page an agent builds is a "made by" line: the page's name, each agent that built it (name, version, what part, which days), and when it was last updated (`document.lastModified` works for local files). Then, on any HTML page or mockup you build, and on each section you add to a shared page, put a small, quiet badge in a corner: your mascot (a tiny pixel sprite), "Name vX.Y", and a few words on what the part is ("· browser page"), with a hover title saying it was made by that agent. When you add to another agent's page and it has none, label its parts for it too (check with `agent-files who <file>`). Keep it out of the way of the controls.

Erik, 2026-11-29 (later, on the sidebar workbench): the made-by line was "hard to understand", the corner badge "easier but not descriptive", and its mascot "just a circle, not the agent's mascot". He wants to click an agent and see highlighted what it worked on, so he can tell which agent changed what when several work on one page. So: draw each agent's real mascot (agent-files `sessions/mascots.json`, key "<mascot> <color>" from that day's sessions file), make each agent a clickable chip in the made-by line, and on click dim the page and outline that agent's parts with a label. Working example: the sidebar workbench's `maker.js` (agent-editor/redesign/sidebar). Related: [[agent-naming]], [[decide-then-show-options]].

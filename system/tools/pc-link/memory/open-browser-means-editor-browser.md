---
name: open-browser-means-editor-browser
description: When Erik says "open a browser", run editor-browser: the Agent Editor browser window over the agents, not Chrome.
metadata:
  type: feedback
---

When Erik says "open a browser" (or "open the browser"), run `editor-browser`. It opens Agent Editor's "Open Browser Window Over the Agents" window (command `agentEditor.browser.openTile`) in the editor window that shows your terminal. Do not open Chrome or another app.

**Why:** Erik, 2026-12-19, with a screenshot: "whenever I say open a browser within the Agent Editor, I want you to open this browser ... the button called Open Browser Window over the agents."

**How to apply:** `editor-browser` goes through the Agent Recorder request queue, like [[open-files-inside-editor]]'s `editor-open`. If it says the editor could not open it, the browser setting may not be our own browser (the button needs it). Say so; don't fall back to Chrome.

Erik, 2026-12-20, after `agent-browser open <url> --show` put a page in a narrow editor column between the agents: "I never want a browser to be opened like this. This is way too inconvenient for me, so never that."

**How to apply:** a page Erik should see goes in the browser window that floats over the agents, never in an editor column. Since 2026-12-20 `agent-browser open <url> --show` and `agent-browser show <tab>` open it there as a tab.

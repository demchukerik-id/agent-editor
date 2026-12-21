---
name: helper-agents-visible-under-me
description: When work goes to Codex or another agent, spawn it as a visible editor tab under your own tab (AGENT_TAB_BELOW), not a hidden API call or background session; verify the layout with a window capture.
metadata:
  type: feedback
---

When a task uses Codex (or another agent), open it as a real session the user can watch, in a tab directly under yours: `AGENT_TAB_BELOW=<your pane label> agent-spawn codex <dir> "<brief>"`. The brief says who reports to the user (usually you) and how it reports back (`tmux-bridge message <your pane>`).

**Why:** 2026-11-29 Erik assumed the mascot images were made in a Codex session and could not see it; they were a hidden API script. He wants helper agents visible next to the agent that spawned them, using the agent-organizing tools.

**How to apply:**
- After the spawn, check the agent-tabs log for `below done`. On 2026-11-29 it logged `below abort: not in claude-pane-N's group` and a toast "could not reach claude-pane-N", because pinned-buddy had retitled the parent tab to "<name> vN". Working fallback: queue `move <tab> left` (joins the parent's group), then `move <tab> below`.
- Verify by capturing the editor window without focusing it (PrintWindow on the AgentEditor process), never a full-screen grab, because the browser may be in front. See [[no-focus-stealing]].
- Outline the team: `agent-project main <project> --color <c>` (crown ♛ only on Erik's word; he gave it 2026-11-29), then `agent-project add <helper pane>` and `agent-project lines on`. The editor draws one colored line around both tabs. Erik confirmed Echo + Marlow stacked, crowned and outlined is the way he wants it.
- One agent per window: never leave two agents as tabs in one group (Erik, 2026-11-29). When an agent finishes a reply, its tab should come to the front of its group.
- A direct API script is fine for bulk work, but say so plainly; don't let the user think an agent ran it.

---
name: efficient-debugging
description: Erik wants every task done in the fewest rounds at full quality; rules for debugging real systems (sites, Google, remote APIs) learned from the agent-logins build
metadata:
  type: feedback
---

Erik, 2026-11-30 (agent-logins, Violet v1.0): "we should be more efficient in how much time it takes you to complete the task with producing quality of the completion on super high level ... make sure this is dialed in inside the memory so this issue doesn't happen."

**Why:** Violet spent about 20 rounds getting a Google sign-in and gcloud consent working. About 6 rounds (12 min) went to stacking theories about an "ignored" Allow click; the click had worked, Google just took seconds to process it, and the tool's re-click cancelled it. About 5 rounds went to account details that one check up front would have caught (blocked Workspace, an address that did not exist, a Gmail dot).

**How to apply:**
- After an action on a real system, wait for and read its result before acting again. A "nothing happened" may be slow, not failed; a second action can cancel the first. Poll for the change (10-15 s for web forms) before retrying.
- Blocked by an outside system: at most two theories, each tested by one run. Then ask the user for the one manual step, or change approach. Don't keep guessing.
- Validate inputs before the first real run: the account exists, right domain, required fields, the service is enabled for that account.
- Build state capture into the tool from the start: on every stop it reports where it is and what the page or system says. No separate inspection scripts per failure.
- Batch fixes: fix everything one real run revealed, then run again. Related: [[review-loop-before-done]], [[fable-autonomy]].

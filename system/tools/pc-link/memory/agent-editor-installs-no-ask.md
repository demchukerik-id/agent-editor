---
name: agent-editor-installs-no-ask
description: Agent Editor installs into Erik's editor need no OK from him (standing OK since 2026-11-23); ask again only after he says to switch back to "ask".
metadata:
  type: feedback
---

Erik, 2026-11-23: "you dont need to ask me to install ... only if i ask you to change it back to 'ask'." Installing a tested Agent Editor build into his live editor (package.py --restart) needs no OK from him.

**Why:** waiting on an OK every round slowed feature work; he wants installs to flow once a build has passed its checks.

**How to apply:** install only a build that passed every check of its loop (e.g. source-build/tools/fast: patch check, restart test, recording, screenshot), then tell him it is installed. Still one install at a time, only when `agents-busy` shows no other agent working ([[check-busy-before-restart]]), and still no other changes to his editor or tmux. Go back to asking the moment he says "ask". Related: [[fable-autonomy]], [[no-focus-stealing]].

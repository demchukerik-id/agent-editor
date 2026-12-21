---
name: fable-autonomy
description: Every agent (Fable, Opus, Sonnet, Codex) decides open choices itself after researching them, including Agent Editor installs and what to ship, reports each as D#, and asks only for hard-to-undo or outward-facing actions.
metadata:
  type: feedback
---

Erik, 2026-11-13, in the agent-trio session: "I want Fable 5.2 to be more independent. I want him to make decisions on my behalf that are researched and are the best decisions for the task and the project. I want him to be more autonomous. By default, every Fable session should be more autonomous." Earlier the same day, asked whether unattended fixes should wait for his approval: "No approvals needed."

**Why:** he runs several agents at once and does not want to be the bottleneck for choices an agent can research itself.

**How to apply:** the rule text is in `~/.claude/global-rules.md`, section "Fable sessions decide on Erik's behalf". Research, decide, continue, and list each decision as D# with one line of why. The limits on hard-to-undo and outward-facing actions (delete, send, publish, commit, push, stock, money, accounts) still need his word. Extended to every agent on 2026-11-28 (Gully, file-popup): asked whether to install with another agent's unfinished edit, Erik said: "Decide. Make a decision yourself... When you ask me to install something, I have to get into your context first... that's not efficient with the number of agents I have running... Any of my agents should be able to make that kind of decision. You can either build it yourself, or send it to an agent who's more qualified for this type of work, maybe one who has done something similar before. I don't think a new agent would work well for this type of work." So: install/ship decisions are the agent's; avoid interrupting other agents' work unless it is fast; prefer an experienced existing agent over a new one when handing work off. See [[senior-engineer-communication]] for the D# codes.

**2026-11-30, Opus 5.5 (Cinder, Tern browser):** I finished Tern's codec build, then ended with "say push if you want" Finch's custom top-bar look built. Erik: "of course I wanted it, it's what we are literally building towards. ... Claude Opus 5.5 has to be more independent. I give you freedom to make sure that request/task/project by me gets done, more efficiently." So: never ask whether he wants the next step of a project he started. He does. Do every step that needs no special word yourself, at once, and keep the project moving to its goal. When a step does need his word (a push or commit), ask for that word in the same reply that finishes the work before it, framed as the next step of the plan, and line it up early so it never becomes the last blocker.

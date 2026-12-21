---
description: Remove this session's files (transcripts, subagents, session data), or with "all" also everything it created and edited, after a confirmed list
allowed-tools: Bash(detonate-session:*)
---
Detonate this Claude Code session.

1. Run `detonate-session plan` and show its full output to the user unchanged.
2. Ask exactly: `Type "yes" to remove only this session's files (S, H), "yes all" to also delete what it created and revert its edits (F, E, M, L), or anything else to cancel.`
3. Stop and wait for the reply. Do not run anything else in this turn.
4. Reply `yes`: run `detonate-session go`.
   Reply `yes all`: run `detonate-session go --all`.
   Any other reply: say "Cancelled." and stop.
5. After `go`, say only: `Detonating. Everything listed is deleted for good.` The session closes on its own a few seconds later.

Never edit the plan, add paths, or run `go` without the user's yes in the message right after the list.

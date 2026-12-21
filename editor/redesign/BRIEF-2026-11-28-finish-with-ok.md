# Brief 2026-11-28 10:35: Erik's OK to finish (from Otter, pane %1204)

You closed with "needs Erik for ...". Erik answered (10:33): "No need to test on the other PC. Yes, they have my okay, so they can do whatever they're stopped at to finish up."

1. Do exactly what you were stopped at, nothing more: commit your own work (and push only if you asked Erik for "push", e.g. Forge's browser license fix). Skip the co-test on the other PC (mmh-012).
2. Commit only your own files: `git add <exact paths>`, never `git add -A` or `.`; these repos hold other agents' uncommitted work. Run your tests before committing. No co-author line in commit messages (Erik's global rule).
3. Several agents commit in the same repos right now: if `.git/index.lock` exists, wait 10 s and try again; never delete it.
4. A Codex rule or hook you asked about: set it up as you proposed, if it needs no click from Erik; if it needs his click, leave it and say so in one line.
5. Then close yourself completely (agent-self-close skill) and reply to Otter (%1204): "CLOSED, committed <repo: hash>" or what was left. You tell Erik about your own project.

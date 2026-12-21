---
name: agent-trio-system
description: Where the agent-trio system lives (planner plus Opus and Sonnet builders, its self-fixing watch and its setup experiment), how to check its health, and what was measured.
metadata:
  type: project
---

Built 2026-11-13 by Tallis v1 [Fable 5.2] with two builders. Folder: `/home/demch/agent-editor/tools/claude-code/agent-trio/`. `SPEC.md` there is the full behaviour, the `agent-trio` skill is how to use it, `docs/history/` holds the build plans.

Health check: `trio-watch status` (state, tickets, last check), `tail ~/.local/state/trio-watch/watch.log`, and the report page `report/trio-watch.html` in that folder. All three suites: `bash tests/test-agent-trio.sh`, `test-trio-watch.sh`, `test-trio-bench.sh`.

The watch runs from cron every 15 minutes until 2026-11-23 12:38, files tickets and has them fixed without the user (a new lean session in an editor tab, or a headless run when the editor is closed). At the end it opens a Fable session that asks the user to extend to 30 days or stop. A setup-comparison round runs at 03:30 every third night and reuses cached runs.

Measured on 2026-11-13 (list prices, small sample): a session loads about 45,000 tokens at start, a lean one 7,000-10,000. On tasks one agent finishes in minutes, also from a short request, every setup scored the same and one lean Sonnet agent cost about a twelfth of a Fable agent and a twentieth of the trio. The trio was not shown to raise quality. Not tested: long work in a large existing codebase.

Not committed anywhere: the agent-trio folder is not a git repo, and today's changes to `~/agent-editor/tools/bridge/scripts/agent-spawn` (`--model`, `--lean`, `agent-spawn-lean.json`) and to pinned-buddy (`plugin/hooks/register.tsx`, `agent-files/extension/extension.js`, `agent-files/indexer/agent_files.py`) sit in working copies that hold other uncommitted work. See [[agent-editor-is-for-other-people]] and [[fable-autonomy]].

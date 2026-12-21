# agent-audit

Project folder for the agent-audit system: it scores another agent's finished task as **Complete %** and **Clean %** with evidence, and a Claude Code Stop hook (the proof gate) sends a "done" claim back when it has no fresh proof.

The system itself lives in the skill `~/agent-editor/tools/skills/agent-audit/`: read its `SKILL.md` to run it (`agent-audit "<Name vX.Y>"`), switch the gate (`log`, `block`, off), or install the daily sweep. This folder keeps the project record:

- `PROJECT.md`: goal, research, plans and why each lost, decisions D1-D9, files outside this folder, open items.
- `BENCH.json`: the project's checks and numbers (`python3 ~/agent-editor/tools/skills/task-benchmark/scripts/bench.py score .`).
- `tests/replay.py`: replays builders' transcripts against Erik's real send-backs (the recall benchmark); `tests/replay-2026-11-06.json` holds the labels.
- `docs/grading.html` with `tests/grading-items.json`: 15 judge flags for Erik to grade (the false-alarm benchmark).
- `AUDIT.json`: this project's own latest audit.

Tests: `python3 -I ~/agent-editor/tools/skills/agent-audit/scripts/test_agent_audit.py` and `test_proof_gate.py`.

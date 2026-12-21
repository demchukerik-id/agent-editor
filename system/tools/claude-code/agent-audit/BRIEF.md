# agent-audit: a checker agent that scores how complete and how clean an agent's work is

Started 2026-11-06 by Oliver v5.1 (Agent Sessions builder, tmux pane %159). Use the `project-run` skill: pin yourself, keep PROJECT.md here, mockup or plan first, ask your questions before building.

## What Erik asked (verbatim, 2026-11-06)

> It would be nice to have a reliable way to determine whether the files the agent has produced or edited, meaning its work, are complete. What percentage of the task has he done, and how clean is the agent's work? Determining that as a percentage would help. [...] we can also have a separate agent that checks a session that has produced a certain amount of MD, and asks it to check the project to make sure it completely follows the cleanup process.

"a certain amount of MD" most likely means megabytes of work (the Agent Sessions panel shows MB of files each agent wrote). Confirm with Erik (Q1).

## The two numbers

1. **Complete %** = the task's acceptance checks that an independent re-run confirms, divided by all checks.
   - The checks already exist when the builder used the `task-benchmark` skill: `BENCH.json` per task, read with `python3 ~/agent-editor/tools/skills/task-benchmark/scripts/bench.py`.
   - No checklist means no honest percentage. Then the auditor first writes the checks from Erik's own words in the builder's transcript (`--said` quotes), marked as written by the auditor.
2. **Clean %** = the passes of the `project-cleanup` skill (`~/agent-editor/tools/skills/project-cleanup/SKILL.md`, steps 0-7) that apply to the task and have proof, divided by those that apply. Its section "Check another agent's cleanup" is the audit procedure. Deterministic parts first: `scripts/session_files.py` says `0 paths`, no *.bak/*.tmp/__pycache__ or stale `%<N>.json` state files, git status clean or explained, a restart check after the last fix.

## What the research says (Oliver's search, 2026-11-06)

- An agent's own "done" is not evidence. In one study, false success is 45-48% of all failures on tau2-bench tasks and 76% for AppWorld coding agents. GPT-5 submitted a patch on 100% of SWE-bench Verified runs but resolved 44% ("Confident and Wrong", arXiv 2603.25764). One developer's audit of 516 "done" claims found 65-69% had no passing test after the last edit.
- LLM judges are weak at catching false "done" claims: AUROC 0.54-0.65, while simple deterministic detectors reached 0.83-0.95 (arXiv 2606.09863). Giving the judge a code-execution tool raised agreement with ground truth from under 42% to about 72% (LLM-as-a-Judge for SE survey, ACM TOSEM).
- What works: re-run the checks yourself in a clean state; tie each pass to the file hash or commit so a stale green run does not count; read the transcript (commands and their output), not the agent's summary; use gate mode: reject with the failing evidence, and after 3 rejections hand it to Erik.
- Erik's own baseline (`bench history`): 38.8% of his prompts sent work back, bugs after "done" in 100% of the 2 benchmarked tasks. The auditor exists to bring those down.

Sources: https://arxiv.org/pdf/2603.25764, https://arxiv.org/pdf/2605.29442, https://dl.acm.org/doi/10.1145/3797276, https://arxiv.org/pdf/2509.01494, https://redreamality.com/blog/coding-agent-done-claims-verification-survey/, https://specstory.com/learning/verification/coding-agent-done-claims, https://aclanthology.org/2026.aacl-short.22/

## Reliability to aim for (Oliver's estimate, to be measured)

| Part | Method | Expected agreement with Erik's own verdict |
|---|---|---|
| Deterministic checks (files exist, tests re-run, leftovers scan, session files 0 paths) | scripts | 90-95% |
| Judgment checks (does it do what he asked, is the code minimal) | LLM auditor with tools and the transcript | 70-80% |
| Complete % overall | both, against a written checklist | within about ±10 points; the main error is a checklist that misses what Erik wanted |
| Agent's self-report | none | not usable |

Measure it: have Erik grade 10-20 finished tasks himself and compare. That number is the project's main benchmark.

## Design to start from (challenge it)

- **Trigger:** when an agent reports done (bench `GATE PASS`, or Erik says it is done), or once a day for each agent whose written files grew past a threshold (Agent Files index: `%USERPROFILE%\.claude\agent-files\index.json`; Agent Sessions day files: `...\agent-files\sessions\<day>.json`, field `files` in bytes).
- **Auditor:** a fresh Claude session, not the builder and not a subagent of it, so it does not inherit its conclusions. Read-only on the real files; any test in its own copy.
- **Output:** `AUDIT.json` in the task folder: complete %, clean %, one line of evidence per check, each failed item, time. Then a message to the builder agent with the failures (gate mode). It never fixes the work itself.
- **Panel:** Oliver v5.1 (pane %159) owns the Agent Sessions panel and will show the two numbers on the agent's hover card. Agree the AUDIT.json shape with Oliver before building.

## Rules

- Don't touch other agents' uncommitted work. The pinned-buddy repo has several agents' edits in progress.
- Before you report done, use task-benchmark and double-check. Use co-test if it must work on both PCs.
- Never run grep or rg over all of ~/.claude/projects or ~/.codex/sessions. Search one session file.

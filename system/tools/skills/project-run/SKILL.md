---
name: project-run
description: Run a new project for Erik from idea to a finished, tested, cleaned-up system - a dedicated pinned agent, a PROJECT.md log, mockup first, research with subagents, a plan with cost limits, small measured build steps, proof of testing, hardening and a fixed final report. Use this whenever Erik starts something new, even if he does not say "project" - "here's the idea", "I want to build", "let's create a system", "I envision", "go ahead build it", "use subagents to research", "new feature for" an existing tool - and whenever an agent is spawned with a PROJECT.md brief. Not for a bug fix or small change inside an existing system (just do it), and not for handing over a running project (use handoff or context-handoff).
---

# Project run

How Erik's projects get built, learned from Oliver v4.1 (pinned-buddy, Agent Files) and Oliver v5.1 (Agent Sessions panel). It turns what Erik kept asking ("did you test it?", "is it light on my PC?", "which files did you make?", "update the README") into default steps, so he never has to ask.

Paths below are relative to this skill's folder, `~/agent-editor/tools/skills/project-run`.

## Read first

| Case | Read first | Why |
| --- | --- | --- |
| Every project | `references/lessons.md` | Incidents that cost Erik a PC restart or lost data |
| Testing | `references/testing.md` | The test ladder with exact commands |
| Hooks, background jobs, indexers, watchers | `references/resource-safety.md` | An uncapped hook crashed WSL on 2026-10-30 |
| "Efficient", "optimized", "light", or anything that polls, watches or calls Windows | `references/optimization.md` | Measured costs of /mnt/c, PowerShell, tmux and git calls, and default budgets |
| Editor extension or panel (Agent Editor / VS Code) | `references/vscode-extensions.md` | Reserved ids and the manifest cache cost three reload rounds |

## 1. Give the project its own agent

One project per agent. Oliver v4.1 ran five projects in one chat and was compacted 4 times, losing detail each time. If your brief is not a PROJECT.md, set the project up and hand it over:

```bash
D="/mnt/c/Users/demch/OneDrive/Desktop/claude code/<project>"
scripts/init_project.sh "$D" "<goal in one sentence>" "<Name> v1.0"
agent-spawn claude "$D" --context-file "$D/PROJECT.md"
```

Propose the agent name; Erik may change it. For a new feature in an existing repo, `D` is that repo: `init_project.sh` never overwrites a PROJECT.md. Tell Erik the new tab's name and stop. The project agent does the rest.

## 2. Start as the project agent

1. Pin yourself with `mcp__pinned-buddy__pin`: the name and version from PROJECT.md, and a subline naming what you build ("agent sessions builder"). Erik tells agents apart by it.
2. Read PROJECT.md and `references/lessons.md`.
3. Restate the goal in 2-3 lines and list what is unclear as `Q#`, each with your default. Erik answers short ("Q1 yes, Q2 do what's better"), so make every question answerable that way.

Keep PROJECT.md current from here on: decisions, files outside the project folder, test results, open items. It survives compaction and is what the next agent reads.

## 3. Show it before building

For anything Erik will see, build a mockup first: one HTML file in `docs/mockups/` with the real look (his theme colors, real icons and sprites). Screenshot it yourself before showing it, since a broken render wastes his turn:

```bash
scripts/screenshot_html.sh <file.html> /tmp/claude-1000/mock.png 800x700
```

Read the PNG, fix what is off, then open it for Erik with `explorer.exe "$(wslpath -w <file>)"`. For colors, sizes or shapes, show 3-6 variants side by side in one page: single tweaks took Oliver v4.1 about 40 rounds.

## 4. Research before choosing

When Erik says "go ahead", research before code unless only one way is obvious, and say which. Launch 2-4 subagents in one message so they run in parallel, each from a brief in `agents/`:

| Brief | Answers |
| --- | --- |
| `agents/past-practice.md` | How similar work was done before, from a past agent's transcript |
| `agents/data-sources.md` | What the raw data really contains, edge cases, incremental cost |
| `agents/architecture.md` | 3-4 options with cost and failure modes, one picked |

A subagent knows only its brief, so name exact files, forbidden paths and files another agent is editing. While they run, read the code you will touch. Treat each report as a lead: check the one or two facts the design rests on yourself.

## 5. Plan with limits

Write the plan into PROJECT.md before building:

- **Architecture:** the pick, and why each other option lost, one line each.
- **Budget:** time per run, peak memory, cost while idle, how often it runs. Erik's standing rule is light and minimal.
  Start from the budget table in `references/optimization.md` and say how each number will be measured.
- **Tests:** which rungs of `references/testing.md` apply.
- **Benchmarks:** load the `task-benchmark` skill and follow its steps 2-6 in the project folder: checks and numbers before building, shown to Erik with the plan.
- **Files:** one project, one folder. List anything that must live elsewhere.

## 6. Build in small measured steps

- One step, then run it on real data and measure it:

  ```bash
  scripts/measure.sh -- <command>
  ```
- Write tests in the style the repo already uses, one case per bug fixed.
- Copy into the live install (extension, plugin, `~/.local/bin`) and confirm it with `cmp`.
- Tell Erik in one line what you are on while you work.
- Do not commit or push until Erik asks.

## 7. Prove it works

Run the test ladder in `references/testing.md`; each result is a check's evidence in `task-benchmark`, whose gate decides when it is done. Then run the `double-check` skill before the report: independent reviewers, minimize, and repeat until a round finds nothing. A test you did not run is reported as not tested, never implied. When only Erik can do a step (reload the editor, click something), ask for exactly that, then confirm the result yourself from a screenshot or the host log.

## 8. Harden

- Every bug fixed gets a regression test that fails on the old code.
- Anything that runs by itself gets a lock and caps (`references/resource-safety.md`).
- Anything that writes files (logs, caches, snapshots, messages, state) also gets its cleanup, built and tested with it: a size or age limit applied by the code that writes them. Then add a row to the shared registry `~/agent-editor/tools/pc-link/memory/auto-cleanup-systems.md`, so any agent can say what cleans what (`references/resource-safety.md` rule 8).
- Numbers shown to Erik get a self-check: a second counter, written separately, cheap to run, that flags mismatches. `agents/verifier.md` proves it once.
- Once it works, list optimizations as `O#` with cost and gain. Erik picks.

## 9. Finish

1. **Clean up** with the `project-cleanup` skill: finish open items first, then throwaway sessions and their files, leftovers, retired systems, text, code, a restart check and memory. Then check:

   ```bash
   python3 -I scripts/inventory.py "<Name> v1.0" "$D"
   ```
   Done when no path is marked `missing` or `leftover?` and every `outside` path is listed in PROJECT.md.
2. **Docs:** a README for someone with no context on Erik's PC, a CHANGELOG entry, a version bump if the repo has one.
3. **Explain it** when the system has moving parts: one visual HTML page with short text.
4. **Lessons:** append to `references/lessons.md` what applies beyond this project (date, what happened, the rule). Not project trivia.
5. **Report** with this template, every time:

```
<one line: what was built>

Benchmarks: <the task-benchmark score line>, page <full path>
Tested: <rung: result with numbers>, one line each
Not tested: <what, and why>
Files: <project folder>, plus <paths outside it>
Open: <Q#/R# items, or "none">

<the one thing Erik needs to do or decide>
```

After Erik accepts the report, close the task as `task-benchmark` step 6 says.

## Gotchas

- Erik reads the last line first. End every message with what he needs to do or decide.
- "Yes or no?" gets yes or no first, then one line of why.
- Tests touch only data the test created. `--clear` on a real message box wiped Erik's notes.
- Never scan all of `~/.claude/projects`: several GB. Read one session file.

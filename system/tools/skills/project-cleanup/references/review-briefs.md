# Briefs for the two review subagents

A subagent knows only its brief. Name the files, what it may not touch, and the report format. Both are read-only: you apply the changes.

## Text review

> Rewrite `<project log>` as a current-state record for the next agent, under about 10 KB: goal, decisions, architecture as built, files outside the folder (complete and accurate), test results, open items, and a log with one line per day. Drop superseded plans and answered questions. Check every fact against the real files before keeping it, and name each fact you corrected. Write the draft to `<scratch path>`; do not overwrite the original.
> Then review `<README, changelog, specs, skills>` for incomplete sentences, duplicated facts, retired names, drifted counts and outdated instructions. For each edit give the file, the exact old text and the new text. Do not edit these files: `<which ones are live-synced or committed by a timer>`.

## Code review

> Review `<files>` for correctness bugs, duplicated or dead code, wasted work per run (processes started, repeated reads, calls into another OS, slow file systems), and code that could be shorter without losing behavior. Read `<cost rules, e.g. project-run/references/optimization.md>`. Measure where you can with read-only commands. Do not run `<commands with side effects>` and do not edit any file.
> Report each finding as F#: file and line, what is wrong with a measured cost, the concrete fix, and its risk. Rank by value and skip style nits. Say plainly when a category has nothing worth changing.

Check the one or two facts each finding rests on yourself before acting on it. A subagent's mistakes read as confidently as its findings.

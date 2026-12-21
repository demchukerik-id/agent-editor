# Briefs for the two reviewers

A reviewer knows only its brief. Name the files, what it may not touch, where it may test, and the report shape. Both are read-only on the real files; you apply the changes. Do not tell them what you think is wrong: an agent handed your hypothesis tends to return it confirmed.

## Code reviewer

> Independent code review. READ-ONLY on `<real path>` (`<why: live-synced / in use>`). Copy it to `<scratch path>` and run things there only. Return findings as text.
> `<What the code does, 3-5 lines. Which mode/style is the default and which are old.>`
> The owner wants it correct and minimal: the smallest code that does the job, the fewest moving parts, the strongest. Find:
> 1. Bugs: run every command on a copy with realistic data (`<sample data path>`), plus edge cases (zero, negative, missing, duplicate, concurrent). Exact repro and output for each.
> 2. Dead code: functions, options, CSS rules, JS paths no default flow reaches. Prove each with grep or a run.
> 3. Duplication and simpler ways: logic done twice, long functions that could be small. File:line, the smaller replacement, lines saved.
> Rank by impact, give a total "could shrink from N to ~M lines", under ~120 lines.

## Design reviewer

> Independent architecture review. READ-ONLY on `<real path>`. Return findings as text.
> `<What the system does and who calls it, 5-8 lines.>`
> The owner wants the most optimal version: connections minimal, the system stronger. Review the design, not line bugs:
> 1. Every connection or dependency (other tools, files, folders, programs, network): needed? what breaks without it? could it go or become one-directional?
> 2. State: what is stored twice, what is derivable, where two sources of truth disagree.
> 3. The command or API surface: what can merge or go; the minimal set that covers the documented workflow.
> 4. Robustness: what a user or agent following the docs literally gets wrong; every silent failure.
> 5. A target design in ≤25 lines.
> Rank by impact, under ~120 lines.

## Round-2 reviewer (after your changes)

> Independent review, round 2, of `<new version path>` (not installed yet; copy it to `<scratch>`). Run the regression suite, then try to break it: follow the docs literally, every command exactly as written; bad inputs; old data files; parallel use. Check the docs match the code exactly. List remaining dead code and silent failures. Say "nothing found" for a category with nothing.

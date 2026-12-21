---
name: task-benchmark
description: Write a benchmark list (pass/fail acceptance checks, each with how to verify it, plus 1-3 measured numbers driven from a baseline to a target, like reload 1.4 s to 0.5 s) before building any feature or task for Erik, verify every check with evidence, pass a gate before calling it done, show the project as an HTML page in Erik's MMH design (what it is, benchmarks, features, whole-system 2D/3D map, files, optimizations), and record the global benchmarks S1-S7 that show whether working with agents gets better. Use when starting any build, fix, deploy, report or bot run with more than one step, when Erik says "benchmark this", "make the benchmarks", "what are the acceptance checks", "make sure it's complete", "I don't want to re-iterate", "score this task", or when an agent is about to report done. Not for a one-line answer or a pure question.
---

# Task benchmark

Before building, write down every check Erik would make before he accepts the work. Verify each one yourself with evidence, and report done only when the gate passes. In two sessions read on 2026-11-04, 30-37% of Erik's prompts sent work back, and most of those were checks the agent could have run itself.

Script: `python3 ~/agent-editor/tools/skills/task-benchmark/scripts/bench.py` (written `bench` below; `-h` on any command). A task lives in one folder: `BENCH.json` (checks, send-backs, numbers, page content) and `img/` (pictures). Use the project folder. Without one, use `~/.local/state/bench/<task-slug>/`, because scratch folders get cleaned before Erik's send-backs are logged.

## 1. Learn from earlier tasks

```bash
bench history --last 5     # past tasks, then the global benchmarks S1-S7
```

Read `references/categories.md` too. A category or send-back cause that failed before gets extra checks this time.

## 2. Write the checks before building

```bash
bench init <dir> "<task in one sentence>" --said "<Erik's request, verbatim>" --size 2h --transcript auto
bench add <dir> B1 intent "<pass/fail statement>" "<how to verify>" --said "<his words it comes from>"
bench skip <dir> perf,env "<why these cannot apply>"
```

- **Feature speed:** `init`, a `round --cause bug` after done, and `close` also write to the feature-speed log (`speed show`, `speed page`), keyed by the task folder: request → done, loop rounds, waiting share and bugs after install are counted with no extra step. Feature work without a bench task: `speed start <folder> "<feature>"` at the request, `speed done <folder>` when Erik accepts, `speed bug <folder> "<what>"` for a problem found after an install.
- **Transcript:** `auto` finds this session's file through `CLAUDE_CODE_SESSION_ID`; without it (Codex) it takes the newest file of the folder you run in, which can be another agent's, so pass the path there.
- **Size** is the work a person would need: `30m`, `2h`, `8h`, `1d`. It sets which categories the gate asks for: `30m` needs intent, function and deploy; `2h` adds visual, persist, edge and report; bigger tasks need all 15.
- **Intent first.** Each thing Erik asked for gets its own `intent` check quoting him with `--said`.
- **Only checks that matter:** failing it would make Erik send the work back. 8-15 on a project, fewer on a small task. `bench drop <dir> B7 "<why>"` removes a minor one; refused for intent checks and checks tied to a send-back. Ids are `B#` for checks and `M#` for numbers.
- **Under 70 characters,** with the 1-3 words that matter in `**double asterisks**` (highlighted on the page). Detail goes into "how to verify".
- **Verify** is something you can run or capture yourself. Only a physical step (a click, a taste judgment) ends as status `user`.
- **Run:** when one shell command proves the check, add `--run "<cmd>"` (exit 0 = pass, run in the task folder). `agent-audit` re-runs it in a read-only sandbox and counts it only if it also fails on the version before the task.
- Unsure what Erik means? Ask a `Q#` with your default before building. Otherwise proceed.

**Numbers:** 1-3 benchmarks that measure the project being built (never the page itself), chosen from `references/metrics.md`. Measure the baseline before changing anything:

```bash
bench metric <dir> M1 "**Reload** time" --unit s --better lower --target 0.5 --how "<command printing the number>" --desc "<plain words>"
bench measure <dir> M1 --run 3 --note "baseline"     # median of 3 runs
```

**The page:** describe the project for Erik in one `page.json` (`references/page.md`: summary, problem, steps, a screenshot, features, the system map with files and optimization spots), then load and render it:

```bash
bench page <dir> page.json
bench mark <dir> hero "x,y,w,h" "<label or empty>"    # box what to look at; prints a preview PNG to read
bench render <dir>                                   # opens nothing; prints the page path
```

Write to Erik: short, plain, second person. The problem in under 10 words, what it does in 2 short sentences, steps as "you do X", feature lines of 3-8 words. Explain only what is genuinely hard.

## 3. Build, then verify every check

```bash
bench set <dir> B3 pass "reload x1; screenshot shows 2 px lines on all 6 dividers"
bench set <dir> B7 built        # done, not verified yet
bench measure <dir> M1 --run 3 --note "cached the layout"
```

- `pass` needs evidence that quotes output, a number or a path (15+ characters). Earlier evidence is kept as history. Write it so a non-technical reader understands what was checked and what was seen.
- Verify in the cheapest order that proves the change is live: the running version is the new one, then the main path on real data, then edge cases, then restart and the other PC.
- A failed check stays `fail` until fixed and re-verified. Its wording is locked while it is `pass` or `na`. A check Erik's send-back hit cannot become `na`; `user` and `na` need the reason in a sentence.
- Screenshot every state you changed, not just the new one: before, open, closed, reopened, dark mode.

## 4. Pass the gate before reporting done

```bash
bench score <dir>
```

The last line must be `GATE PASS` before you tell Erik it is done. A pass also starts an independent audit in the background (`agent-audit` skill); its failures arrive in your pane, so fix them before reporting. The first pass stamps the moment of delivery, which S4 counts from. `score` prints every `na`, `user`, skip and number state; put the score line and the page path in your report, and list the `user` checks as the one thing Erik must do.

## 5. Log what Erik sends back

```bash
bench round <dir> bug "<his words>" --missed B4 --cause verify --ref P12
bench round <dir> reiteration "<his words>" --cause misread --prompts 2
bench add <dir> B9 edge "<the check that would have caught it>" "<verify>" --for-round R2
```

Causes: `verify` (not checked yourself), `misread` (built something else than he meant), `scope` (left out or added), `bug`, `changed-mind` (he refined the ask), `style`, `other`. Label honestly: the causes decide what gets fixed next. `--by cotest` for a co-tester's find, `--by agent` for your own (logged, no cost).

**Score:** 100 minus 15 per bug and 10 per re-iteration Erik reports, 5 per co-tester find, 5 more when the check had passed (a false pass), 5 per check not verified, 5 per number short of its target or not measured. A number you cannot reach is `bench set <dir> M1 waived "<real reason>"` (no points lost, the reason shows on the page), never dropped; `drop` is only for a number that does not belong to the task.

## 6. Close the task after Erik accepts it

```bash
bench close <dir>          # uses the transcript from init (or --transcript), from the task's start only
```

Writes `references/ledger/<date>-<host>-<id>.json` with the global benchmarks (`references/metrics.md`): S1 first-try acceptance, S2 send-back causes, S3 Erik's minutes, S4 bugs after done, S5 proof after edits, S6 unattended run, S7 delegation size. Format: `references/ledger/README.md`. It refuses while the gate fails (also after a late send-back: fix it first), before the first `GATE PASS`, without a transcript, or a second time, unless `--force`. S3, S5 and S6 start at your prompt that began the task. The ledger is live-shared to both PCs.

## Verify the skill itself

```bash
python3 ~/agent-editor/tools/skills/task-benchmark/scripts/test_bench.py      # PASS: "22 passed"
```

## Gotchas

- "Installed" is not "done": caches kept old code running through four "fixed" claims. Prove the running version first.
- Having the check is not enough; verifying before each report is what stops repeated "fixed" claims.
- Tests use only data they created. Announce anything that changes Erik's window.
- `references/examples.md` has the sessions the categories came from.

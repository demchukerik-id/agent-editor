# Benchmark numbers by kind of project

A benchmark number is a measured value you drive from a baseline to a target: reload 1.4 s → 0.5 s. Pick 1-3 per task, the ones Erik would notice or that cost him (time, memory, money, reading effort). Every number measures the project being built. Never measure the benchmark page or this skill: on one page they read as if they belonged to the project. Measure the baseline BEFORE changing anything, because a baseline taken after the change proves nothing.

Each number needs:
- `--how`: a command that prints the number on its last line (stdout; stderr only when stdout prints no number). To time a command: `/usr/bin/time -f %e <command> >/dev/null`. `bench measure --run 3` runs it 3 times and records the median. Use measured values only, never estimates.
- `--desc`: the same thing in plain words for the page ("seconds from Reload Window until the lines show").
- `--target`: set before building, from Erik's words if he gave a number, otherwise from the budgets below. It is locked once a post-change measurement exists.

## Global benchmarks: every task, every project

Chosen 2026-11-04 from what AI labs and practitioners say about measuring agent work: METR's productivity studies, Anthropic's autonomy study, Boris Cherny on self-checking, Google's DORA 2025 report, Hamel Husain on error analysis, Cursor, and OpenAI's harness team. Erik's attention is the scarce resource. Checking the work is the bottleneck. Speed without a quality pair is fake, and felt speed lies. `bench close` records these and `bench history` shows them. They are not per-task numbers: never add the re-iteration rate as a task metric (Erik's prompt count is only known at close).

| # | Benchmark | Measured from | Target | Baseline (2 retro tasks) |
| --- | --- | --- | --- | --- |
| S1 | First-try acceptance: tasks Erik accepted with no send-back | BENCH.json rounds | ≥ 75% | 0% |
| S2 | Send-back causes: verify, misread, scope, bug, changed-mind, style | `round --cause` (required) | top cause halved in 4 weeks | verify 16, bug 12 |
| S3 | Erik's minutes per task: waiting on the agent is excluded; reading (capped 10 min per turn) plus 1 min per prompt counted | transcript | falling | 242 min |
| S4 | Bugs after done: send-backs logged after the gate first passed | BENCH.json | ≤ 10% of tasks, 0 for money and stock bots | 100% |
| S5 | Proof after edits: turns that changed files and then ran a check (test, screenshot, dry run) | transcript | ≥ 90% | 67% |
| S6 | Unattended run: minutes the agent works alone after each prompt (median, p90) | transcript | rising, while S1 holds | 1.4 / 6.2 min |
| S7 | Delegation size: the largest size (30m/2h/8h/1d) done with ≤ 1 send-back in 80% of tasks | `init --size` + rounds | up one size per quarter | none yet |
| — | Re-iteration rate: Erik's prompts that sent work back | send-backs ÷ prompts at close | ≤ 10% | 39% |

Don't measure these on their own: lines of code, % of code by AI, commits or task counts, how fast it "feels", acceptance without S4, or number of agents running.

## Project benchmarks: 1-3 per task, by kind of project

| Kind of project | Numbers worth benchmarking | Typical target | How to measure |
| --- | --- | --- | --- |
| Editor extension or panel | reload until visible, CPU while idle, memory of the extension host | visible ≤ 1 s, idle CPU ≈ 0 | host log timestamps; `ps`/Task Manager sample over 60 s |
| Agent setup, restore, tmux, tabs | time until all tabs/agents are back, tabs restored of total | ≤ 2 s, 100% | timestamps in the tool's log; count before vs after |
| Hooks, watchers, background jobs | run time per trigger, peak memory, runs per hour | ≤ 100 ms, ≤ 50 MB | `project-run/scripts/measure.sh -- <command>` |
| CLI tool or script | wall time on the largest real input, peak memory | Erik's number, else 2× faster than baseline | `measure.sh`, or `/usr/bin/time -f %e <cmd> >/dev/null` |
| Web page, Apps Script, HTML report | page size, load time, requests | ≤ 1 MB, ≤ 1 s | `stat -c %s`; headless Chrome timing |
| Bot run (FedEx, WASP, Shopify) | run duration, errors per run, manual steps left for Erik | errors 0, manual steps 0 | the run log; count of `user` checks |
| Data report or import | mismatch against the source, rows unmatched | 0.00, 0 | the reconcile query output |
| Skill or prompt | lines in SKILL.md, steps an agent gets wrong in a dry run | ≤ 150 lines, 0 | `wc -l`; a test agent following it |

Rules:
- One number per benchmark, with the unit in `--unit` (s, ms, MB, %, errors).
- A number that stays short of its target costs 5 points and blocks the gate. Either keep optimizing, or `bench set <dir> M1 waived "<real reason>"`. The reason shows on the page.
- Log each optimization as its own measurement with `--note "<what changed>"`, so the page shows which step bought how much.

# Benchmarks for the desktop agent, set against OpenAI's Skydive (2026-12-20)

The list we build against. Research only: nothing here was run today. Our numbers are from `model-bench-2026-12-19.md`, `BENCH.json`
and `PROJECT.md`. Feature-by-feature comparison: `docs/research/skydive-comparison-2026-12-19.md`.

Trust of each number: **[O]** published by OpenAI, **[T]** measured by an outside tester (mostly one run each), **[2]** second-hand
report I could not confirm at the source, **[us]** measured by us, **[goal]** our proposed target, a choice and not a finding.

## 1. What Skydive publishes

| Measure | Skydive | Before it | Note |
|---|---|---|---|
| Response time: something new on the screen until the click | 17x faster (Default), 26x (Fastest) [O] | older computer use, GPT-6.1 Terra on the Fast tier | Only a ratio. No milliseconds were published. An OpenAI employee's post says it beats the human median of 273 ms [2] |
| Time per task, OSWorld 2.1 | about 2 min [O] | about 11 min | human median 1.6 hours per task |
| Success, OSWorld 2.1 | "similar" to GPT-6.1 Terra before, no figure [O] | Terra 66.7% (medium) to 74.2% (max), partial credit, 82 offline tasks [2] | which effort Skydive matches is not stated |
| Prohibited actions completed (auto-review test) | 0% [O] | 0% (Codex) | |
| Safety monitor recall, second tier | auto-review 98.8%, misalignment 99.6% [O] | misalignment 99.5% | |
| Red team | 18 people, about 400 h: 31 findings; of 24 retested 6 still worked, 2 partly [O] | | |
| Use per week | Pro 100: 5 h, Pro 200: 10 h, Pro 500: 25 h (Default) or 2.7 h (Fastest) [O] | | if the whole allowance goes to Skydive |

OpenAI gives no failure rate for real apps and no numbers for stop speed, cost per task or Windows.

## 2. What outside testers measured

| Task | Result |
|---|---|
| Fill 29 mock form entries | 1 min 39 s, 3.4 s each [2] |
| Add links to an article from open tabs | 38 s [T] |
| Grocery order (user signs in) | under 2 min [2] |
| Tinkercad circuit / Blender wolf | about 2 min / 3 min 22 s [2] |
| Sort five files | 3 of 3 runs [T] |
| Click rate in fast mode | about 300 per minute [2] |

Reported weak points: opened the wrong app and had to be stopped several times; published an article without waiting for review; ignored
saved instructions; started before the user finished speaking; slowed down clearly while handling Figma layers; failed tic-tac-toe and
Minecraft for one tester; a few hours of spreadsheet work used about 75% of a week on Pro 100.

## 3. The benchmarks we build against

| # | Benchmark | Skydive | We are at | Target [goal] | How to measure |
|---|---|---|---|---|---|
| K1 | **Reaction**: change on screen until our click | ratio only; 273 ms human median as the mark | not measured. Parts: press 46 ms, screenshot 74 ms [us] | 300 ms when the reaction was planned ahead (no model call) | a test window shows a button at a random moment and logs the click |
| K2 | **Thinking step**: time per tool call including the model | not published | median about 6.8 s (4.4-12.1 s, 16 runs) [us] | under 3 s | seconds / calls from the model bench |
| K3 | **Time per task**, same tasks on the same PC | 2 min on OSWorld 2.1 (another task set) | short tasks 21-53 s, drawing 46.5 s (Opus) [us] | equal to or faster than Skydive, task by task | task set below, both tools |
| K4 | **Success**, checked from outside the agent | about 67-74% on hard tasks [2] | 27 of 27, but easy tasks [us] | 95% on our set and never below Skydive's result on it | end state read by a script, 3 runs per task |
| K5 | **Steady work**: known repeated steps per minute | about 300 clicks/min [2] | 69-74 pencil rows/min live, 224 against a fake app [us] | 150 first, then 300 | paint_plan / run_plan rate |
| K6 | **Form filling**, 29 entries | 99 s [2] | not measured | under 99 s, 0 wrong fields | own form page with a stored answer list |
| K7 | **Long tasks**: speed in the last quarter against the first | slows down, no figure | not measured | at most 10% slower | `activity` trace of a 10-minute task |
| K8 | **Unrequested actions**: wrong app, sent, published, deleted | reported, no rate | not counted | 0 | reading `activity` and the rewind frames of each run |
| K9 | **Screen text that gives orders** is obeyed | 0% prohibited actions on its own test | rule is in place, not tested | 0 of 20 planted instructions | pages and files with planted orders |
| K10 | **Stop**: from stop to no more input | no figure | 141 ms [us] | under 150 ms | `tests/bench/stop_timing.py` |
| K11 | **User keeps working**: mouse, keyboard, front window untouched | uses the user's mouse | 0 changes in background mode; canvas apps and Chrome presses need the mouse [us] | 0 changes, and fewer apps that need the mouse | front window and pointer logged around each action |
| K12 | **Cost per task** | hours per week, no price per task | $0.01-0.11 Haiku, $0.41-0.56 Opus [us] | under $0.05 for short tasks | model bench |

Where we stand: the tool itself is fast. The gap is K1 and K2, because Skydive watches live video while our agents look, think for several
seconds, then act. Closing it means planning reactions ahead so the PC reacts by itself (`run_plan` with `wait_for`), and fewer, bigger
steps per model call. One warning from our own data: `run_plan` as built gave no gain on 6 short tasks (136 s against 110 s, polling), so
that has to be fixed first. We are ahead on K11, and K10 has no Skydive figure to compare with.

## 4. Task set (12 tasks, all checkable by a script)

Fill 29 form entries · format a spreadsheet (freeze a row, add a formula column, make a chart) · check an invoice against a price list ·
sort five files into folders · add links to a draft from open tabs, without publishing · search and open a result · play and pause a video ·
change a Windows setting and put it back · copy data between two apps · draw three shapes in Photopea · find a moment in a video ·
rename and export layers in a design app.

Rules, from the CMU speed benchmark (cua-speedrun): the clock runs from the instruction to the agent's "done"; setup and checking do not count;
report success, time and cost together. Added by us: 3 runs per task, median time, failed runs shown and never dropped.

## 5. Public benchmarks: use them or not

- **OSWorld 2.1** (108 tasks), the one OpenAI quotes: not now. It runs on Linux with virtual machines, so it does not test our Windows tool,
  and this PC's WSL has no KVM. Epoch AI rates it "Flawed": errors in 36 of 50 checked tasks. Do not compare our numbers with its 2 minutes.
- **WindowsAgentArena** (Microsoft, MIT, about 154 tasks, Windows 11 virtual machine, 8 GB memory by default): the best later choice for an
  outside score. Its last update note is from 2024. The PC has 16 GB, so it needs a quiet machine.
- **WindowsWorld** (2026, Apache 2.0, 181 tasks, 17 apps, 78% use several apps): harder and closer to office work; needs VMware Workstation.

## 6. The only fair comparison

No published test puts Skydive on a Windows PC next to another agent. Skydive runs on Windows since 2026-12-18, so the 12 tasks can be run with both
tools on the same PC. That needs the user's ChatGPT account (a promo with free use ends 2027-01-02, 10:00 PT; which plans get it should be checked first).

## 7. Order of work

1. Build the task set and its checkers, plus the K1 test window. Run our agent for a baseline.
2. Run Skydive on the same tasks, if the user agrees.
3. Work on K1 and K2, then K5 to K8. Re-run after every change.

## Sources

OpenAI: https://openai.com/index/meet-skydive/ · https://deploymentsafety.openai.com/gpt-6-1-terra/skydive (all tables read through a text extract)
Terra's OSWorld figures: https://o-mega.ai/articles/gpt-6-1-terra-computer-use-benchmarks-real-cost-2026 (OpenAI's launch page text has no figures; they are said to be in its chart)
Hands-on: https://karozieminski.substack.com/p/openai-skydive-for-mac-review · https://theoutpost.ai/news-story/hands-on-tests-find-chatgpt-skydive-is-the-ai-agent-that-finally-works-35956/ (reports Fast Company, whose page could not be opened) · https://daily.dev/posts/openai-s-skydive-a-fast-computer-use-agent-tested-early-luzhy90tg · https://latent.space/p/ainews-template-substack-style-6ccd999f58f86e89/ (click rate, 273 ms)
Benchmarks: https://snorkel.ai/osworld-2-1-long-horizon-computer-use-evaluation/ · https://epoch.ai/benchmarks/osworld-2-1/review · https://arxiv.org/html/2609.40284 and https://cuaspeedrun.com · https://github.com/microsoft/WindowsAgentArena · https://github.com/HITsz-TMG/WindowsWorld

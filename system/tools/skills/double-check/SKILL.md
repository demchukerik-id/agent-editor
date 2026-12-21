---
name: double-check
description: Before calling any built system, code, page or skill done, double-check it in rounds and make it minimal - verify it yourself on real data and every state, have independent reviewers try to break it and question its design, shrink it to the fewest lines and connections that keep every used behavior, prove it with a regression suite, and repeat until a round finds nothing new. Use whenever an agent is about to report a build done, when Erik says "double check", "verify again", "is it perfect", "make it minimal", "optimize it", "fewer connections", "stronger system", "check your work", "another round", or after a reviewer or Erik found a bug. Not for a one-line answer, and not for the end-of-project cleanup of sessions and files (use project-cleanup).
---

# Double-check

Erik's rule (2026-11-05): the work must be correct, minimal and strong, and checked twice before he sees it. On the task-benchmark skill (2026-11-05) five rounds found about 70 problems the builder had missed, fewer each round (about 33, 19, 8, 6, 2): a step-1 crash on the shared ledger, numbers that silently covered the wrong time window, a page and a gate that disagreed, a picture path that could embed a key file, and 25% of the code doing nothing. Each round below exists because the one before it misses things.

## 1. Measure the starting point

```bash
python3 ~/agent-editor/tools/skills/double-check/scripts/footprint.py <code folders> --json > /tmp/claude-1000/footprint-before.json
```

It counts code lines, functions and every outside connection: imports, programs started, absolute paths, network addresses. The pass ends with fewer of these and the same behavior.

## 2. Write the regression suite first

Before changing anything, write one runnable test file that exercises every command or entry point on throwaway data in a temp copy (never the real data, never a live-synced folder). It is the safety net for step 5, and every bug found later gets one test that fails on the old code. Run it after every change. What the suite does not run, it does not prove: when a reviewer finds a bug, ask why the suite missed it and close that gap too.

## 3. Verify it yourself, as Erik would

- Run it on real data, not only the test data.
- Run every command exactly as the docs write it. The docs are part of the product.
- Look at every state, not only the new one: before, open, closed, reopened, empty, error, dark mode, after a restart.
- Numbers get a second, independent count (a different query or a hand count on a sample).

## 4. Independent review, two reviewers in parallel

Send two subagents that do not see your conclusions, read-only on the real files, testing only in their own copy. Briefs: `references/briefs.md`.

| Reviewer | Finds |
|---|---|
| Code | bugs with a repro, dead code proven by grep, duplication, a shorter way for each part |
| Design | every connection (needed? what breaks without it?), two sources of truth, commands or options that can merge, silent failures, a minimal target design |

Check the one or two facts each finding rests on yourself before acting on it. A reviewer's mistakes read as confidently as its findings.

## 5. Minimize

Apply in a scratch copy, then swap it in at once (a live-synced folder publishes half-edited files):

- **Delete** what no used path reaches: old modes nobody uses, options without a reader, fields nobody reads, CSS no markup uses (build class names at runtime? check those by hand).
- **One source of truth** per fact. Derive what can be derived (a status from its checks, a count from the list) instead of storing it twice.
- **Fewer connections:** a connection stays only if you can say what breaks without it. Keep data with the thing that owns it (copy a picture in, don't point at a scratch path). Prefer reading a file header over starting a program. Make dependencies one-directional.
- **Fail loudly.** A missing input or a failed step stops with a clear message, not a quietly wrong number.
- **Merge** commands, functions and options that do the same thing with a different noun.

Skip a change whose risk outweighs its gain, and say so.

## 6. Prove it, then review again

```bash
<the regression suite>                      # all pass
python3 ~/agent-editor/tools/skills/double-check/scripts/footprint.py <code folders>   # compare with step 1
```

Run the real data through the new version and look at the result. Then send a fresh reviewer at the new version (round 2), with no knowledge of what you changed. Repeat steps 4-6 until a round finds nothing that matters.

## 7. Report the rounds

For each round: what was found (`F#`, with who found it), what was fixed, the test that guards it, and the before/after footprint. Say plainly what was not checked.

## Gotchas

- "It runs" is not "it is right": the first test of task-benchmark only proved the commands ran; the numbers were wrong.
- A test you wrote from your own assumptions can encode the bug. Hand-check a sample of real output, not only the test's.
- Removing "dead" code: search for names built at runtime (`"k-" + kind`) before deleting the rules or handlers they reach.
- Never refactor live: build, test and review in a copy, then swap in one step.

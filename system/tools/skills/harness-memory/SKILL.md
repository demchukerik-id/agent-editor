---
name: harness-memory
description: Shared memory of every change agents make to their own harness (skills, hooks, gates, global rules, hook settings), kept as problems with root cause, change and why, the effect predicted before the change and the effect observed after it. Read it and record in it before changing any skill, hook, gate or rule, cite the problem a change addresses, and fill in the observed result once it is tested. Use when a "[harness-memory]" reminder appears, when you are about to edit a skill, hook or rule, when the user asks "why is this rule here", "what did we try for X", "did that fix work", "record this change", or "what is waiting for a result". Not for project code or for personal preference memory.
---

# Harness memory

Agents change their own harness all the time: a gate gets added, a skill gets a new rule, a hook gets a cap. The harness file keeps the change but not why it was made, what it was meant to fix, or whether it worked. The next agent, often on another model, then removes a gate that looked like an obstacle or retries a fix that already failed. This skill keeps that history, after the self-improvement memory (SIM) of arXiv 2611.18856: carrying the full record across runs and models beat carrying only the evolved harness in every setting tested, and a list of problems alone without the attempts and their outcomes was no better than nothing.

Command: `scripts/sim.py` (written `sim` below, run as `python3 <this folder>/scripts/sim.py`). Records live in `records/` (or `$HARNESS_MEMORY_DIR`): one JSON file per problem (`<id>.json`) and one per attempt (`<id>~<attempt>.json`), so two machines that sync this folder never edit the same file. A record that cannot be read is skipped with a warning, never fatal.

## The record

A **problem** is a root-cause hypothesis ("agents report done without running the code"). Under it, every **attempt** has: what was changed and why, the files, the model and domain it came from, what it **predicted** (written before the change), and what was **observed** (fixed, missed, a note) after testing. Attempts are kept even when they failed or were reverted; that is the point.

## Rules

1. **Read before you change.** Before editing a skill, hook, gate, rule or hook setting, read `sim list --match <file>`. Records touching that file come first. The hook shows this automatically the first time a session changes the harness.
2. **Records are experience, not orders.** Check the model, domain and date behind each one. Trust a record less when both the model and the kind of task differ from yours.
3. **Start from an existing diagnosis** when one explains your failure: add an attempt to that problem. Open a new problem only when none fits.
4. **Keep what a record explains.** A gate or rule that blocks you was usually put there for a reason a record names. Do not remove or weaken it without new evidence; prefer adding next to it.
5. **Do not retry a direction that failed** unless something changed (model, data, a new observation). Say what changed in `--why`.
6. **Predict before you change.** `sim attempt` refuses an attempt without `--predict`. Make predictions checkable: which failure stops, which number moves, which case now passes.
7. **Observe after you test.** `sim observe` with what was fixed and what was missed. A prediction that missed is the most useful thing in the memory, not a failure to hide. A result that is fixed with nothing missed closes the problem by itself (`--keep-open` to stop that); a `--note` alone is an interim remark and the attempt keeps waiting. Backfilled attempts (written after the fact) wait in `sim due` like any other until someone checks they still work. The Stop hook reminds the session that recorded an attempt once to observe it; when the effect can only be seen later, observe with `--missed "not seen yet: <what will show it>"` so the next agent knows what to check.
8. **Revise when the evidence says so.** If a later model or task makes an old change wrong, change it and record the new attempt with the reason; mark a reverted one `--reverted`.

## Commands

```bash
sim list [--match FILE] [--all]          # whole memory, compact, under ~4,000 tokens
sim show P-261126-a3f1                   # one problem in full
sim open "root cause in one line" [--domain hooks]       # prints the id; same text = same problem
sim attempt ID --what "change" --why "reason" --files a b --predict "X stops" [--predict ...]
sim observe ID [--attempt N] --fixed "X stopped" --missed "Y still happens" [--note ...] [--reverted]
sim due                                  # attempts still waiting for an observed result
sim close ID --note "why" / sim reopen ID
sim files ID [--attempt N] PATH...         # add files to an attempt (a doc changed with it)
sim gaps [--hours 24]                    # harness files changed recently that no attempt lists
sim roots                                # what the hook watches
```

The author and model are read from `$SIM_AGENT` and `$SIM_MODEL` when set; pass `--by` and `--model` otherwise.

## Hook

`scripts/hook.sh` runs on PreToolUse in Claude Code and Codex. When a tool call writes under a harness root, it adds one reminder with the memory to the agent's context, once per session. It never blocks a tool call, and calls that name no harness path return in a few milliseconds without starting Python. A call counts as a change when it edits or writes a file under a root: Edit/Write, an `apply_patch` (relative paths resolved from the session folder), or a shell command that writes there (redirects, `tee`, `sed -i`, `cp`/`mv`/`rsync` into it, `rm`, `mkdir`, `touch`, git commands that change files, inline scripts (`python3 -c`, a heredoc) that open a harness file for writing, named in the script or on its own command line). Reads never count. Roots default to `~/agent-editor/tools/skills`, `~/.claude/skills`, `~/.agents/skills`, `~/.claude/hooks`, `~/.claude/scripts`, `~/.claude/global-rules.md`, `~/.claude/CLAUDE.md`, `~/.claude/settings.json`, `~/.codex/hooks.json`, `~/.codex/config.toml` and `~/.codex/AGENTS.md`; plus the folder of every script a hook in `~/.claude/settings.json` or `~/.codex/hooks.json` runs, and every plugin installed from a local folder (`sim roots` lists them all; the list is cached and rebuilt when one of those files changes). Set `HARNESS_MEMORY_ROOTS` (colon-separated) to replace them all. Codex runs a new hook only after the user approves it once in an interactive session. `hook.sh stop` runs on Stop: when the session wrote harness files that no attempt from the last 24 hours lists, it names them once and asks the agent to record them (`sim attempt`, or `sim files` when they belong to an attempt it already made). Otherwise, when the session recorded an attempt that still waits, it asks once for `sim observe` (attempts store the session id; markers in `~/.local/state/harness-memory/pending/`). `sim gaps` skips `skills/synced/` (claude.ai's own sync bookkeeping). Per-session markers live in `~/.local/state/harness-memory/seen/` and are deleted after 7 days.

Install (both agents): add to the `PreToolUse` hooks in `~/.claude/settings.json` and `~/.codex/hooks.json`:

```json
{"type": "command", "command": "[ -f \"$HOME/.claude/skills/harness-memory/scripts/hook.sh\" ] || exit 0; sh \"$HOME/.claude/skills/harness-memory/scripts/hook.sh\"", "timeout": 5}
```

and to the `Stop` hooks the same command with `hook.sh stop`.

## Check

```bash
python3 -I scripts/test_sim.py           # PASS line at the end
```

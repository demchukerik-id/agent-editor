---
name: project-cleanup
description: Clean up after any finished piece of work (a project, feature, test run, migration or setup change) so nothing is left half-done, stale or wasteful. Throwaway agent sessions and their files, leftover files, retired systems, duplicated or outdated text, code that can be shorter or cheaper, a restart check and shared memory, in a fixed order with proof for each pass. Use when Erik says "clean up", "cleanup", "is the project fully cleaned up", "remove the test sessions", "detonate the throwaway agents", "consolidate the docs", "make the code shorter / more optimized", "check again if there are more", or when a project reaches its finish step. Not for a single small fix (just do it), and not for deleting the current chat itself (use /detonate-session).
---

# Project cleanup

Leaves a finished piece of work with nothing extra on the PC and nothing stale in its text or code. The passes run in this order because each one changes what the next one sees, and each ends with proof instead of "looks done". Every pass found something real the first time it ran (PC link project, 2026-11-03): a deleted file still installed, three erased projects, a bug that blocked every extension install, a reboot that broke Codex.

## Read first

| Case | Read first | Why |
| --- | --- | --- |
| Throwaway Claude or Codex sessions exist | `references/session-files.md` | A closed session leaves 11 kinds of file behind |
| Doc or code review by a subagent | `references/review-briefs.md` | The two briefs that found real bugs, and what to tell the subagent |
| Want a worked example for a pass | `references/examples.md` | What each pass found on PC link, with the fix |

## 0. Finish before you clean

List every open item (the project log, pending tests, messages waiting for another PC or agent), with a time estimate per item, and record the actual time when each one finishes. Clean only what is finished: an open item's test files and sessions are still in use, and deleting them breaks that item.

## 1. Remove throwaway sessions and everything they made

Ask the agent that made each throwaway session or test folder to remove it, because it knows what its test created. Then check its report yourself.

1. Close each session: `agent-close <pane> --dry-run`, then without `--dry-run`.
2. Delete its files: `python3 -I scripts/session_files.py --cwd <test folder>` lists them; add `--delete` once the list is right.
3. Delete the test folder. Remove the session's trust entry for that folder (`~/.claude.json` or `~/.codex/config.toml`).
4. For shared state the test changed (project lists, layouts, settings), diff it against the copy saved before the test and undo only the test's own change. Copying the saved file back wholesale erases real changes made after the copy was taken.

## 2. Delete leftovers

First check the automatic cleanups (`~/agent-editor/tools/pc-link/memory/auto-cleanup-systems.md`): anything that grows with no row there gets a cleanup built into the code that writes it, and a row.

Look where finished work leaves files behind: scratch and test files, `*.bak` and `*.tmp`, `__pycache__`, message outboxes and inboxes, state files of closed windows or processes, installed copies of files the source removed, backup branches, old reports or pages.

Delete what a rejected idea produced: its mockups, image prompts, generated images, drafts and run logs, wherever they were written (trace folders, Downloads, temp). Nothing uses them once Erik chose another direction, so "it cannot be made again" is no reason to keep them, and no reason to ask. Erik, 2026-11-14: "these things should not be kept when doing a clean up". Keep only the version he approved.

Check every state file named after an id that gets reused: tmux pane ids (`%<N>.json`), process ids, window ids. Those ids restart after a reboot, so a leftover file attaches to a new owner and feeds it wrong data. For each such folder, compare the files with the live owners (`tmux list-panes -a -F '#{pane_id}'`). A dead owner's file is a leftover, and its writer needs a cleanup. For each, keep it only if a pending step still needs it, and say which step. Ask Erik before deleting something that cannot be rebuilt and that is still part of the work or his data: a branch, a published page, a backup. Output of a rejected idea is not that.

## 3. Remove retired systems completely

A tool that is no longer used leaves traces in many places: its scripts, hooks in every agent's settings, shell startup lines, trust entries, sync manifests and docs. Search every config by the tool's name, back up each file, remove all traces in one pass, then check that each file still parses (JSON load, `bash -n`, TOML load). Tell Erik what running chats will notice: they keep old hooks until they restart, and changed hooks may ask him to trust them again.

## 4. Consolidate the text

One subagent condenses the project log into a current-state record (decisions, files, tests, open items; log one line per day) and proposes edits to README, changelog, specs and skills. Brief: `references/review-briefs.md`. Check the facts it changed yourself, apply the edits in a scratch copy and copy them in at once: a live-synced folder publishes a half-edited file. Look for retired names, counts that drifted, and steps for systems that no longer exist.

## 5. Make the code shorter and cheaper

A second subagent reviews the code read-only for bugs, duplication, dead code, and cost per run: processes started, slow file systems, calls into another OS, timeouts shorter than the work they wrap. Brief: `references/review-briefs.md`. Rank its findings by value and risk and give Erik the list. Then:

- Build in a scratch copy when a timer or watcher commits the folder, so it never publishes half-edited code.
- Add one regression test per bug, and compare old against new on real data: same output, measured time.
- Skip a refactor whose risk outweighs its gain, and say so.

## 6. Check a restart

Restart the PC, or at least the environment (`wsl --shutdown`), and confirm everything comes back by itself: sessions, tabs, pins, background jobs. Run it after the last code change of the cleanup: fixes made in step 5 change what comes back, so a restart from before them proves nothing. Services and restore tools start shells that skip the interactive startup file, so a tool can resolve to a different copy than in your terminal. Check what such a shell finds:

```
env -i HOME=$HOME PATH=/usr/bin:/bin bash -lc 'type -P claude codex node bun python3'
```

## 7. Review memory

Read each shared or project memory and ask whether it is still true. Mark the stale ones as update or delete, and let Erik choose.

## Verify

```
python3 -I scripts/session_files.py --cwd <each test folder>
```

PASS looks like: `0 paths` for every test folder, the test folders gone, every pass above with its evidence in the report, and the lessons that apply beyond this project recorded where the next agent reads them.

## Check another agent's cleanup

Every agent that worked on the project cleans its own files, because it knows what it made. Ask each one, and count it only when it has replied. Whether an agent is running shows in its pane's content, not in the pane's command: a pane that reports `bash` can still be a live Codex or Claude session (a lead skipped one that way on 2026-11-14 and reported it gone).

When an agent reports its cleanup done, audit it pass by pass instead of trusting the report:
- run the Verify command
- compare its state folders with the live owners (step 2)
- look for a restart check made after its last fix (step 6)
- make sure every new cleanup has a row in the registry

Send it the gaps with proof, and ask for a fix at the source, not a one-time delete.

When every agent is verified, the lead makes one last pass over the whole project: every file sits in the project folder or is listed as living outside it, no two files say the same thing, the plan or log states the current state and the open items, and the tests still pass after the cleanup edits.

## Gotchas

- Never grep all of `~/.claude/projects` or `~/.codex/sessions` (several GB). Find a session by the `cwd` at the top of its transcript, which is what the script does.
- A tool that writes state while you clean can undo your work: stop it or wait for it.
- Report what you deleted and what you kept, with the reason for each kept item.

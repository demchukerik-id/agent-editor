# Make a skill general

A skill is usually born from one project: an agent did something, Erik liked it, "make this a skill". Copied as is, it only fits that project, and the next agent either skips it or follows steps that do not apply. A general skill keeps the method and moves the case out.

## Contents
- The rules
- The general test
- Before and after

## The rules

1. **Name the job, not the project.** The name, title and description describe the kind of work ("project-cleanup"), so it fires for every task of that kind. Bad: "pc-link-cleanup".
2. **Write for any agent.** Claude and Codex both read `~/agent-editor/tools/skills`. Name commands that work for both (`tmux-bridge`, `agent-close`), not one agent's tool names. Where they differ, give both in one line.
3. **Steps are the method; cases are examples.** SKILL.md says what to do for any instance. What one project found (file names, counts, dates, the incident) goes to `references/examples.md` as a worked example, linked from the routing table. Keep one clause of the incident only where it is the reason for a rule.
4. **No per-PC or per-run values in the method.** No user paths (`/home/<user>`, `C:\Users\<name>`), pane ids (`%12`), session ids, hostnames or branch names. Use `~`, `$HOME`, an environment variable, a placeholder (`<test folder>`), or a lookup command. Values that differ per PC live in `~/agent-editor/tools/pc-link/hosts/<hostname>.env`.
5. **Scripts take arguments.** A script with a project path or name built in fits one project; take it as an argument with a clear usage line.
6. **Keep only what changes behavior.** A rule earns its place if, without it, the next agent would do something worse. Drop history, praise and project trivia. Lessons that apply beyond one project go to `project-run/references/lessons.md`.
7. **Variants get a routing row.** When a step applies to only one kind of case (Codex only, Windows only, an editor extension), put that detail in `references/<case>.md` and add a row to "Read first", instead of an if-chain in the body.

## The general test

Before you finish, read SKILL.md as an agent doing a *different* task of the same kind, on the other PC, as the other agent type. For each step ask: would I do this, with these words and these paths? Rewrite each step that fails or move it to a reference. Then run `scripts/check_skill.py`: its "specific value" warnings point at per-PC values left in the body or scripts.

## Before and after

From the cleanup steps written during the PC link project (2026-11-03):

| Before (one project) | After (general) |
| --- | --- |
| skill section inside project-run, "learned on PC link" in every pass | own skill `project-cleanup`, PC link only in `references/examples.md` |
| "For herdr: two scripts, 12 hooks in settings.json and hooks.json, a .bashrc block..." | "Search every config by the tool's name, back up each file, remove all traces in one pass, then check each file still parses." |
| "copying `.before` back erased three real projects" | "Undo only the test's own change: copying the saved file back wholesale erases real changes made after the copy was taken." |
| 11 file paths typed into the body, with `<id8>` | `scripts/session_files.py --cwd <test folder>` finds them; the list lives in `references/session-files.md` |
| "On 2026-11-03 they found Windows' codex and bun" | "A restore shell can resolve to a different copy of a tool; check what it finds:" plus the command |

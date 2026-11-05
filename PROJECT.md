# Agent Editor source build

Agent: Forge v1.0 · Started: 2026-11-05 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/source-build`

## Start here (for the project agent)

You are Forge v1.0, the agent for this project only. Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

Build Agent Editor from VS Code's source code (VSCodium-style patches, GitHub Actions) so unused features are removed from the code, not hidden, and carry over everything the current repackaged Agent Editor has, with clean, minimal, consolidated code.

## Erik's request (2026-11-05, verbatim parts)

"I want you, plus him, plus a subagent, to do research. Create a plan. Make sure that it's optimized. Check that this is the most optimized way to do it. Build it. Continue checking the system to make sure that the plan is followed accordingly. If there's something new then again, you think: What's the best way to do it? What's the most optimized way to do it? Then build it. Make sure that: the code is clean, the files are consolidated, those that should be consolidated, it's cleaned up, the code is minimal."
Earlier: "what's important is that we already have features that I don't want out of the screen. There might be features in the background ... remove the features that are completely unneeded from the code, which removes them and makes our whole system more optimized."

You are Forge v1.0 (placeholder name; Erik may rename you). Pin yourself with mascot deathcap or chanty (free) and a color no open agent uses (open: Doc Hudson inkcap plum, Gordon morel, Snapper chicken, Roster parasol, Desktop puff).

## Skills you must use (all in ~/agent-skills)

- `project-run`: the whole sequence (restate goal, Q# with defaults, research with parallel subagents, plan with budgets, measured small steps, proof, hardening, final report). Read its `references/lessons.md` first.
- `task-benchmark`: write checks and 1-3 measured numbers BEFORE building (`bench init` in this folder), pass `bench score` gate before saying done.
- `double-check`: independent reviewer rounds and minimization before every "done".
- `project-cleanup`: at the end (files, consolidation, leftovers, shorter code).
- `co-test` later, when the build should reach Erik's other PC (mmh-012).

## Starting point (from Doc Hudson v2.0, owner of the current Agent Editor, pane %29)

Read `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/PROJECT.md` first: it lists every file, decision and test so far. Today Agent Editor is the official VSCodium 1.143.17232 Windows zip, repackaged by `agent-editor/build/package.py` + `build/config.json`: renamed (product.json), unused update URLs removed, built-in extensions added (agent-tabs from ~/browser-claude-bridge/windows/agent-tabs, agent-files from claude code/pinned-buddy/agent-files/extension, snap-dictate from claude code/snap-dictate/extension, agent-roster from agent-editor/roster/extension), renderer scripts baked into workbench.html (agent-borders.js from agent-tabs, agent-editor/renderer/agent-files.js), settings enforced (menu bar hidden, title blank, layout control off, editor actions hidden, telemetry off, updates off), user extensions copied from the old VS Code, shortcuts open the Desktop folder. Installs to %LOCALAPPDATA%\Programs\AgentEditor with robocopy /MIR.

Doc Hudson's draft for the plan (challenge it, do not just copy it):
- D1 Fork VSCodium's build repo (scripts + patches/ + product.json) instead of maintaining a fork of microsoft/vscode: our changes become extra patch files on top of VSCodium's (which already remove telemetry, Microsoft branding and point at Open VSX). Monthly upkeep = bump the upstream tag; a scheduled workflow builds and opens an issue only when a patch fails.
- D2 Build on GitHub Actions windows-latest (Windows cannot be built from WSL); cache node_modules; output the same zip shape the current installer consumes, so `package.py`'s install step (robocopy, settings, shortcuts) is reused. Repo private or public is Erik's call (Q): private free tier is ~1000 Windows minutes/month.
- D3 One patch per removed feature, each tested alone: Copilot/chat, accounts and Settings Sync, Search view, Source Control view, Run/Debug, Testing, Timeline/Outline, Getting Started/Welcome, minimap and breadcrumbs, gear-menu items Tasks/Snippets/Command Palette. Erik's earlier answers: menu bar removed, command palette menu entry removed (ask whether its Ctrl+Shift+P stays), keep Theme, Keyboard Shortcuts, Extensions, Settings, Profile. The built-in extension trim (extra languages, debugger, git/github, Microsoft auth, npm/gulp/grunt/jake, notebooks, mermaid, tunnels, unused themes, emmet) is listed under Open items in agent-editor/PROJECT.md.
- D4 Terminal drag: VS Code re-fits a terminal on every resize when its normal buffer is under 200 lines (`_0i` resize debouncer, threshold `buffer.normal.length<200`); tmux tabs always hit that. A patch can throttle width re-fits to ~100 ms during a drag (Erik wants smoother dragging but rejected "only when you let go").
- D5 Renderer scripts (agent-borders.js, agent-files.js) and the pinned header could become real workbench code; only do it if it makes things simpler, not just "more proper".
- D6 Own icon in the exe (today it is VSCodium's).
- D7 Keep the current repackaged build working until the source build passes every check, then retire package.py's download/stage parts and delete what is dead.

Research split Erik asked for ("you, plus him, plus a subagent"):
- R1 Doc Hudson: map every piece of the current setup to where it goes in a source build (writes docs/research/carry-over.md in this folder).
- R2 you: VSCodium build pipeline in practice (its GitHub workflows, Windows build time, caching, minutes, artifact, signing optional), patch layout and upkeep.
- R3 your subagent: how to remove each D3 feature from source cleanly (workbench.common.main.ts / desktop.main.ts contrib imports, what VSCodium already strips, what breaks), plus the D4 patch location and size.

Baselines to measure before changing anything: cold start (Agent Editor log), idle memory with the usual tabs (was 1037 MB with 5 agent tabs), install size, build time.

Rules on Erik's PC: never write into the installed app folder by hand; installing closes his editor ~30 s, so coordinate with Doc Hudson (%29) or ask Erik; test in throwaway copies (own --user-data-dir and --extensions-dir, agent-tabs pointed at a temp queue, debug port other than 9334 which another tool uses); tests touch only what they create; creating a GitHub repo or pushing needs Erik's OK; no commits unless Erik asks. Every report: what changed, how small (files, lines), how it was tested, with numbers.

## Questions and answers

- Erik 2026-11-05: GitHub repo private. Agent Editor is to be distributed to many, very different users (plan distribution, first-run setup, signing, updates, no Erik-specific defaults).

- Q0 (Erik via Doc Hudson, 2026-11-05): GitHub repo private. Scope raised: Agent Editor ships to many different users. Own name and icon everywhere, MIT notices kept, nothing proprietary bundled (Claude Code, unlicensed themes/icons stay user-installed), code signing, an updater, a public download channel, a first-run setup of the Ubuntu side, no Erik-specific paths or defaults in the shipped app. Build only on release tags, with caching.
- Q1 platforms: Windows x64 only for now (Erik 2026-11-05).
- Q2 price: free for now.
- Q3 signing: not answered; default unsigned test builds, signing decided before public release.
- Q4 public downloads: not answered; default later, separate public releases repo.
- Q5 Ctrl+Shift+P keeps working when the gear-menu entry is removed: yes.
- Q6 name: not answered; default keep "Agent Editor", trademark check before public release.
- Q8 Find in Files (Ctrl+Shift+F) goes with the Search view: OK (Erik 2026-11-05: "make decisions which you think fit the best").
- Q9 git change marks in the editor margin go with Source Control: OK (same answer).
- Q10 icon: Forge designs it (same answer).
- Q11 local compile check in WSL before CI: yes, low priority, memory capped (same answer).
- Q7 scope: "just do the current setup of what we have right now", Erik adds features later. First milestone = source build equal to today's Agent Editor minus removed features; first-run setup ships the current agent tools.

## Decisions

- D1 (proposed): wrapper repo, not a fork. Our workflow checks out VSCodium at a pinned tag, copies our patches into its `patches/user/`, merges our product.json overlay, sets name env vars, runs VSCodium's own build scripts. Upkeep = bump one tag. See docs/research/pipeline.md.

## Plan

- Architecture: a private wrapper repo (this folder, git) holding only our parts: `patches/` (applied through VSCodium's `patches/user/` slot, diffed against the tree after VSCodium's patches), a `product.json` overlay, icons, one workflow, the install script. The workflow checks out VSCodium at a pinned tag and runs its own `build.sh` + `build/windows/package.sh`. Lost: forking VSCodium (merge their master every release); forking microsoft/vscode (monthly conflicts, telemetry/branding work VSCodium already does).
- Removal (docs/research/removal-map.md, verified: Ctrl+P injects chat services, so chat core stays):
  - remove from code: 9 chat side contribs, Settings Sync/Edit Sessions UI, Search view (Ctrl+P, @, # stay), Source Control view, Run/Debug + Testing (null services as in Microsoft's own Agents window), Timeline + Outline views, Getting Started/walkthroughs, gear items Command Palette/Tasks/Snippets (commands and keys stay).
  - default-off by patch: minimap, breadcrumbs, menu bar, Accounts icon (removal would conflict with VSCodium's font patch every release).
  - excluded built-in extensions (~62 MB): git, git-base, github, github-authentication, microsoft-authentication, merge-conflict, debug extensions, js-debug, mermaid, extra languages, unused themes, emmet, notebooks, npm/gulp/grunt/jake, tunnels.
  - terminal: 100 ms throttle of resizes during a drag for every terminal (replaces agent-tabs' 200 blank lines).
- Built-in agent extensions and renderer scripts (C4, C5): the install step adds them from their local sources, as package.py does today. They move into the artifact before public release (Q4).
- Order: (1) repo skeleton + product overlay + patches, (2) apply and compile locally in WSL (free, catches errors before CI minutes), (3) one CI build, (4) throwaway install tests and numbers, (5) install for Erik with Doc Hudson, (6) retire package.py download/stage, delete the blank-line hack, cleanup.
- Budget: CI ~31 Windows min per build (VSCodium measured 13.5 compile + 17.3 package), only on tag or manual run, target under 45; weekly patch check on ubuntu ~3 min. Nothing new runs on Erik's PC while idle. Local WSL checkout ~3-5 GB in `~/agent-editor-build/`, deleted after the build is green.
- Tests: `tools/measure.ps1` (startup, idle memory, throwaway profile), extension host and renderer logs for missing services, throwaway agent tab via temp queue, Ctrl+P and Ctrl+Shift+P, WSL folder, Claude Code panel, real install with Erik's settings md5-checked.
- Benchmarks: BENCH.json, B1-B15, M1 startup 1127 -> 1000 ms, M2 idle memory 862 -> 750 MB, M3 install 621 -> 560 MB (targets are estimates from the removed module and extension counts).

## Files outside this folder

Anything this project put elsewhere (symlinks, configs, installed copies), so cleanup and other PCs can find it.

-

## Test results

| Rung | Result | Numbers |
| --- | --- | --- |

## Open items

-

## Log

- 2026-11-05: project started. Pinned (deathcap, steel). R1 carry-over.md by Doc Hudson, R2 pipeline.md by Forge, R3 removal-map.md subagent running.
- 2026-11-05: R3 removal-map.md done (subagent), 2 draft patches in `~/agent-editor-build/research-src/`. Baseline with tools/measure.ps1 on the installed repackage: startup median 1127 ms (1054-1288, 5 runs), idle 862 MB / 7 processes. Note: `--prof-append-timers` makes the app quit after writing, so memory is measured in a separate run.
- 2026-11-05: live Agent Editor right now: 19 processes, 2349 MB private memory (not the clean 5-tab baseline; the like-for-like baseline is measured on a throwaway copy). Logs show services for features we drop still start: editSessions, userDataSync, remoteTunnelService, mcpGateway.
- 2026-11-05: baseline install size 621 MB (built-in extensions 101 MB, 99 folders).

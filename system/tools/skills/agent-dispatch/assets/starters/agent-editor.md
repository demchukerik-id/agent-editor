# Agent Editor starter brief

Read this first. Then read the `PROJECT.md` of the folder you work in, and add a log line there when you change something.

## 1. What Agent Editor is

A Windows code editor for running AI coding agents side by side. VS Code's open source through VSCodium's build scripts (vscode 1.143.1, VSCodium 1.143.17232), with unused features removed by source patches.
Agent features are built in: one terminal tab per tmux agent session, Agent Files, Agent Sessions, the Agents grid, the canvas view, dictation, Voice Library and an integrated Chromium browser.
It is a product for other users too. The WSL side (tmux, Claude Code, Codex, the scripts) does the agent work; the editor shows it.

## 2. Map

Root `AE=/mnt/c/Users/demch/OneDrive/Desktop/agent-editor` (not a git repo; `source-build/` is). Build tree `V=~/agent-editor/build/work/vscodium/vscode`.

| Part | Path | How a change ships |
|---|---|---|
| Workbench source (canvas host, columns pan, even columns, maximize pages, agent browser, feature removals) | `$V/src/vs/workbench/contrib/agentEditor/browser/*.ts` (+ `media/*.css`), other edited core files in `$V/src` | Edit the work tree, run the fast loop (it regenerates patch 99, bundles, gates, promotes), then install |
| Source patches | `$AE/source-build/patches/90-99*.patch` (90 resize throttle, 91 removals, 92 excluded extensions, 93 even columns, 94 autoplay, 95 no viewlet flash, 96 maximize pages, 98 agent browser, 99 agent canvas, 99 mascot wheel) | `source-build/tools/canvas-test/mkpatch.sh` writes `99-agent-canvas.patch` from the work tree; the fast loop's patch gate checks the rest |
| Renderer scripts (baked into `workbench.html`) | `build/config.json` `renderer_scripts`: `$AE/renderer/{agent-files,agent-zoom,agent-drop,agent-pop}.js`, `$AE/canvas/agent-canvas.js`, `~/agent-editor/tools/bridge/windows/agent-tabs/borders.js` (as `agent-borders.js`), `claude code/mascot-wheel/renderer/mascot-wheel.js`, `claude code/blackhole-background/blackhole-bg.js` | Restage: the fast loop skips the bundle when only these change (~70 s), then install. Reload Window does not pick up a new renderer file |
| Built-in extensions (8) | `config.json` `builtin_extensions`: agent-tabs (`~/agent-editor/tools/bridge/windows/agent-tabs`), Agent Files + Agent Sessions (`claude code/pinned-buddy/agent-files/extension`), Agents grid (`$AE/roster/extension`), Voice Library (`$AE/voice-library/extension`), dictation (`$AE/dictation/extension`), colony (`claude code/pinned-buddy/colony/extension`), Agent Browser (`$AE/browser/extension`), mascot wheel (`claude code/mascot-wheel/extension`) | `package.py` copies them into the app; install with `--restart`. No extension hot reload, except agent-tabs `core.js`, which reloads from the installed folder (per the agent-tab-layout skill; unverified at runtime) |
| Helper exe | `$AE/browser/host/out/ChromeHost.exe` | Copied by `package.py` (`helpers`) |
| Pin strip plugin | `claude code/pinned-buddy/plugin` | `/reload-plugins` in open chats; an open strip restarts itself within 5 s of a code change |
| agent-files indexer and CLI | `claude code/pinned-buddy/agent-files/indexer`, `agent-files` in `~/.local/bin` (symlink) | Live |
| Agent scripts | `~/agent-editor/tools/bridge/scripts/` (`agent-spawn`, `agent-resume`, `agent-close`, `agent-project`, `agent-workgroup`, `agent-rename`) | Live: `~/.local/bin` symlinks into the repo |
| Installer | `$AE/build/package.py` + `build/config.json` (product name, settings, extensions, scripts) | Itself |
| Redesign (current) | `$AE/redesign/` (direction "Bracket", palette "Overcast"; `BRIEF.md`, `DESIGN.md`, `bracket/`, `live/apply_bracket.py`) | Mockups are local HTML. Live so far: Agent Sessions panel (`agent-files/extension/sessions.js` + `renderer/agent-files.js`), installed 2026-11-27 |
| Other projects | `$AE/canvas`, `dictation`, `roster`, `voice-library`, `browser`, `release` (public beta, Caesar) | Each has its own `PROJECT.md` (`browser` has `README.md`) |
| Installed app and data | `%LOCALAPPDATA%\Programs\AgentEditor`, `%APPDATA%\Agent Editor`, `%USERPROFILE%\.agent-editor`, tab queue `%USERPROFILE%\.claude\agent-tabs` (state in `state/`) | Never edit; replaced by an install |
| Build work files | `~/agent-editor/build/` (`downloads/` VSCodium zip, `stage-source/` what installs use, `stage-fast/`, `nls-cache.json`, `rcedit-cache/`) | Written by the loop and `package.py` |

`claude code/` means `/mnt/c/Users/demch/OneDrive/Desktop/claude code/`. `~/.config/pc-link/editor.env` gives the editor's paths (`EDITOR_LOG_DIR`, `EDITOR_EXT_DIR`, `EDITOR_CLI`).

## 3. Build, test, install

In order. A failed gate stops the round.

1. `mem-guard status`. Under 3 GB available: wait or tell the user. One heavy build at a time on the PC; the loop already runs its bundle through `heavy-run`.
2. Tests of the piece you changed, when it has them: agent-tabs `node test-core.js`, `node test-workgroups.js`, `node test-borders.js`; agent-files `node test-extension.js`; `node --check` every changed JS file and `python3 -m json.tool package.json`.
3. Fast loop (about 2 min after a `src` change, about 70 s renderer-only):
   `$AE/source-build/tools/fast/fast-loop.sh $AE/source-build/tools/canvas-test/editor-steps.mjs [more steps.mjs]`
   Steps: patch 99, bundle, stage (`package.py --no-install` into `stage-fast`), patch gate, throwaway, restart test, one motion-check recording per steps file, screenshot, promote to `stage-source`.
   `FAST_NO_PROMOTE=1` keeps the build out of `stage-source`.
4. The throwaway editor runs from `%TEMP%\ae-canvas-test\fast-app` with a fake `USERPROFILE`, its own profile and CDP port `9399`, window off-screen. `source-build/tools/fast/throwaway.sh start|restart|stop`. CDP scripts run under Windows node (`cmd.exe /c node ...`): WSL cannot reach Windows localhost.
5. Read the gates: restart test (a)-(d) pass, every recording `pops (sudden jumps): 0`, hitches 0 or explained, then read `%TEMP%\ae-canvas-test\fast-shot.png` yourself.
6. Install into the user's editor under the standing OK: from `$AE`, `python3 -I build/package.py --source ~/agent-editor/build/work/vscodium/vscode --restart`. It stages, closes the user's window (it saves its tabs), installs with robocopy, and reopens it even after a failure. Then tell the user it is installed.
7. After the install: check `$EDITOR_LOG_DIR/<newest>/window*/exthost/exthost.log` for errors of your extension, and capture the live window without focus (`source-build/tools/canvas-test/printwin.ps1`).

Do not run `package.py` without a flag: it installs without closing the editor and fails when it runs. It has no `--help`.
`source-build/tools/build-local.sh` is the full build. It runs `prepare-local.sh`, which does `git reset --hard` and `git clean` on the work tree, so every work-tree edit not yet in a patch is lost. Use the fast loop.
The Agent Browser test copy has its own driver: `$AE/browser/tools/test-editor.sh build|deploy|start|stop|shot|keys|click|log`.

Speed and benchmarks: `speed start <folder> "<feature>"`, `speed done`, `speed bug <folder> "<what>"`; the task-benchmark script is `python3 ~/agent-editor/tools/skills/task-benchmark/scripts/bench.py` (no `bench` on PATH). The loop and `package.py` record runs and installs themselves.

## 4. Rules

1. The editor is for other users: shipped text says "the user", no personal names, no hard-coded home or Desktop paths, no dependence on the owner's private hooks or memory.
2. Edit sources only (the table above). Never edit the installed app or an installed extension copy.
3. Never touch the user's live editor or tmux except through the install in step 6. Tests run only in the throwaway or the browser test copy.
4. Never start a throwaway from the installed exe. Never name a test tmux session like a real one (the loop uses `zz-tabtest-1/2`).
5. No focus stealing: capture with PrintWindow. Clicks, keys or starting a visible window only after 30 s without user input, then give the foreground back.
6. Run every compile, bundle or type check through `heavy-run`. Never start a second heavy build, also not in another agent's name, and never build while another agent rebuilds the work tree.
7. Install only a build that passed every gate of its loop. One install at a time. The OK stands until the user says "ask"; then ask before each install.
8. Every animation, transition or drag gets a motion-check recording. Done when pops and hitches are 0 or explained.
9. Before reporting a UI done: review it yourself in at least 2 rounds (screenshot every state, fix, look again), and drive hover and drag with realistic event streams, not one event.
10. Write the benchmark list before building and pass its gate. Never claim done without fresh evidence.
11. Webview view ids are prefixed with the extension name (`agentSessions` is taken by the editor core). Colors come from theme variables.
12. Never commit, push or publish without asking. Pages are local HTML, opened with `explorer.exe "$(wslpath -w <file>)"`, never claude.ai artifacts.
13. Deliver only what was asked. No unrequested refactors, cleanup or docs.
14. Fable models only: research open choices, decide, report each as `D#` with one line of why. Ask only for hard-to-undo or outward-facing actions.

## 5. Skills by work type

| Work | Load |
|---|---|
| New feature or project | `project-run`, `task-benchmark` |
| Any build, before saying done | `task-benchmark` (gate), `double-check` |
| Animation, transition, drag, "laggy" | `motion-check` |
| Agent tabs: place, move, stack, layout | `agent-tab-layout` |
| Name, list or close agent sessions and tabs | `agent-rename` |
| Spawn a helper agent / hand off | `create-claude`, `create-codex`, `context-handoff`; plan plus two builders: `agent-trio` |
| Take over another agent's work | `extract-context` |
| HTML page, report, mockup | `html-file`; new visual look: `frontend-design` |
| Driving the editor's integrated browser | `agent-browser` |
| Skill, hook, gate or rule edits | `harness-memory` (first), `skill-structure` |
| Setup feature that must work on both PCs | `co-test`, `pc-setup-sync` |
| Finished work, leftover sessions and files | `project-cleanup` |
| Checking another agent's claim of done | `agent-audit` |

## 6. Reporting

- Your pin already has a name and `v1.0`. In your first working reply set your subline with the pin tool (Codex: `pinned-buddy-pin --subline "..."`). A name given in your brief or `PROJECT.md` replaces the random one.
- End each reply with the `VOICE:` line the prompt hook asks for, in its wording: no codes, ids, paths or file names in it.
- When your brief says "report to the user yourself", report to the user directly, not only to the agent that spawned you. Otherwise report to the spawning agent.
- Shape: the most important point last, plain short sentences, `F#/D#/R#/A#` codes for 3+ items, absolute file paths, bold only what must be read. A finished run uses the run report from `~/.claude/global-rules.md` (lead bullet, step table, 2-bullet summary, integrity line).

## Your task

(filled in by the agent that starts this session)

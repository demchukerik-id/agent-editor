# Agent Editor portability audit

Date: 2026-11-09. Read-only audit of the sources behind Erik's running setup (Windows user `demch`, WSL user `demch`, default distro Ubuntu 24.04). Nothing was run, installed or tested. Secrets were not opened (`~/.config/api-keys` skipped).

Paths: `AE` = `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor`, `CC` = `/mnt/c/Users/demch/OneDrive/Desktop/claude code`, `BCB` = `/home/demch/browser-claude-bridge`.

## 1. Component inventory

Class: CORE = tabs open/restore, files and sessions panel, agents grid, pins, spawn/rename/close. OPT = optional add-on. PERS = Erik-only.

### 1a. Windows side (inside the app)

| ID | Piece | Source | Does | Depends on | Class |
| --- | --- | --- | --- | --- | --- |
| C1 | Editor shell | `AE/source-build` (7 patches, branding), `AE/build/package.py`, `AE/build/config.json` | VS Code OSS 1.143.1 via VSCodium 1.143.17232, features removed, name and icon | Build needs WSL, nvm node 24.18, `~/agent-editor-build` (several GB), VSCodium release zip, `powershell.exe`, `robocopy`, `rcedit.exe` | CORE |
| C2 | agent-tabs extension | `BCB/windows/agent-tabs` (`core.js` 672, `workgroups.js` 280, `borders.js` 177 lines) | Opens a terminal tab per tmux session from a queue folder, saves and restores layout, work groups, project outlines | `wsl.exe`, tmux in the default distro, `all setup-restore` and `agent-freeze` in WSL `~/.local/bin`; contributes a view into agent-files' container | CORE |
| C3 | agent-files extension (Agent Files + Agent Sessions) | `CC/pinned-buddy/agent-files/extension` (`extension.js` 692, `sessions.js` 944) | Shows files each agent wrote and the sessions list from JSON the WSL indexer writes | `wsl.exe` -> `~/.local/bin/agent-files`, `agent-drop`, `voice` (volume slider); reads `%USERPROFILE%\.claude\agent-files` | CORE |
| C4 | agent-roster extension ("Agents" grid) | `AE/roster/extension` (`roster.py`, `roster.html`, 6 mp3) | Mascot card per pinned agent, grid and treemap views | `wsl.exe -e python3 -I roster.py`, which imports pinned-buddy `sessions.py` from a hard-coded path; `agent-resume` | CORE |
| C5 | Renderer scripts | `AE/renderer/agent-files.js`, `agent-zoom.js`, `agent-drop.js`, `BCB/windows/agent-tabs/borders.js` | Baked into `workbench.html`: panel zoom, smooth group zoom, card drop, outlines | Workbench DOM class names of this exact VS Code version | CORE |
| C6 | voice-library extension | `AE/voice-library/extension` (`vl.py`, `vl.html`) | Page to list, sample and assign ElevenLabs voices; voice-finding agent | `wsl.exe` python3, `agent-voice` CLI, ElevenLabs key, headless `claude -p` (Haiku) | OPT |
| C7 | dictations extension + `dictd.exe` + speech server | `AE/dictation/extension` (`dictd.cs`, `dictd.exe` 27 KB, `server/dictation_server.py`) | Hotkey or finger-snap dictation, local Whisper, Haiku cleanup, paste | .NET Framework 4, Windows Python 3.12 venv at `%LOCALAPPDATA%\agent-dictation\venv` (2.2 GB) with faster-whisper, model 1.6 GB, NVIDIA CUDA GPU, `wsl.exe` claude/codex for cleanup, port 47613, a mic matched by name (RØDE) | OPT |
| C8 | User extensions (not shipped) | `%USERPROFILE%\.agent-editor\extensions` | Claude Code extension 2.1.318, image-paste-wsl, Burgundy Cream and 9 other themes, 2 icon themes | Copied from Erik's VS Code, not downloaded | PERS (Claude Code ext is user-installed) |

### 1b. WSL side

| ID | Piece | Source | Does | Depends on | Class |
| --- | --- | --- | --- | --- | --- |
| W1 | agent-spawn, agent-resume, agent-rename, agent-close, agent-project, agent-workgroup, agent-freeze, `_winenv.sh` | `BCB/scripts/` (symlinked from `~/.local/bin`) | Start, resume, rename, close agents and ask the editor for tabs | bash, python3, tmux, `cmd.exe`, `wslpath`, `powershell.exe` (agent-close), `tmux-bridge`, `claude` / `codex` on PATH, cgroup v2 + systemd (agent-freeze) | CORE |
| W2 | agent-reaper (cron, every 5 min) | `BCB/scripts/agent-reaper` | Closes agent sessions that have had no editor tab for 10 min | cron, `flock`, agent-tabs state files, `/mnt/c/Users/*/.claude/...` glob | CORE-adjacent (ships off by default) |
| W3 | setup-restore (`cld`, `cdx`, `all`, `setup-restore watch`) | `CC/cld-commands/setup-restore/setup.py` | Snapshots tmux sessions + chat ids every minute, restores after reboot | python3, tmux, `cmd.exe`, `~/.claude/sessions`, `~/.codex/sessions`, `~/.config/pc-link/editor.env` | CORE (restore) |
| W4 | pinned-buddy plugin + strip + MCP `pin` tool | `CC/pinned-buddy/plugin` (`register.tsx`, `sprites.ts`, `strip/strip.py`, `bin/pinned-buddy-pin`, `-note`) | Mascot pin pane above each chat, message box, `pin` tool | Claude Code plugin `modules` API (`import ... from 'claude-code'`), tmux mouse on, python3, Bun (Codex pins), `clip.exe`, `explorer.exe` | CORE |
| W5 | agent-files indexer | `CC/pinned-buddy/agent-files/indexer` (`agent_files.py` 2673, `sessions.py` 1047 lines), `prompt-hook.sh`, `compact-hook.sh`, `agent-files/tmux.conf` | Parses Claude and Codex transcripts, writes the JSON the panels read | python3 stdlib only, transcript formats of Claude Code 2.1.3xx and Codex 0.166, `~/.config/agent-files/out` | CORE |
| W6 | agent-drop | `CC/agent-lifecycle/bin/agent-drop` | Opens a dropped agent card as a tab | agent-spawn, agent-resume | CORE |
| W7 | tmux config | `~/.tmux.conf` (pc-link shared), `~/.smux/tmux.conf`, `~/.config/tmux/tmux.conf` | Titles = session name, focus events, mouse, setup-restore watcher, Alt+B | tmux 3.4+; 2 hard-coded `demch` paths | CORE |
| W8 | smux `tmux-bridge` | `~/.smux/bin` (third party, ShawnPana/smux, not in git here) | Agent-to-agent messaging between panes | bash, tmux | CORE (spawn handoff) |
| W9 | Claude hooks | `~/.claude/settings.json` hooks, `~/.claude/hooks/agent-peer-intro.sh`, `comm-contract.sh` | Peer intro at spawn, indexer triggers, status, voice, proof gate, Slack skill load | python3, the scripts they call | peer-intro + indexer hooks CORE; rest OPT/PERS |
| W10 | Codex hooks | `~/.codex/hooks.json`, `[features] hooks=true` and `[hooks.state]` trust hashes in `~/.codex/config.toml` | Same roles for Codex, plus pin attach/detach | Bun, per-hook trust inside Codex (`/hooks`) | CORE for Codex users |
| W11 | tmax `agent_status.py` | `~/.local/share/tmax/` (copied from `~/tmax`, third party theo-kirby/tmax) | Sets `@tmax-agent` working/waiting on panes | python3; only agent-freeze reads it | OPT (needed only for paused hidden groups) |
| W12 | Slash commands | `BCB/commands/` -> `~/.claude/commands` (`create-claude`, `create-codex`, `create-work-group`, `claim-group`) | Spawn agents and work groups from a chat | W1 | CORE |
| W13 | agent-voice + voice-box plugin | `CC/agent-voice` (symlink `~/agent-voice`), `~/.claude/scripts/agent-voice`, `agent-voice-player.ps1` | Speaks each agent's `VOICE:` line | ElevenLabs key, `powershell.exe` player, ffmpeg, Start menu shortcut Ctrl+Alt+M | OPT |
| W14 | browser-claude-bridge (server, CDP daemon, 25 bridge scripts, watchdog) | `BCB/server`, `daemon`, `scripts/bridge-*`, `windows/*.ps1` | tmux <-> Claude-for-Chrome panels | Chrome with debug ports 9222/9333/9334, server port 7777, token file `~/.config/claude-web-bridge/token`, 1Password for bridge-login | OPT |
| W15 | remote-bridge | `CC/remote-bridge` | Messages between Erik's two PCs | Peer host config (31 `mmh` hits) | PERS |
| W16 | pc-link | `~/pc-link` | Syncs dotfiles, memory, skills between two PCs; writes `editor.env` | Frozen 2026-11-06; private GitHub repo | PERS |
| W17 | agent-panel, detonate-session, agent-audit (2 cron lines + Stop hook) | `CC/agent-panel`, `CC/detonate-session`, `~/agent-editor/tools/skills/agent-audit` | Browser panel hub, session delete, proof gate | Various | OPT |
| W18 | WSL keepalive scheduled task | `BCB/windows/install-wsl-keepalive.ps1` | Keeps one hidden `wsl.exe` so WSL (and tmux) does not stop 15 s after the editor closes | Windows Task Scheduler | CORE (restore after editor close) |

### 1c. Skills (`~/agent-skills`, linked into `~/.claude/skills` and `~/.agents/skills`)

| Group | Skills | Class |
| --- | --- | --- |
| Editor operation | agent-rename (rename/list/close tabs), agent-tab-layout (place tabs), smux (pane messaging), extract-context, context-handoff, memory-used | CORE-adjacent; all name Erik or his PCs (22, 18, 3, 7, 14 hits) |
| Working method | project-run, task-benchmark, double-check, project-cleanup, skill-structure, agent-audit, co-test, pc-setup-sync | OPT, heavily personal (project-run 99, task-benchmark 94 Erik/PC hits) |
| Output styles | html-file (MMH design), frontend-design, annotated-diagrams, explainer-figure, archify, boxed-md-style, handoff | OPT / PERS |
| Browser | browser-agent/bridge-fix (fixed pane %7), bridge-image, browser-claude-bridge, browser-login | OPT, PERS parts |
| Business | jev-suite (jev, Canada Post, FedEx invoices and disputes, inventory mismatch, ChatGPT plugins), message-corrections, topaz-upscale, composio-cli | PERS |

## 2. Hard-coded assumptions

Counts in code files (docs, notes, tests, `*.md`, AUDIT/BENCH excluded). `Erik` hits are mostly comments.

| Component | demch | OneDrive | /mnt/c/Users | /home/x | mmh | Erik | Other |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| build (`package.py`, `config.json`) | 7 | 9 | 7 | 0 | 0 | 8 | Desktop as workspace, `Erik.AgentEditor` app id |
| roster extension | 3 | 2 | 2 | 0 | 0 | 1 | |
| Claude `settings.json` + hooks | 9 | 4 | 6 | 3 | 0 | 0 | 2 directory marketplaces |
| Codex `hooks.json` | 10 | 9 | 9 | 1 | 0 | 0 | trust hashes keyed to `/home/demch/.codex/hooks.json` |
| `~/.tmux.conf` | 2 | 1 | 2 | 0 | 0 | 0 | |
| `~/.config/pc-link/editor.env` | 5 | 0 | 5 | 0 | 0 | 0 | whole file is per-PC |
| agent scripts (W1, W2) | 0 | 0 | 4 | 0 | 0 | 8 | `/mnt/c` = drive C assumed |
| setup-restore | 0 | 0 | 1 | 0 | 0 | 0 | |
| agent-tabs | 0 | 0 | 0 | 0 | 1 | 6 | default distro assumed on restore |
| agent-files ext / indexer / plugin | 0 | 0 | 0 | 0 | 1 | 8 | plugin author "Erik" |
| dictation | 0 | 0 | 0 | 0 | 0 | 13 | port 47613, mic name, `cuda`, glossary of Erik's words |
| voice-library | 0 | 0 | 0 | 0 | 0 | 3 | agent prompt names Erik |
| agent-voice | 0 | 0 | 0 | 1 | 1 | 15 | |
| browser bridge (non-agent scripts) | 0 | 1 | 2 | 0 | 0 | 0 | ports 7777, 9222, 9333, 9334 |
| remote-bridge | 8 | 3 | 1 | 0 | 31 | 10 | `Ubuntu-24`, `desktop-fpco25a` x4 |
| `~/.local/bin` symlinks | 12 of 60 point into `/mnt/c/Users/demch/OneDrive/Desktop/claude code/...` | | | | | | |

No source names `Ubuntu-24.04` except remote-bridge. No CORE code holds a fixed pane id (bridge-fix skill names pane %7).

Top 20 lines:

| # | File:line | What breaks |
| --- | --- | --- |
| H1 | `AE/roster/extension/roster.py:18` | `INDEXER = '/mnt/c/Users/demch/OneDrive/Desktop/claude code/pinned-buddy/agent-files/indexer'`: Agents grid fails on import on any other PC |
| H2 | `AE/roster/extension/roster.py:24` | `DAYS = '/mnt/c/Users/demch/.claude/agent-files/sessions'`: Space view empty |
| H3 | `AE/build/config.json:31-40,55-61` | 4 of 5 `builtin_extensions` sources are `demch/OneDrive` paths; the build runs only on this PC |
| H4 | `AE/build/config.json:48` | `"open_folder": "{USERPROFILE}\\OneDrive\\Desktop"`: shortcut opens a folder that may not exist; tab restore is keyed to the open folder |
| H5 | `AE/build/config.json:10` | `"win32AppUserModelId": "Erik.AgentEditor"`, and no `win32x64AppId` (removed at `:23`) for a real installer |
| H6 | `~/.tmux.conf:14` | Alt+B writes to `/mnt/c/Users/demch/.claude/agent-tabs/` |
| H7 | `~/.tmux.conf:15` | `source-file -q '/mnt/c/Users/demch/OneDrive/Desktop/claude code/pinned-buddy/agent-files/tmux.conf'`: without it the focus hook is missing and Agent Files does not follow the active tab |
| H8 | `~/.claude/settings.json` hooks `UserPromptSubmit`, `PreCompact` | `sh '/mnt/c/Users/demch/OneDrive/Desktop/claude code/pinned-buddy/agent-files/indexer/prompt-hook.sh'` (written by `CC/pinned-buddy/install.sh:11-12` from the repo's location, so the repo folder is the install) |
| H9 | `~/.claude/settings.json` `extraKnownMarketplaces.pinned-buddy` | `"path": "/mnt/c/Users/demch/OneDrive/Desktop/claude code/pinned-buddy"`; same for `agent-voice` at `/home/demch/agent-voice` |
| H10 | `~/.claude/settings.json` hook `SessionStart` | `bash '/home/demch/.claude/hooks/agent-peer-intro.sh'` absolute home |
| H11 | `~/.codex/hooks.json` `SessionStart`/`SessionEnd`/`Stop`/`PostCompact` | 6 commands with `demch/OneDrive` paths to `pinned-buddy-pin` and `agent_files.py` |
| H12 | `~/.codex/config.toml` `[hooks.state."/home/demch/.codex/hooks.json:..."]` | Trust is per user path and hash; a stranger must approve each hook in Codex |
| H13 | `BCB/windows/agent-tabs/core.js:108` | `agentTerminal(s, col)` on restore passes no distro; `core.js:351` and `workgroups.js:50,60` call `wsl.exe -e ...` with no `-d`: everything except a fresh spawn uses the default distro |
| H14 | `BCB/windows/agent-tabs/core.js:351` | `wsl.exe -e bash -lc 'all setup-restore'`: needs `all` on the login PATH |
| H15 | `BCB/scripts/_winenv.sh:16-17` | Editor identity comes from `~/.config/pc-link/editor.env`; without it scripts say and target "VS Code" |
| H16 | `BCB/scripts/agent-reaper:312,326`, `agent-freeze:210` | `Path("/mnt/c/Users").glob("*/.claude/...")`: Windows profile must be on C: under `\Users` |
| H17 | `CC/cld-commands/setup-restore/setup.py:48` | Fallback `"/mnt/c/Users/" + $USER` assumes WSL user = Windows user |
| H18 | `AE/dictation/extension/server/dictation_server.py:57` | `WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")`: no NVIDIA GPU, no dictation; `:22` glossary is Erik's vocabulary; `:12` port 47613 |
| H19 | `AE/dictation/extension/dictd.cs:253-259` (`FindMic`, mic chosen by `--mic NAME-PART`, `:3`) | Opens only a mic whose name matches the RØDE, never the default device |
| H20 | `AE/roster/extension/roster.html:56` | `GENERIC = new Set(['demch', 'Desktop', 'OneDrive', 'claude code', 'Users', ''])` for project naming |

Also: `AE/voice-library/extension/vl.py:36` and `dictation_server.py:94,194` pin model ids (`claude-haiku-5-5`, `gpt-6-luna`); `vl.py:286` system prompt says "You help Erik".

## 3. Third-party services and keys

| Service | Used by | Key location (not read) | Missing key | Class |
| --- | --- | --- | --- | --- |
| Anthropic login (Claude Code) | every Claude agent tab, voice-library agent, dictation cleanup | Claude Code's own login in WSL | No agent runs; `agent-spawn` exits `'claude' not on PATH` or Claude asks to log in inside the tab | breaks CORE |
| OpenAI login (Codex) | Codex tabs, dictation fallback | Codex's own login | Claude-only use works; `/create-codex` fails | works without |
| ElevenLabs | agent-voice, voice-library | `~/.config/api-keys/elevenlabs.env` (IP-restricted key) | agent-voice stays silent (`bin/agent-voice:856`); Voice Library page shows a load error | degrades (voice off) |
| faster-whisper (local) | dictation | none; 1.6 GB model download | no venv: `dictd` logs "server venv missing", hotkey does nothing useful | breaks dictation only |
| 1Password (browser extension) | `bridge-login`, browser-login skill | user's 1Password | browser logins unavailable | works without |
| Chrome + Claude for Chrome | browser bridge | bridge token `~/.config/claude-web-bridge/token` | bridge off | works without |
| Composio MCP | Claude plugin `composio@composio`, Codex `mcp_servers.composio` | OAuth | not shipped | PERS |
| Supabase MCP | Claude plugin, Codex `mcp_servers.supabase` with Erik's `project_ref` | OAuth | not shipped | PERS |
| Slack plugin, slack-message SessionStart hook | Claude plugin | OAuth | not shipped | PERS |
| GitHub (VSCodium release) | build only | none | build falls back to the cached zip | build only |
| Open VSX | extension gallery in the app (VSCodium default) | none | user cannot install Claude Code extension from the gallery if absent there | not determined |

No Groq or OpenAI Whisper key is used by the editor features (the `watch` plugin may use one; not part of the editor).

## 4. Runtime contract, Windows editor <-> WSL

### Opening a tab

1. A WSL script writes `<session>.json` into the queue `%USERPROFILE%\.claude\agent-tabs\` (override: setting `agentTabs.queueDir`, env `AGENT_TABS_DIR`). `agent-spawn` writes `{"session","distro","dir","below","from"}` with `distro = $WSL_DISTRO_NAME` (`BCB/scripts/agent-spawn` `request_tab`).
2. agent-tabs polls the folder, deletes the file and runs (`core.js:47-67`):
   `wsl.exe [-d <distro>] -- bash -lc "tmux attach -t '<session>' || { rc=$?; echo ...; tmux list-sessions ...; exec bash -i; }"` as a transient terminal in an editor group, named after the session.
3. `agent-spawn` waits up to 20 s for the file to vanish, an `open <session>` line in `state/agent-tabs.log`, and `session_attached != 0`.

Session name rule: `^[A-Za-z0-9._][A-Za-z0-9._ -]*$`.

### Request formats (one JSON file per request)

`{"session":n,"column":N,"below":tab,"distro":d}`, `{"action":"focus"|"rename"|"move"|"list"|"reattach"|"restore-layout"|"work-group-create"|"work-group-switch", ...}` (`BCB/windows/agent-tabs/README.md`, `core.js:505-512`).

### State and where it lives

| State | Location | Writer |
| --- | --- | --- |
| Queue, `state/tabs.json`, `tabs-<pid>.json` (heartbeat each minute), `layout-<pid>.json`, `agent-tabs.log`, `setup-restore.lock` | `%USERPROFILE%\.claude\agent-tabs\` | agent-tabs |
| Projects, work groups, roster columns | `%USERPROFILE%\.claude\agent-projects.json`, `agent-workgroups.json`, `agent-roster.json` | agent-project, agent-tabs, roster |
| File index, day files, active tab, filter | `%USERPROFILE%\.claude\agent-files\` (`sessions\<date>.json`, `active`, `filter.json`) | WSL indexer via `~/.config/agent-files/out` |
| Pins | WSL `~/.local/state/pinned-buddy/<chat id>.json` | plugin, `pinned-buddy-pin` |
| Peer briefs | WSL `~/.claude/agent-peers/<pane>.json` | agent-spawn |
| Snapshots | WSL `~/.config/setup-restore/` | setup-restore watch |
| Editor profile | WSL `~/.config/pc-link/editor.env` | pc-link (hand-written here) |
| tmux sessions and the chats | WSL tmux server; transcripts in `~/.claude/projects`, `~/.codex/sessions` | tmux, Claude, Codex |
| Editor settings | `%APPDATA%\Agent Editor\User`, `%USERPROFILE%\.agent-editor\extensions` | editor |

### What must exist in WSL for the first tab

A default WSL2 distro with: tmux, bash, python3; `~/.local/bin` on the login PATH holding `agent-spawn`, `agent-files`, `agent-freeze`, `all`/`setup-restore`, `agent-drop`, `agent-resume`; `tmux-bridge` (optional, checked with `command -v`); `claude` installed and logged in; WSL interop on (`cmd.exe` reachable, used by `_winenv.sh`); `/mnt/c` automount; the tmux conf lines (titles, focus hook); the pinned-buddy plugin installed and its two hooks in `~/.claude/settings.json`; `~/.config/agent-files/out`; `~/.config/pc-link/editor.env` saying Agent Editor.

There is no in-editor "New agent" command (agent-tabs has 4 commands, agent-files 7, none spawns). The first agent today is started from a shell with `agent-spawn claude`; later ones with `/create-claude`.

### Failure paths today (from the code, not tested)

| Missing | What the code does |
| --- | --- |
| `wsl.exe` / WSL not installed | `liveSessions()` resolves an empty map (`workgroups.js:50`), startup opens nothing and logs "0 agent tabs back". agent-files swallows the error (`extension.js:521`, callback ignores `err`): empty panels, no message. Roster shows an error (`roster/extension/extension.js:34`). A tab request fails as an editor terminal-launch error. No guidance anywhere. |
| WSL present, no distro, or default distro is not the Ubuntu one (e.g. docker-desktop) | Spawned tabs carry `-d`; restored tabs, session listing, setup-restore, agent-files, roster, voice-library do not, so they hit the wrong distro and act as if nothing runs. |
| tmux missing | The tab stays open and prints "agent-tabs: could not attach to tmux session ... this shell stays open" (`core.js:54-60`). `agent-spawn` fails earlier under `set -e`. |
| `claude` missing | `agent-spawn: 'claude' not on PATH`, exit 1, no session, no tab. |
| Claude not logged in | Tab opens; Claude's own login prompt shows in it. The kickoff message typed by agent-spawn may land in that prompt (the composer check looks for trust/approval menus, login not verified). |
| `~/.local/bin` scripts missing | `wsl.exe -e sh -c '"$HOME/.local/bin/agent-files" ...'` exits 127, ignored; panels stay empty. |
| `editor.env` missing | Scripts print and assume "VS Code"; `pinned-buddy/install.sh` copies the extension to `.vscode\extensions`. |
| WSL stops after the editor closes (systemd on, no keepalive task) | tmux and every agent die 15 s later; next start runs `all setup-restore`, which resumes chats from snapshots. |

## 5. Git state and licences

| Source | Git | Remote (all `github.com/demchukerik-id/`) | Visibility | Licence | Uncommitted |
| --- | --- | --- | --- | --- | ---: |
| `AE/source-build` | yes | `agent-editor` | private | none | 24 (patches 93-96 and `build-local.sh` untracked) |
| `AE/build`, `AE/roster`, `AE/voice-library`, `AE/dictation`, `AE/renderer`, `AE/release` | **not in git** | - | - | none | all |
| `BCB` (agent-tabs, scripts, bridge) | yes, branch `feature/browser-bridge-cli` | `browser-claude-bridge` | private | MIT | 30 |
| `CC/pinned-buddy` | yes | `pinned-buddy` | private | MIT | 21 |
| `CC/cld-commands` | yes | `cld-commands` | private | none | 2 |
| `CC/detonate-session` | yes | `detonate-session` | private | MIT | 0 |
| `CC` top repo (agent-voice, agent-lifecycle, agent-panel, remote-bridge, snap-dictate) | yes, but those folders are untracked (remote-bridge: 5 tracked files) | `claude-code` | private | none | 175, 6 commits unpushed |
| `~/agent-skills` | yes | `agent-skills` | private | none | 5, 8 commits unpushed |
| `~/pc-link` | yes | `pc-link` | private | none | 7 |
| `~/.smux`, `~/.tmux.conf`, `~/.claude/hooks`, `~/.claude/scripts`, `~/.local/share/tmax` | not in git (pc-link copies some) | - | - | - | - |

Third-party material:

| Item | Where | Licence finding |
| --- | --- | --- |
| VS Code OSS + VSCodium | base app | MIT; VSCodium name and file-type icons still present (`source-build/PROJECT.md` open item); MS Marketplace may not be used |
| Hover sounds | `AE/roster/extension/media/hover_1-6.mp3` | `roster/extension/README.md:29`: "Dota 2's hero-card hover with the echo removed". Valve's copyright. Cannot ship. |
| Dictation sounds | `AE/dictation/extension/in.wav`, `out.wav` | Origin not recorded ("pair D" from deleted candidates). Not determined. |
| Mascots | `CC/pinned-buddy/plugin/hooks/sprites.ts` | Drawn as text rows in code, MIT repo. `notes/mushrooms-set2-reference.png` is a reference image of unknown origin; whether the sprites are derived from it is not determined. |
| smux `tmux-bridge` | `~/.smux/bin` | From ShawnPana/smux; licence not checked locally (no LICENSE file in `~/.smux`) |
| tmax `agent_status.py` | `~/.local/share/tmax` | theo-kirby/tmax, public, **no licence file**: no right to redistribute |
| Themes and icon themes | `%USERPROFILE%\.agent-editor\extensions` | Third-party extensions, not built in; `AE/PROJECT.md` D3 calls some unlicensed. Do not bundle. |
| Claude Code extension | same folder | Proprietary; user installs it |
| Extension icons | `agent-tabs/icon.png`, `agent-files/extension/*.svg`, `source-build/branding/icon.svg` | Made in-project (`tools/make-icons.py`); origin of `agent-tabs/icon.png` not recorded |
| Fonts | all webviews | Only editor CSS variables and system fonts; none bundled |
| node_modules in extensions | none | The 5 built-in extensions have no npm dependencies |
| faster-whisper, Silero VAD, Whisper model | dictation venv | MIT; downloaded, not vendored |

## 6. Minimal shippable set

### Ship (CORE)

| ID | Piece | De-personalise work | Reason |
| --- | --- | --- | --- |
| S1 | Editor shell C1 + a real Windows installer | L | Today "install" is `package.py` robocopying from Erik's WSL build tree. Needs a standalone installer (VSCodium's Inno Setup path or zip + bootstrap), app ids, signing, an update channel (`update.mode` is forced `none`, `updateUrl` removed), CI build; `open_folder` must be a neutral folder created at install. |
| S2 | First-run WSL bootstrap (new) | L | Nothing exists. Must detect/install WSL2 + a distro, install tmux/python3, Claude Code, optional Codex and Bun, copy the WSL payload, write tmux conf lines, hooks and `editor.env`, register the plugin, create the keepalive task, and show errors in the editor instead of empty panels. |
| S3 | agent-tabs C2 + borders | M | Pass the distro on every `wsl.exe` call (H13), drop the `all setup-restore` PATH reliance, add a "New agent" command and a "WSL not ready" state. Comments name Erik. |
| S4 | agent-files extension C3 + indexer W5 | M | No personal paths in code, but installs by absolute repo path (H8, H9, H11), swallows WSL errors, and depends on transcript internals of two fast-moving CLIs. Voice slider must hide without agent-voice. |
| S5 | pinned-buddy plugin W4 | M | Must install from a bundled or public marketplace instead of a directory path; relies on Claude Code's plugin `modules` API; Codex pins need Bun and hook trust. |
| S6 | Roster C4 | S | Replace two hard-coded paths (H1, H2), the `GENERIC` set (H20) and the six Dota sounds. |
| S7 | Renderer scripts C5 | S | No personal data; version-coupled DOM selectors only. |
| S8 | Agent scripts W1 + slash commands W12 + agent-drop W6 + `agent-peer-intro.sh` | M | Replace `editor.env`/pc-link coupling (H15), `/mnt/c/Users` globs (H16), move out of the browser-bridge repo and branch; needs a home that is not three private repos. |
| S9 | setup-restore W3 | S | One fallback path (H17) and the `editor.env` read; installer must add the tmux watcher line. |
| S10 | tmux config W7 + `tmux-bridge` W8 | S | Ship a generated conf fragment with no `demch` paths; confirm smux's licence or replace `tmux-bridge` (13 KB bash). |
| S11 | WSL keepalive task W18 | S | Script exists; installer must run it. |
| S12 | Core skills (agent-rename, agent-tab-layout, smux) | M | Rewrite for a generic user: 43 references to Erik and his PCs. |

### Optional add-ons (off by default, own setup step)

| ID | Piece | Why optional |
| --- | --- | --- |
| O1 | agent-voice + voice-box + Voice Library (C6, W13) | Needs the user's ElevenLabs key, ffmpeg, PowerShell player; prompt and comments name Erik. |
| O2 | Dictation (C7) | 3.8 GB download, NVIDIA GPU only, mic matched by name, .NET 4, fixed port, Erik's glossary; `dictd.exe` starts with the editor on every PC today (`dictation/extension/extension.js:64`) and hooks Right Shift + /. |
| O3 | agent-reaper (W2), agent-freeze + tmax status (W11), agent-audit hook and cron | Closes or pauses a stranger's sessions automatically; tmax has no licence. |
| O4 | Browser bridge (W14) | Chrome debug ports, token, 1Password. |
| O5 | Codex support (W10) | Works, but needs Bun and manual hook trust. |
| O6 | Method skills (project-run, task-benchmark, double-check, project-cleanup) | Useful, deeply personal wording (about 200 references). |

### Leave out

pc-link, remote-bridge, co-test and pc-setup-sync skills, jev-suite, message-corrections, html-file (MMH design), topaz-upscale, composio/supabase/slack plugins and MCP entries (Supabase `project_ref`), `comm-contract.sh` and the slack-message SessionStart hook, `first-source/load-communication.sh` Codex hook, Erik's themes and user extensions, his `settings.json` permissions/model keys, `~/agent-editor/tools/pc-link/memory`, the Dota sounds, tmax code.

## 7. Not determined

- Whether Claude Code's plugin `modules` API (`import { atom, read, update } from 'claude-code'`, `plugin/hooks/register.tsx:1`) exists in the public Claude Code builds strangers will get, and from which version.
- Origin and licence of `in.wav`/`out.wav`, `agent-tabs/icon.png`, and whether the mascots derive from `mushrooms-set2-reference.png`.
- smux's licence (no LICENSE file locally; GitHub not checked).
- Whether the Claude Code editor extension can be installed from the gallery the app points at.
- Behaviour on non-C: profiles, non-ASCII or spaced Windows user names, WSL1, or a distro without systemd: read from code only, nothing was run.
- Contents of `~/.config/api-keys` (skipped on purpose), so the full list of keys in use is taken from READMEs and code references only.

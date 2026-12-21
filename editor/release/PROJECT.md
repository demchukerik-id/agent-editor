# release

Agent: Caesar v1.0 · Started: 2026-11-09 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/release`

## Start here (for the project agent)

You are Caesar v1.0, the agent for this project only. Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

Ship Agent Editor as a public Windows beta: one download that sets up everything (WSL, tmux, Claude Code, Codex, the agent system), weekly updates with patch notes, and a one-page download site.

## Questions and answers

- Q1:

## Decisions

- D1:

## Plan

- Architecture:
- Budget (time per run, peak memory, idle cost, how often):
- Tests (rungs from testing.md):

## Files outside this folder

Anything this project put elsewhere (symlinks, configs, installed copies), so cleanup and other PCs can find it.

-

## Test results

| Rung | Result | Numbers |
| --- | --- | --- |

## Open items

-

## Log

- 2026-11-09: project started.

## Plan (2026-11-09, waiting for Erik's answers Q1-Q6)

Plan page: `docs/plan/index.html` (source `body.html` + `page.css`, built with the html-file skill). Research: `docs/research/` (installer-updates, portability-audit, wsl-bootstrap, site-legal).

Architecture (picked):
- P1 Installer: Inno Setup user installer from the staged build (`ISCC.exe` already in `~/agent-editor/build/work/vscodium/vscode/node_modules/innosetup/bin`). Needs our own AppId GUIDs (staged product.json still has VSCodium's) and `tools\inno_updater.exe`. Lost: MSIX/Store, Squirrel, Velopack, own updater extension.
- P2 Updates: VS Code's built-in win32 updater. Feed `${updateUrl}/${quality}/win32/x64/user/latest.json` (verified in `abstractUpdateService.ts`), sha256 only (verified in `updateService.win32.ts:335`). Reverse three off-switches: `updateUrl` stripped in `build/config.json`, `update.mode: none` in patch 91, no `target`. Set `update.minReleaseAge` (VSCodium default 120 h). Version shape must stay VSCodium's.
- P3 Patch notes: one markdown per version, shown after update and from the gear menu (source patch, ~10 lines).
- P4 Site: GitHub Pages + Releases in one public repo (Q1/Q2). Apps Script rejected: URL, banner, cannot host the file.
- P5 First-run wizard inside the editor, check-then-act, re-runnable. Dedicated distro `AgentEditor` from the stock Ubuntu 24.04 WSL image (Canonical: unmodified only), existing Ubuntu optional. Claude Code and Codex fetched from the vendors, never bundled; login detected by `claude auth status` / `codex login status`.
- P6 "New agent" command in the editor plus a not-ready state in agent-tabs and agent-files.
- P7 Versioned WSL payload extracted to `~/.local/share/agent-editor/versions/<ver>` with a `current` symlink, no personal paths.
- P8 Legal: MIT notices, no Microsoft marks/marketplace/proprietary extensions, replace the 6 Dota hover sounds, "not affiliated" line.

Build order: A1 installer+updates, A2 portable package, A3 setup screen, A4 new-agent button, A5 patch notes+page, A6 clean rehearsal as a second Windows user, A7 Erik on a new PC.

Open risks: R1 WSL install from the app untested; R2 pinned-buddy imports from 'claude-code' plugin API, availability in public builds unconfirmed; R3 unsigned (SmartScreen, Smart App Control); R4 vendor CLI changes; R5 Anthropic terms are my reading.

Erik's instruction 2026-11-09: use fewer subagents, and any subagent runs on Opus 5.5.

Not verified by me: everything in the research reports except the feed URL shape, the sha256 check, ISCC.exe present, VSCodium AppId still in the staged product.json.

## Decisions (2026-11-09)

Erik: "make the repo private and invite-only, make sure it's free, and make the remaining decisions yourself."

- D1 One private GitHub repo (`demchukerik-id/agent-editor-beta`) for installers (Releases), `latest.json`, patch notes, README as the download page, Issues. No source in it.
- D2 Invite = add the tester's GitHub username as a read collaborator.
- D3 No public site while the beta is invite only. Apps Script and GitHub Pages both dropped for now.
- D4 Updater authenticates with a read-only fine-grained token for that one repo, carried in product.json; a source patch adds the header to the feed and download requests. Leak response: new token shipped in an update, old one revoked after the grace period. Token creation needs Erik (GitHub web UI).
- D5 Unsigned.
- D6 Dedicated distro `AgentEditor` (existing Ubuntu optional), core-only first beta, name "Agent Editor".

## Log

- 2026-11-09 A1 started. Private repo `demchukerik-id/agent-editor-beta` created. Probe (uploaded, fetched, deleted): anonymous 404 for raw file and release asset; with `Authorization: Bearer` raw file 200, asset via `api.github.com/repos/<repo>/releases/assets/<id>` + `Accept: application/octet-stream` 200 (JSON without the Accept header); `github.com/.../releases/download/...` with a token 404. Forwarding the auth header to the redirect target also returned 200.
- `tools/make-installer.py` builds the Inno user installer from a copy of the stage in `%LOCALAPPDATA%\AgentEditorRelease\<flavor>\`. ISCC must run from a local Windows folder (copy in `AgentEditorRelease\innosetup`): from `\\wsl.localhost` it cannot load ISPP.dll and rejects `/D`. Options go before the script. Test flavor: 144.0 MB, 3 min 26 s compile, silent install 37 s into `%LOCALAPPDATA%\Programs\Agent Editor Test`.
- Incident: the silent install launched the test editor (`!runcode` lost to bad quoting through `cmd /c`; pass MERGETASKS without inner quotes). It ran ~1 min on the default agent-tabs queue with the built-in agent extensions: log shows "0 agent tabs back", no new tmux client. Killed by install path, removed `state/tabs-20680.json` and `layout-20680.json`, restored `state/tabs.json` from `tabs-17912.json`. Rule here: the test flavor ships without the `local.*` extensions (`remove_extensions` in config.json).

## Files outside this folder

- `%LOCALAPPDATA%\AgentEditorRelease\` (stage copies, installers, innosetup copy)
- `%LOCALAPPDATA%\Programs\Agent Editor Test\`, `%APPDATA%\Agent Editor Test\`, Start menu "Agent Editor Test" (test install; remove with its `unins000.exe`)
- GitHub `demchukerik-id/agent-editor-beta` (private)

## Bugs found on Erik's PC to eliminate before they reach users

- BUG1 (2026-11-09) Dictation shortcut (Right Shift + /) died: `dictation/extension/dictd.cs:83` installs `WH_KEYBOARD_LL` once and never re-installs it. Last shortcut event 21:22:53; mic thread kept running. Coincided with my ISCC and bundle compiles (CPU load; Windows drops a slow low-level hook silently) and with the test editor starting a second dictd at 21:25:55 ("already running, exit"). Restart of dictd fixed it (Erik confirmed). Fix before dictation ships as an add-on: re-install the hook on a timer or detect a dead hook, with a test that fails on the current code. Erik: "the more bugs we see on our computer, the more we can eliminate."
- Rule for my builds: run compiles at lower priority and say so before a heavy one.
- 2026-11-09 A1 update test PASSED on the test flavor (this PC). v1 `1.143.17232` (with the read-only key) started 21:58:45; 21:58:49 `found: 1.143.17233, current: 1.143.17232` (authenticated feed); 21:59:17 `downloading`; 21:59:51 `downloaded` (143.7 MB in 34 s, sha256 checked by the updater); 22:00:26 `ready`; window closed normally -> installed product.json at `1.143.17233` within 4 s; `agent-editor.cmd --version` prints `1.143.17233`. The update applies on a normal close, no "Restart to update" click needed.
- Key: fine-grained PAT `agent-editor-beta-updates` in `~/.config/api-keys/agent-editor-beta.env` (0600), read by `make-installer.py --with-token`. Tested: feed 200, asset 200, four other private repos 404, write and delete 403. The first key Erik made had all-repository access (read 4 other private repos); he revoked it (401) and made this one. Every new key gets this test before use.
- The auto mode classifier refused embedding the `gh` OAuth token as a stand-in key (credential leakage). Correct; never do that.
- Patch `patches/97-beta-updates.patch` (5 files): `updateToken` and `updateMinReleaseAge` product keys, auth headers on feed and download, `update.mode` on only when `updateUrl` exists. Compiled into `~/agent-editor/build/work/vscodium/vscode/out-vscode-min.caesar` (4 min 11 s); the shared `out-vscode-min` and `stage-source` are untouched. The edits are still applied in the shared source tree (a `prepare-local.sh` run resets them). Not yet in `source-build/patches`.
- Cleaned after the test: test release and tag, `test-feed/` in the repo, the test install (uninstaller), `%APPDATA%\Agent Editor Test`, the cached update exe, the v1 installer. Kept: `AgentEditorRelease\keep\AgentEditorSetup-test-1.143.17233.exe` (no key inside).
- Not tested: the "Restart to update" notice path, update while several windows are open, a failed or interrupted download, a wrong checksum, behaviour on a PC that is not this one.
- Separate agent for Erik's skills-review request: `claude-pane-511`, folder `claude code/skill-improvement` (reports to Erik itself).
- 2026-11-09 A3 groundwork, throwaway distro `AgentEditorTest` (location `%LOCALAPPDATA%\AgentEditorRelease\distro-test`, image `cache\ubuntu-24.04.3-wsl-amd64.wsl`, 379 MB, 43 s, sha256 OK; the picker must take the newest name in SHA256SUMS, it took the first):
  - `wsl --install --from-file <img> --name <n> --location <dir> --no-launch` works on WSL 2.5.9; `wsl -d <n> -u root -- bash script` runs with NO first-run prompt (research question T1 answered).
  - `payload/provision-root.sh <user>`: user uid 1000, passwordless sudo, `/etc/wsl.conf` (default user, systemd, interop, automount). 2.8 s. After `wsl --terminate <n>` the default user is right, systemd `running`, `cmd.exe` reachable, tmux session starts.
  - First version ran `apt-get update`: 12 min 50 s, then exit 100 ("File has unexpected size ... Mirror sync in progress"); archive.ubuntu.com was at ~13 KB/s from this PC (also from Erik's distro and from Windows). The stock image already has tmux 3.4, git, curl, wget, python3 3.12, tar, gzip, flock, setsid, sudo, cron; only jq and unzip are absent and no core script uses them. So apt now runs only if a needed tool is missing, with timeouts and a second mirror (that fallback path is untested).
  - Claude Code via `curl https://claude.ai/install.sh | bash` as the user: 73 s, 327 MB, version 2.1.322, `~/.local/bin` already on PATH through `.profile`. `claude auth status` exits 1 and prints JSON `"loggedIn": false` when not signed in.
  - pinned-buddy on that fresh install, not signed in: `claude plugin validate` passed, `marketplace add <dir>` and `plugin install pinned-buddy@pinned-buddy` exit 0, listed enabled. Whether its `modules` hook draws the pin in a chat is unverified until someone signs in there (R2 reduced, not closed).
  - wsl.exe arguments containing `$` get mangled through interop: always pass a script file, never an inline `bash -c` with variables.
- Erik 2026-11-09: skills review postponed ("we'll do skills later"); he closed Juno (claude-pane-511) and Oliver v5 himself. Session ids in memory `closed-sessions-2026-11-09`. `dota2` set to BelowNormal (memory `dota-priority-2026-11-09`).
- 2026-11-09 A2 first cut: `payload/manifest.json` + `tools/make-payload.py --version X` -> `.build/payload-X.tgz` (37 files, 412 KB, 129 KB packed). Personal-pattern check on the packaged files: 0 hits for demch, OneDrive, desktop-fpco25a, mmh-012, mymagichealer, /home/demch (comments naming "Erik" are not checked yet). `payload/install.sh <tgz> <windows install dir>`: versions/<v> + `current` symlink, links in `~/.local/bin`, slash commands, `~/.config/pc-link/editor.env` (the path the scripts already read), own tmux file + one include line, 3 Claude hooks merged into settings.json, pinned-buddy plugin. Ran twice in `AgentEditorTest`: all STEP lines ok both times, 9 commands on PATH. Not in the package yet: tmux-bridge (smux licence unchecked), Codex hooks, core skills, WSL keepalive task.
- On this PC a test box shares Erik's Windows profile, so `install.sh` honours `AGENT_EDITOR_STATE_DIR` and the test box points at `AgentEditorRelease\test-state`. The first test install pointed `~/.config/agent-files/out` at Erik's real `.claude/agent-files` for about a minute; no indexer or agent ran in the box in that time.
- Not tested: an agent actually started in the box (`agent-spawn`), tabs opening from the test editor into the box (needs the distro setting in agent-tabs, agent-files, roster), update from one payload version to the next while agents run.
- 2026-11-10 A4 first pass PASSED in the test editor against the test box (screenshot `%LOCALAPPDATA%\AgentEditorRelease\cdp\shot5.png`): a real mouse click (CDP `Input.dispatchMouseEvent`) on the status-bar item "New agent" ran `agent-spawn claude` in distro `AgentEditorTest`, agent-tabs logged `open claude-pane-1`, tmux shows `attached=1`, and the tab shows Claude Code 2.1.322's first-run screen; the notice "Claude Code is not signed in yet" appeared.
  - `tools/make-extensions.py [--state-name N]` -> `.build/extensions/` (agent-tabs, agent-files, agent-roster, new `extension/agent-setup`): distro added to all 8 `wsl.exe` calls (setting `agentEditor.wslDistro`), roster paths, Dota sounds dropped, `capabilities.untrustedWorkspaces`. `make-installer.py --extensions DIR --payload TGZ`.
  - Test builds use state folder `%USERPROFILE%\.claude-ae-test` (7 places rewritten), the box uses the same through `AGENT_EDITOR_STATE_DIR` and `AGENT_TABS_DIR` in its `~/.profile`. Erik's live queue was not written (its files kept their times).
  - Found on the real screen and fixed: (1) Restricted Mode switched all four extensions off for an untrusted folder; (2) "installation appears to be corrupt": `product.checksums` must be recomputed after the overlay (now in make-installer.py; 2 of 10 differed); (3) a trust dialog blocks every terminal in an untrusted folder -> D7.
  - D7: `security.workspace.trust.enabled: false` as a product default (added to `patches/97-beta-updates.patch`, recompiling). Reason: agents run in terminals; the build has no tasks or debugger. The passing test above used the same setting in the test user settings, not yet the compiled default.
  - CDP helper for clicks and screenshots: `AgentEditorRelease\cdp\cdp.js` run by the test app itself (`run.cmd <port> shot|clicktext|eval`), editor started with `--remote-debugging-port=9555`.
  - Open: tmux's green status line shows in the tab (decide `status off` in our tmux file); the first click left an unattached session behind when the trust dialog blocked the tab (the button should clean up or reuse); Agent Files/Sessions panels and the Agents grid not looked at yet; Codex path untested; a signed-in chat (pins, indexer hooks) needs Erik.
- 2026-11-10 A3 setup screen PASSED on this PC, from nothing (old test box unregistered, fresh profile, no settings). Screenshots `AgentEditorRelease\cdp\w1.png` (screen opens by itself), `w2b.png` (download 250 of 371 MB), `w3.png` (all six steps DONE), `w4.png` (first agent tab). One real click on "Start setup": 100 s to all six steps done (image 24.04.5 picked, box `AgentEditorTest` created, user `demch`, Claude Code 2.1.322, payload 0.1.0); setting `agentEditor.wslDistro` written. One real click on "Start your first agent": `claude-pane-0`, attached=1, Claude's first-run screen, tmux status line off. No Restricted Mode banner with the compiled D7 default and no test setting; no "corrupt" warning.
  - Code: `extension/agent-setup/{extension.js,setup.js,package.json}` (setup webview, `check()`, New agent, payload sync on start, patch notes via `markdown.showPreview`), `PATCH_NOTES.md`, install.sh writes `~/.config/agent-editor/env` (AGENT_TABS_DIR) and sources it from `.profile`.
  - NOT tested: the WSL install branch of step 2 (elevated `wsl --install --no-distribution`, restart, resume) because this PC has WSL; a failed download or checksum; Retry after a failure; Repair on a working box; payload sync after an app update; patch notes opening after an update; Codex; the Agent Files, Sessions and Agents panels; a signed-in chat.
  - To fix: last step row has no bottom border (`.row:last-of-type` matches the log div); a fresh profile shows the Extensions list in the side bar; the status bar showed "Activating Extensions..." after setup (check it clears).

- 2026-12-21 (Amber v1.0): full personal build for the user's other PC, in `full/` (the Caesar beta files above stay as they were). `collect.py` copies editor, tools, skills, rules and Jarvis into the clone `~/agent-editor/app-repo` (github.com/demchukerik-id/agent-editor, private); `scan_secrets.py` checks it; `build.py payload|app [--test]` makes the installer. Box `AgentEditor`, Linux user `agent`, Windows state `%USERPROFILE%\.agent-editor-state`. Release v1.0.0.
  - Tested on this PC with the test flavor on a hidden desktop: silent install, setup from nothing (new box, all steps), 1.0.0 -> 1.0.1 update, agent tab, new-agent menu, Claude sign-in tab, profile folder with a space. Jarvis setup, background task and cron line tested apart.
  - NOT tested: a PC without WSL (install + restart), a PC without an NVIDIA card, a signed-in chat in the new box, Jarvis with a real microphone from the installed copy.
  - No automatic updates (needs a repo token): a newer installer is run over the old one. Never run the release installer on this PC, it would replace the live editor.
- 2026-12-21 (Amber v1.0): 1.0.1, after four research passes over 1.0.0 (Windows side, Linux side, ease of use, completeness).
  - Fixed: a dropped download hung setup; a failed WSL install said "restart Windows" every time; programs installed only in Windows (npm shims on the box's PATH) counted as installed in the box; no check for virtualization or disk space; dictation without an NVIDIA card used an English-only model; failures of plugins and the font were not reported.
  - New: progress text and minutes per step, Restart Windows now, setup goes on after its window was closed, Start your first agent (opens the agent menu), speech models fetched during setup, yt-dlp, clasp, supabase, op, composio, higgsfield and pinterest MCP, the agent-audit schedule.
  - Tested in the test flavor from nothing, with the window closed midway; 21 situations simulated with a stand-in for Windows (no WSL, restart, refused, offline, old WSL, full disk, dead box); speech on the processor alone.
  - NOT tested: a real PC without WSL or without an NVIDIA card, a signed-in chat, Jarvis with a real microphone. The 1.0.1 release .exe itself was not run (it would replace the live editor).
- 2026-12-21 (Amber v1.0): 1.0.2, after the user tried 1.0.0 on the other PC ("looks the same, does not work the same"). Five helpers audited a clean install.
  - Causes found and fixed: Jev and bridge scripts named folders that only existed before the December move; no key loader, no keys, no way to add them; the browser bridge was never set up; agent-voice, dictd.exe, setup-restore and detonate-session used `.claude` while the editor uses `.agent-editor-state` (build.py now swaps them, recompiles dictd.exe and stops on leftovers); two Linux boxes on one PC share port 7777, so the bridge is taken over (old start script kept as watchdog-before.vbs); running helper programs were not updated; lines an installer added to .bashrc blocked its updates.
  - New: keys copied once from an older box on the same PC, Keys section on the setup screen, administrator-window step, Claude Code extension, starship, fastfetch, Codex rules and hook approvals.
  - Tested: 1.0.0 -> 1.0.2 update of the Linux side in a real box with local changes kept; key copy and Add key with fake keys; replacing a running program; bridge take-over with stand-in names; the setup screen in the test app.
  - NOT tested: a full Jev run, voices with a real key, and Jarvis on the other PC; the administrator prompt; the release .exe (it would replace the live editor here).
  - Also in 1.0.2: Jarvis on Right Shift+. (keys.py, its own process), his bar is visible over Parsec, and he switches to the Parsec microphone when Windows has one. The dictation step retries a failed download and always uses its own Python; Repair after a real network failure passed.

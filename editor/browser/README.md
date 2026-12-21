# Agent Browser

Installed in the working Agent Editor: integrated Chromium, a browser page, Google search, Chrome identity/client hints and
downloads to the user's Downloads. Downloads without a user gesture are blocked. Named accounts are not implemented in core;
Chrome identity does not establish Google sign-in compatibility.

Agent background tabs are views in no editor group and preserve the user's layout. Lite mode blocks images, media, fonts and
plugin objects by default. Only hidden agent-managed tabs sleep after five unused minutes, then reload on next use. User tabs
do not auto-sleep. The unconditional hidden-tab mute was removed.

## Bridge and CLI

Installed CLI/skill → private WSL socket → relay → built-in local.agent-browser extension → proposed browser API/CDP. No TCP
debugging port. Plain agent-browser uses the working editor; AGENT_BROWSER_SOCK overrides it.

```bash
agent-browser tabs
agent-browser open https://example.org
agent-browser read <tab>
agent-browser click <tab> <number>
agent-browser type <tab> <number> "text" --enter
agent-browser wait <tab> "expected text" --timeout 15
agent-browser goto <tab> https://example.org/next
agent-browser shot <tab> /tmp/page.png
agent-browser close <tab>
```

Read again after actions or wake before choosing numbers. `open --full` disables lite mode; `lite <tab> on|off` changes it.
`read --full` lifts the text cap. Hidden clicks/keys use in-page events, without trusted user activation. Downloads, popups
and trusted-only sites need explicit `show <tab>` or `open --show`. T27's show-into-browser-page bridge is reviewed; its next
core build/live check and installed verification remain pending. T26 top panel is not installed yet. Check the page before
retrying a “may have run” action. Agents stop at sign-in. See [the agent skill](skill/agent-browser/SKILL.md) for the
workflow.

## Account bridge ready; core pending

Assumed, not agreed core API: agentEditor.browser.profiles() returns {id,name}[]; `agent-browser profiles` lists NAME\tID via
the bridge profiles op. Open --profile NAME sends the name; the extension exact-matches a unique name, resolves its ID and
passes openBrowserTab('about:blank', {background:true,preserveFocus:true,profile:id}). Named selection requires the
capability command and core proposed API support for that same ID. Invalid selections and profile-resolution
timeouts/cancellation fail before opening; later failures may need blank-tab cleanup. No default fallback. Bridge code/tests
are ready per builder; core accounts and installed verification remain pending.

## Tests and measurements

```bash
bash tests/test-cli.sh
node tests/smoke-ext.js
python3 ~/agent-editor/tools/skills/skill-structure/scripts/check_skill.py skill/agent-browser
bash tests/test-live.sh
```

CLI tests use temporary sockets; extension tests stub VS Code/CDP. The live suite prints its target and defaults to
~/.local/state/agent-browser-test/sock; tools/test-editor.sh ab uses that socket too. Non-test overrides and aliases to the
working socket are refused. Only explicit --working chooses the real editor. Live tests own/clean only their tabs. --show
opts into changing the visible page; --sleep adds 390 seconds, otherwise sleep reports SKIP. No automatic editor start. Heavy
builds require heavy-run, one job at a time and at least 3 GB available.

Recorded: page address focus 23–31 ms; read 0.2–0.3 s. Ten Google tabs cost +754 MB awake baseline, +578 MB awake background
views at 75 s (23% lower), +99 MB historically after sleep at 6.5 minutes. Sleep saves about 87%; the awake 60% gate is not
met. Dated nonquiet CPU runs cannot validate the CPU gate. These are historical measurements, not fresh tests. Google sign-in
(S2) needs the user; sidebar behavior needs a user check. [EXTENSIONS.md](EXTENSIONS.md) inventories 17 IDs/30 manifests; S3
loading was not run. See [PLAN.md](PLAN.md), [SPIKES.md](SPIKES.md), [ACCOUNTS.md](ACCOUNTS.md) and [the top-panel
note](design/top-panel.md) for status and evidence.

## Installing into the working editor

Run `MAIN_INSTALL_DRY=1 tools/main-install.sh` to print the plan without executing it. After staging, `tools/main-install.sh`
preflights, refuses busy/stale builds and prepares one app backup while the editor stays open at
`%LOCALAPPDATA%\AgentEditorBackup\last-good`. After closure, a delta mirror catches changes before install/restart.
Native Windows metadata comparisons replace full WSL app hashing. Closed seconds print separately (target <30 s, real timing
pending). Package source is unchanged. Package closure also closes the test editor.
Post-checks run within 60 seconds of reopen; failure restores and verifies the previous app, then returns nonzero. The backup
covers app files, not user data.
Use `tools/main-install.sh status` to inspect builds/times.
Use `tools/main-install.sh rollback` to restore the backup manually.
Tests: `bash tests/test-main-install.sh` (temporary fakes).

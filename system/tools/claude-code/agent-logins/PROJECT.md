# agent-logins

Agent: Violet v1.0 · Started: 2026-11-30 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/claude code/agent-logins`

## Start here (for the project agent)

You are Violet v1.0, the agent for this project only. Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

Agents sign in to Erik's own accounts in our browser (Tern) without him, and create API keys. Start with one Google test account, prove the whole loop, then add accounts.

## Facts the plan rests on (research 2026-11-30, checked)

- F1 Google refuses password sign-ins it sees as automated ("This browser or app may not be secure"). There is no supported way past it, and we will not build one. A signed-in profile keeps its session for weeks to months, so sign-ins are rare.
- F2 A Google Cloud API key is fully scriptable: `gcloud services api-keys create`. OAuth client IDs are console-only (browser clicks). gcloud is not installed yet.
- F3 Erik's Tern runs with no debugging port, on purpose (OWN-BROWSER-PLAN: no debugger on the user's browser). Profiles "Profile 3"/"Profile 4" hold his own Google sessions.
- F4 The old `bridge-login` drives the 1Password extension in regular Chrome on port 9333/9334. That Chrome is not running, Tern has no 1Password extension, and no `op` CLI exists. Its site logic (two-step pages, Next buttons, robot check means "ask the user") is the part worth reusing.
- F5 Any agent running as `demch` can technically read any file (docker group, Windows interop). File permissions stop accidental reads, not a determined agent. The real protection is that agents never need to read the file.
- F6 Existing finding, outside this project: the old bridge forwarder listens on `0.0.0.0:9334` and `0.0.0.0:9222` is also open, so a debugging port is reachable from the local network when that Chrome runs. Not changed here.

## Decisions

- D1 Separate agent browser, not Erik's own. A second Tern instance with its own profile folder `%LOCALAPPDATA%\AgentBrowser\Agent Data`, started on demand with a debugging port on 127.0.0.1 only. Why: Erik's own sessions stay out of agents' reach, Tern's no-debugger rule for his browser stays true, and nothing listens on the network.
- D2 The CDP client runs as Windows node (`C:\Program Files\nodejs\node.exe`, started from WSL), so it reaches 127.0.0.1 directly and no port forwarder is needed (WSL2 NAT cannot reach Windows localhost).
- D3 Credentials in one txt file, as Erik asked: `~/.config/agent-logins/accounts.txt` (WSL home, folder 700, file 600, not in OneDrive, git, pc-link or setup-restore). Editor local history is switched off for that folder (`workbench.localHistory.exclude`, done). Values may later be written `op://Vault/Item/field` and read with the 1Password CLI, so moving to 1Password needs no format change.
- D4 One tool, `agent-login`, reads the file itself and types into the page with CDP `Input.insertText`. It prints only results (`signed in`, `already signed in`, `needs: user|captcha|phone`, `refused: <origin> not allowed`, `off`). No secret ever goes into a command line, environment, output or log, so none reaches a model or a transcript.
- D5 Guardrails that keep "full freedom" (C = checked by the tool, not the model):
  - C1 origin check: a password is typed only when the page and the field's frame are https on a domain listed for that account; re-checked after typing.
  - C2 kill switch: `agent-login off` (any agent) stops all sign-ins; only Erik turns it back on in the file.
  - C3 audit log `~/.local/state/agent-login/audit.log`: time, agent, account, site, result. No values. Capped at 1 MB.
  - C4 Claude deny rules and a Bash hook block reading the accounts folder directly (accident guard, see F5).
- D6 Google order of work: sign in once (agent-typed if Google allows, else Erik signs in once in the agent browser), keep the session; create API keys with gcloud, not clicks; browser clicks only for console-only steps (OAuth clients).
- D7 New keys go where every agent already looks: `~/.config/api-keys/<name>.env` (600), written by the tool, value never printed (`saved NAME (39 chars)`).
- D8 No Claude side panel in v1. Every agent (Claude and Codex) uses the same terminal tool; a panel adds an extension to maintain and a second place that sees pages. Later option O2.
- D9 2-step codes from the authenticator setup key (TOTP) in the file, generated in the tool with stdlib hmac (no dependency), never printed.

## Plan

Architecture:

```
agent (Claude/Codex) ── agent-login <cmd> ──┐  (WSL, Python)
                                            ├─ reads accounts.txt (never prints)
                                            ├─ starts/attaches Agent Tern via Windows node, CDP on 127.0.0.1
                                            ├─ types email / password / TOTP after the origin check
                                            ├─ gcloud (WSL, user install) for API keys
                                            └─ writes ~/.config/api-keys/<name>.env + audit line
```

Commands (5):
1. `agent-login <account> [url]`: open the account's site in the agent browser, sign in if needed.
2. `agent-login gcloud <account>`: one-time gcloud auth for that account, done in the agent browser (no Erik step).
3. `agent-login apikey <account> <NAME> --api <service>`: create a Google Cloud API key, save it as NAME.
4. `agent-login list`: accounts, which fields are filled, format errors by line number (no values).
5. `agent-login off`: kill switch.
Plus `agent-login key <account> <NAME>` for non-Google sites later: saves a key shown on the current page.

Build steps (each measured, each tested on the real thing):
- S1 Feasibility first (30 min): start Agent Tern with the port, one typed sign-in of the test account. Result decides D6's branch. If Google refuses: Erik signs in once there, and the plan continues unchanged.
- S2 `accounts.txt` parser + `list` + validation (custom parser so `% ; #` in passwords stay literal).
- S3 browser start/attach + origin check + typing + TOTP + `needs:` results.
- S4 gcloud user install in WSL (`~/google-cloud-sdk`, no sudo), `agent-login gcloud`, `apikey`, key test call.
- S5 audit log, kill switch, deny rules + hook (recorded in harness memory first), skill `agent-login` so every agent knows the commands.
- S6 double-check rounds, then the report.

Budget: agent browser about 300-500 MB only while open, 0 when closed; already-signed-in check under 2 s; full sign-in under 30 s; API key under 20 s; nothing runs in the background.

Benchmarks (acceptance checks):
- B1 the test account is signed in by `agent-login google-test` with no Erik step (or S1 shows Google refuses, and one manual sign-in is recorded as the only Erik step).
- B2 after every test, the password, TOTP key and API key values appear 0 times in this session's transcript and all logs (checked by a script that compares hashes, never printing values).
- B3 the origin check refuses on a test page outside the allowed domains (file-served page and a foreign iframe).
- B4 an API key is created, saved 600, and a real API call with it returns 200.
- B5 `off` stops a sign-in; editing the file back turns it on.
- B6 one audit line per action, no values in it.
- Numbers: sign-in time, already-signed-in time, browser memory while open.

Tests: real-program tests on throwaway objects (lessons 2026-11-14): a local https test page for C1, the real test account for B1/B4.

## Files outside this folder

- `~/.config/agent-logins/accounts.txt` (Erik's credentials, 600; never copy, never commit)
- `/mnt/c/Users/demch/AppData/Roaming/Agent Editor/User/settings.json`: key `workbench.localHistory.exclude` → `**/.config/agent-logins/**`
- `~/.local/state/agent-login/` (audit.log, localappdata cache)
- `~/google-cloud-sdk/` (gcloud 594.0.1, 532 MB, user install)
- `%LOCALAPPDATA%\AgentBrowser\agent-chromium\<version>` (hard-link mirror of Tern, 0 extra disk; sandbox ACLs granted) and `%LOCALAPPDATA%\AgentBrowser\Agent Data` (agent profile, signed in to the account)
- `~/.local/bin/agent-login` -> this folder's `agent-login`
- skill `~/agent-editor/tools/skills/agent-login/` (linked from ~/.claude/skills and ~/.codex/skills)
- `~/.claude/hooks/agent-login-guard.sh` + its PreToolUse entry in `~/.claude/settings.json` (harness record P-261130-7316)
- `~/.config/api-keys/agent-test-gemini-key.env` (test key AGENT_TEST_GEMINI_KEY) and Google Cloud project `agent-keys-9dc4f4` on demchukerik@gmail.com
- shared memory `~/agent-editor/tools/pc-link/memory/efficient-debugging.md`

## Test results

| Check | Result | Numbers |
| --- | --- | --- |
| TOTP against RFC 6238 vectors (t=59, t=1111111109) | pass | 287082, 081804 |
| agent browser start, port bound | pass | 3.5 s cold, 127.0.0.1:9411 only |
| B3 origin check: example.com and a data: page | pass | both refused, nothing typed |
| B1 real Google sign-in (email, password, Try another way, authenticator) | pass | signed in in 6.5 s, no human step |
| already signed in | pass | 1.4-3.7 s, check tab closed after |
| B2 secrets in transcripts/logs (value match, never printed) | pass | password 0, totp key 0 of 6 files |
| gcloud sign-in, business account | blocked | Workspace has Google Cloud Platform off for the user (ServiceNotAllowed) |
| sign-in, personal Gmail (no TOTP) | pass, one phone tap | email+password typed; Google's phone prompt tapped by Erik once ("don't ask again" on) |
| per-account check (Gmail dots ignored) | pass | already signed in 1.1-1.2 s |
| `agent-login gcloud` | pass | 12.7 s, no click from Erik |
| B4 `agent-login apikey ... --api generativelanguage.googleapis.com` | pass | key made and saved 600 in 17 s (new project agent-keys-9dc4f4); Gemini models call HTTP 200 on first try |
| B2 after key creation | pass | password 0, key 0 of 14 transcripts/logs/task outputs |
| B5 kill switch (throwaway file) | pass | off -> sign_in refused; file stays 600; re-enabled by edit |
| C4 guard hook | pass | Read/cat of the folder blocked live; agent-login allowed |

## Open items

- R4 (2026-11-30) Erik's own Tern runs with --remote-debugging-port=9412 (127.0.0.1) since Violet restarted it (Erik: "of course do it"). An editor-driven relaunch drops the port. Cinder (Tern owner) holds the opt-in editor setting until Erik confirms to Cinder directly, because any local program could then reach his signed-in browser. Restart script: scratchpad tern-port.ps1 (force-close, relaunch same args + port).
- O1 1Password: force-installed in Tern by policy HKCU\Software\Policies\Chromium\ExtensionInstallForcelist (needed one admin prompt). `agent-login --own fill <url>` built from bridge-login's tested page scripts; tested only up to "1Password showed no menu" (extension not signed in yet). Erik signs in to the extension himself, then test on a real site.

- R1 Google may refuse the typed sign-in (F1). Fallback is one manual sign-in; never retry in a loop (lockout risk).
- R2 A hijacked agent can use a live session even though it cannot read the password. Kept small by C1-C3 and by the separate agent profile holding only accounts listed in the file.
- R3 The 1Password share link Erik pasted on 2026-11-30 is in this chat's saved transcript. Not opened. Erik should stop that share in 1Password.

## Log

- 2026-11-30: project started. Three research subagents: existing tools (F3, F4), Google limits (F1, F2), credential design (F5, D3-D5). accounts.txt created and opened in the editor; editor local history excluded for it.
- 2026-11-30: S1-S3 built and run on the real account (erik@ Workspace account, Erik's choice). Fixes found by real runs: Google's email field is type=text name=identifier; Enter is ignored, so the tool clicks Next; a background tab is "hidden" and ignores input, so the sign-in tab is active (own window); fields animate in, so the tool confirms the typed length before Next; Google prefers a phone prompt, so the tool clicks "Try another way" > Google Authenticator. Result: signed in 6.5 s, no human step.
- 2026-11-30: gcloud installed; `agent-login gcloud` reaches Google's consent flow but the Workspace has Google Cloud Platform turned off for this user. Waiting on Erik: turn it on (Admin console > Apps > Additional Google services > Google Cloud Platform) or use a personal test account for API keys.
- 2026-11-30: Erik: not the mymagichealer account; use his personal Google account (he adds it to accounts.txt). Business account signed out of the agent profile (accounts.google.com/Logout in the agent browser only). Sign-in check now per account: myaccount.google.com/?authuser=<email> shows that account or redirects to sign-in with the email filled (ListAccounts returns 400 to plain requests). Account chooser handled (pick the email, else "Use another account").
- 2026-11-30: personal Gmail signed in (one phone tap). gcloud consent: the tool's re-click cancelled Google's slow Allow; now clicks once and waits 12 s -> 12.7 s, no human. apikey built and proven (Gemini 200). Skill, PATH link and guard hook installed. Erik asked for efficiency; rules saved to shared memory efficient-debugging.md.
- 2026-11-30: review (11 findings) fixed: gcloud file logging off + old log with the key deleted; per-insert focus/exact-host check; account match before password/TOTP; 10-min cross-run password throttle; atomic verified `off`; chooser order; 3-min Allow cap; audit 600; UTF-16 length. Regression passed. Erik: sign in his own Tern too and use 1Password; own Tern restarted with port 9412, already signed in to demchukerik@gmail.com (Gmail inbox loaded); 1Password installed by policy; `fill` command added.
- 2026-11-30: 1Password in Tern: the inline menu and the "universal sign-on" banner are extension frames; Tern refuses CDP attach to them ("Not allowed") without --enable-unsafe-extension-debugging (Erik chose not to: it would expose 1Password's pages to any local program). Banner-by-position tried twice: it shows briefly after a field click, then stays as an invisible frame, so a position click would misfire. Stopped (two-theory rule). Proposal: 1Password service account + `op` CLI (dedicated "Agents" vault, token in accounts.txt), the tool reads by site and types with the tested origin-checked typing. Cinder told to install the control-port setting (port only).
- 2026-11-30: fill rebuilt on a 1Password service account (`op` CLI, vault "Agents", token as `op_token` line in accounts.txt): finds the one login whose website matches the page host, types username/password/OTP with the exact-host + field-kind check. Installing `op` was refused by the permission classifier ("undermining oversight"); left to Erik. Untested until op + token exist.

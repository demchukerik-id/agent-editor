---
name: tmux-browser-bridge
description: Connect a local AI agent to logged-in Claude for Chrome side panels and drive them like additional tmux agents. This skill handles the full lifecycle — check prerequisites, install if missing, open the bridge Chrome, walk the user through loading the extension, verify the connection — then exposes a `tmux-browser-bridge` CLI that mirrors `tmux-bridge` for the browser side. Use whenever the user says "connect to browser agents", "open the bridge", "set up tmux-browser-bridge", or asks to fan a task out across browser side panels. ALSO USE whenever the user types just "tmux-browser-bridge" as a one-word prompt OR asks about your identity in the bridge — "what's your tmux-browser-bridge name", "are you in the browser bridge", "what panel are you" — because Bash spawns shells outside the tmux pane and the bridge `id` command will lie that you're not in tmux; this skill has the WSL/`tmux list-panes` workaround for self-discovery.
metadata:
  { "openclaw": { "emoji": "🌐", "os": ["linux"], "requires": { "bins": ["python3", "tmux", "google-chrome"] } } }
---

# tmux-browser-bridge

Same shape as the `smux` / `tmux-bridge` skill, but the targets are **Claude for Chrome side panels** instead of tmux panes. Every browser-side agent is addressable by friendly name, `%N` short alias, or numeric `tab_id`. Replies stream back into the caller's tmux pane via `tmux-bridge` — so once a browser agent is registered, talking to it feels exactly like talking to a terminal agent.

## You ARE in tmux (even if it looks like you're not)

If you're on Windows / running under Claude Code with a WSL backend: **you are running inside a tmux pane**, but your Bash tool spawns a fresh WSL shell each call that does NOT inherit `$TMUX_PANE`. So `tmux-browser-bridge id` (and `tmux-bridge id`) will fail with `not running inside a tmux pane`. Do not say "I have no tmux/browser-bridge identity" — instead, find your pane by title:

```bash
wsl -e bash -c 'tmux list-panes -a -F "#{pane_id} #{pane_pid} #{pane_current_command} #{pane_title}"'
```

Your `pane_title` is the agent name the user assigned (e.g. `po-bug-fix-agent`, `claude-bridge-healthchecker-orche…`). That row's `pane_id` (e.g. `%0`) is your sender identity for the browser bridge — that's the value the relay watcher uses to route replies back, and the value to use when asked "what's your tmux-browser-bridge name?". When you dispatch via `POST /send`, pass it as `from_pane`, or set it once on this pane with `tmux-bridge name <pane_id> <your-label>` so all subsequent traffic carries the right header.

The skill has **two halves**:

1. **Onboarding** — checks the bridge is set up, opens the right Chrome, tells the user where to load the extension, verifies the connection. Run this once per machine (or whenever something looks broken).
2. **Usage** — `tmux-browser-bridge` CLI that's a 1:1 parallel of `tmux-bridge` for browser side panels.

---

## Files referenced from this SKILL (gap #13)

`tmux-bridge type` silently truncates long inline blocks. If you need a paste-ready helper, fetch the file from the repo instead of asking another agent to retype it:

| Purpose | Path in repo | Fetch via |
|---|---|---|
| Reply-relay watcher template | `scripts/bb-watcher.sh.example` | `gh api repos/demchukerik-id/browser-claude-bridge/contents/scripts/bb-watcher.sh.example?ref=feature/browser-bridge-cli -H "Accept: application/vnd.github.raw"` |
| Example dispatch payload | `examples/send-fast.json` | `gh api …/contents/examples/send-fast.json?ref=…` |
| Doctor source-of-truth checks | `scripts/browser-bridge` (`cmd_doctor`) | Inspect via the repo, run via `tmux-browser-bridge doctor` |
| Example panels.json | `examples/panels.example.json` | Seeded by `install.sh` automatically |

Rule of thumb: anything longer than ~500 chars ships as a file in the repo, never as an inline block another agent must retype.

## Part A — Onboarding flow

Run these steps in order. Each step has a concrete command, an expected outcome, and a fix-it path if it fails.

### A0. Are you in a WSL/Linux shell? *(prerequisite)*

```bash
uname -s    # should print Linux (or Darwin on macOS). If it prints MINGW64_NT-…, MSYS_NT-…, or anything Windows-y, STOP — you are in Windows-native bash and none of the bridge tooling will work here.
```

If you're in Windows-native bash, switch to WSL first:

```
wsl    # or open a fresh terminal labelled "Ubuntu" / your WSL distro
```

Every step from here onward assumes a WSL shell (or native Linux). This was Gap #1 in the 2026-05-11 onboarding test — fresh agents land in Windows bash and hit `tmux-bridge: command not found` before they even reach A1.

### A1. Is the bridge installed?

```bash
test -d ~/agent-editor/tools/bridge && echo INSTALLED || echo MISSING
```

- **INSTALLED** → skip to A2.
- **MISSING** → clone and install. **Important**: until the feature branch lands on `main`, you must explicitly check it out — `main` lacks the `tmux-browser-bridge` skill, the wrappers, the `doctor` command, the per-tab relay controls, and the token-persistence fix. Use:
  ```bash
  cd ~
  git clone -b feature/browser-bridge-cli https://github.com/demchukerik-id/browser-claude-bridge.git
  cd browser-claude-bridge
  ./install.sh
  ```
  The installer refuses to run as root (set `ALLOW_ROOT_INSTALL=1` only if you must), creates the bearer token at `~/.config/claude-web-bridge/token`, chowns the config dir to your user, and chmods all scripts executable.

### A2. Are the server and daemon running?

```bash
pgrep -af "server/server.py"        # bridge HTTP server on 127.0.0.1:7777
pgrep -af "daemon/cdp_daemon.py"    # CDP daemon that drives Chrome
```

- Both running → skip to A2.5.
- Either missing → start them. **Run as TWO separate steps** so the `$(...)` substitution doesn't get swallowed by a wrapper shell (Claude Code's Bash tool sometimes does `bash -lc "…"` which eats the `$`):
  ```bash
  # Step 1: server
  cd ~/agent-editor/tools/bridge
  setsid python3 server/server.py < /dev/null > /tmp/bridge.log 2>&1 &
  disown

  # Step 2: compute the WSL host IP standalone — verify it printed something
  CDP_HOST=$(ip route show default | awk '{print $3}')
  echo "CDP_HOST=$CDP_HOST"    # MUST show 172.x.x.1 or similar; if empty, abort

  # Step 3: start the daemon with the literal IP in the env var
  setsid env CDP_HOST=$CDP_HOST python3 daemon/cdp_daemon.py run < /dev/null > /tmp/cdp.log 2>&1 &
  disown

  sleep 2
  pgrep -af cdp_daemon.py    # must show the running pid
  ```
  The skill previously bundled all of this into one line; Gap #5 (the 2026-05-11 onboarding test) showed the bundled form silently fails when run through nested shell quoting.

### A2.5. Register a default agent

A fresh install has zero agents in the registry. `/send` requires `"to": "<agent-name>"` to match a registered agent or it returns `unknown agent fedbot, Registered: []`. The orchestrator's example dispatch and the `/check-flows` slash command both default to `fedbot`. Create it once:

```bash
TOK=$(cat ~/.config/claude-web-bridge/token)
curl -s -X POST -H "Authorization: Bearer $TOK" -H "Content-Type: application/json" \
  -d '{"name":"fedbot"}' http://127.0.0.1:7777/agents/create
```

Expected: `{"created":"fedbot",…}`. If you skip this, dispatches will fail with the `unknown agent` error and `doctor` will NOT catch it (doctor checks the auth path, not the registry).

### A3. Is the bridge Chrome running with `--remote-debugging-port=9222`?

The bridge can only talk to a Chrome instance that exposes the DevTools protocol.

Probe whether the right Chrome is already up:
```bash
curl -s http://$(ip route show default | awk '{print $3}'):9222/json/version | head -3
```

- Got JSON back → that Chrome is already running, skip to A4.
- Connection refused or timeout → start it. **Ask the operator which mode they want** before launching:

#### Mode A — Profile picker (recommended for first run)

Launches Chrome's "Who's using Chrome?" picker against the REAL Chrome user-data-dir, so the operator can pick a profile that's already signed into claude.ai instead of signing in again in a throwaway profile. **The operator must close all running Chrome windows first** — Chrome only allows one process per user-data-dir, so a running Chrome will hijack the launch and the `--remote-debugging-port` flag will be silently dropped.

Ask the operator: *"Close all Chrome windows, then tell me to proceed. The bridge will reopen Chrome with the profile picker so you can pick which account to use."*

After the operator confirms Chrome is closed:
```bash
cmd.exe /c start "" /B "C:\Program Files\Google\Chrome\Application\chrome.exe" \
  --show-profile-picker \
  --remote-debugging-port=9222 \
  --remote-debugging-address=0.0.0.0 \
  --no-first-run \
  --no-default-browser-check
```

Chrome opens the picker (see `pictures/screenshots` for what it looks like). The operator clicks a profile; that profile becomes the bridge Chrome until they close it. Re-probe with `curl http://…:9222/json/version` — JSON back means CDP is up.

> **Why not `--profile-directory=<name>`?** That flag silently falls back to the Default profile if the named profile doesn't exist, which masks user mistakes. The picker forces an explicit choice and avoids the confusing fallback.

#### Mode B — Dedicated bridge profile (CI/automation)

Launches a separate `chrome-debug` user-data-dir that lives alongside the operator's real Chrome — they can keep working in their everyday Chrome while the bridge drives a parallel one. **First launch will require signing into claude.ai in the new profile.** Use this mode when:
- The operator can't close their real Chrome (active work in tabs)
- You're scripting the launch and don't want the picker prompt
- You want the bridge state isolated from the operator's daily browsing

**Use `cmd /c start /B`, NOT `Start-Process`**. Start-Process can be hand-off-hijacked by an already-running Chrome via ShellExecute, and the new `--remote-debugging-port=9222` flag silently gets dropped (gap #6 from the 2026-05-11 onboarding test):
```bash
cmd.exe /c start "" /B "C:\Program Files\Google\Chrome\Application\chrome.exe" \
  --user-data-dir="C:\Users\$USER\AppData\Local\chrome-debug" \
  --remote-debugging-port=9222 \
  --remote-debugging-address=0.0.0.0 \
  --no-first-run \
  --no-default-browser-check
```
Replace `$USER` with your Windows username if WSL's `$USER` doesn't match (`cmd.exe /c echo %USERNAME%` from WSL prints it).

If `curl` still gives `Connection reset` after this, an existing Chrome master process hijacked the launch despite the separate `--user-data-dir`. Last resort: close all chrome.exe (`powershell.exe -Command "Stop-Process -Name chrome -Force"` — warn the user; they lose their tabs), then re-run the `cmd /c start /B` form.

**Linux** (either mode):
```bash
google-chrome \
  --show-profile-picker \
  --remote-debugging-port=9222 \
  --no-first-run --no-default-browser-check &
```
Drop `--show-profile-picker` and add `--user-data-dir="$HOME/.local/share/chrome-debug"` for Mode B.

### A4. Tell the user where to load the extension

**MANDATORY OUTPUT — DO NOT SKIP.** Print BOTH the WSL-form path AND the Windows UNC form (Chrome's Load-unpacked dialog opens in Explorer and needs the UNC form):

```bash
WSL_PATH=$(realpath ~/agent-editor/tools/bridge/extension)
echo "Load this folder in chrome://extensions:"
echo "  WSL form:    $WSL_PATH"
echo "  Windows UNC: \\\\wsl.localhost\\Ubuntu$WSL_PATH"
```

Then guide the user with this exact paragraph:

> Open `chrome://extensions/` in the bridge Chrome (the one with the debug profile, not your regular Chrome).
> Toggle **Developer mode** on (top right).
> **First**: if any existing `browser-claude-bridge` entry is already listed (left over from a previous install), click **Remove** on each one. Loading unpacked does NOT replace prior entries — each Load-unpacked creates a parallel extension with its own `chrome.storage`, leading to red `AUTH` badges that look like the new install is broken. *(Gap #10 from the 2026-05-11 onboarding test.)*
> **Then**: click **Load unpacked** and select the Windows UNC path above.
> When the extension installs, its popup button appears in the toolbar.

### A5. Paste the bearer token into the extension popup *(HARD CHECKPOINT — do not advance until confirmed green)*

**MANDATORY OUTPUT — DO NOT SKIP.** Print the token AND a clear instruction to the user, in the SAME reply as A4. Then STOP and wait for the user to confirm a green badge before continuing.

```bash
echo "Paste this into the extension popup's Settings → Bearer token, then click Save:"
cat ~/.config/claude-web-bridge/token
```

The user instruction (issue verbatim, on one line):
> Open the extension popup in the bridge Chrome → expand **Settings** → paste the token above into the **Bearer token** field → **Save**. The badge in the header should flip from red `auth` to green `ok`. Confirm green before I continue.

The popup auto-validates on save. A green `ok` badge means authenticated; red `auth` means the token didn't match. The token is long-lasting — once pasted it survives forever; server restarts do NOT change it (unless you ran `--rotate-token` explicitly).

**Why this is a hard checkpoint:** a fresh install regenerates the token. The popup's chrome.storage may still hold the OLD token from a previous install — so the user sees red `AUTH` even though everything looks installed. Without explicit print + paste instruction, the user is left guessing what value to enter. *(Gap #9 from the 2026-05-11 onboarding test.)*

### A6. Verify end-to-end with `doctor`

```bash
~/agent-editor/tools/bridge/scripts/browser-bridge doctor
```

Expected: every line shows `[OK]` except maybe a `[WARN]` for `tmux-bridge` if the optional reply-relay isn't installed (the bridge still works without it; replies just don't auto-stream into your tmux pane).

Failures map to fixes:

| Doctor line | Fix |
|---|---|
| `token file empty` | `python3 server/server.py --rotate-token` then re-paste in popup |
| `server unreachable` | go back to A2 |
| `auth check failed` | popup token doesn't match the file — re-paste, or rotate |
| `cdp_daemon NOT detected` | go back to A2 |
| `CDP unreachable` | go back to A3 |
| `no sidepanel.html in CDP` | open Claude for Chrome in the bridge Chrome, then any chat / side panel |
| `tmux-bridge not found in PATH` | install `smux`/`tmux-bridge` if you want auto-relayed replies, otherwise ignore |

### A7. Open a side panel so the bridge has something to talk to

In the bridge Chrome, open any tab (e.g. `https://google.com`). Click the orange Claude for Chrome icon in the toolbar — the side panel opens. The bridge extension pushes panel info to the server within ~3 seconds.

Confirm:
```bash
~/agent-editor/tools/bridge/scripts/tmux-browser-list
```

You should see at least one row (kind `discovered`, name from the tab group title, with a `%N` short alias).

### A8. Start the reply-relay watcher

Without a watcher, browser-agent replies only come back via the *blocking* `tmux-browser-bridge message` call. Any reply that arrives later — say, after the user clicks **Approve** on a Claude for Chrome consent gate, or any volunteer follow-up the side panel emits — is silently lost. The watcher polls the bridge every 3 s and **types each newly-settled reply into your tmux pane via `tmux-bridge`**, so out-of-band messages reach you the same way an inter-pane message would.

```bash
# 1. Copy the template (lives in the repo) into a user-owned dir.
#    IMPORTANT: use ~/bb-watcher (no dot prefix). Avoiding ~/.bb-watcher dodges
#    the "root-owned legacy dir" trap from Gap #14 of the 2026-05-11 test.
mkdir -p ~/bb-watcher
cp ~/agent-editor/tools/bridge/scripts/bb-watcher.sh.example ~/bb-watcher/watch.sh
sed -i 's|WD=~/.bb-watcher|WD=~/bb-watcher|g' ~/bb-watcher/watch.sh

# 2. Set TARGET_LABEL to the tmux pane that should receive browser replies.
#    Look it up first: tmux-bridge list. Then edit the script:
#    open ~/bb-watcher/watch.sh and change TARGET_LABEL=<your-pane-label>
#    (default in the example is "new-agent"; change to "orchestrator" or whatever).

# 3. Set TABS to the panel tab_ids you want to watch (comma-less, space-separated).
#    Look them up with: scripts/tmux-browser-list   (TAB_ID column)
#    Then edit ~/bb-watcher/watch.sh: TABS=(<id1> <id2> ...)

chmod +x ~/bb-watcher/watch.sh

# 4. Run it backgrounded.
nohup bash ~/bb-watcher/watch.sh > ~/bb-watcher/watch.log 2>&1 &
disown

# 5. Verify.
pgrep -af bb-watcher/watch.sh
tail ~/bb-watcher/watch.log
```

When a browser agent settles a new reply, the watcher's next 3-s tick types it into your `TARGET_LABEL` pane prefixed by `[browser-bridge from:claude-panel at:tab/<id> ts:<ts>]`. That looks exactly like a `tmux-bridge` message from another pane — handle it the same way.

**You're done.** Move to Part B.

---

## Part B — Daily usage

The `tmux-browser-bridge` CLI is **the only thing you need for normal operation**. Every command mirrors a `tmux-bridge` command for symmetry.

### B0. Set your sender identity once (gap #3)

Before sending anything, label this pane with your agent name so replies and logs identify you, not a raw `%N`:

```bash
tmux-bridge name $TMUX_PANE <your-label>    # e.g. tmux-bridge name $TMUX_PANE orchestrator
```

Replies you receive will arrive with a canonical header (gap #2):

```
[tmux-bridge from:<sender> pane:%N at:<window>:<pane>.<index>] <body>
[browser-bridge from:<panel-name> at:tab/<tab_id> ts:<unix-ts>] <body>
```

Always preserve this header verbatim when relaying — do not abbreviate or strip it.

### Quick reference

```
tmux-browser-list                              List all browser panels with their %N aliases
tmux-browser-bridge list                       Same as above (long form)
tmux-browser-bridge read <target> [n_chars]    Read last reply text from a panel
tmux-browser-bridge type <target> <text>       Type into the panel input — no submit
tmux-browser-bridge keys <target> <key>        Send a key (Enter, Escape, ...)
tmux-browser-bridge message <target> <text>    Send + wait for the chat's reply
tmux-browser-bridge name <target> <label>      Rename a panel (panels.json + Chrome tab group)
tmux-browser-bridge resolve <label>            Print the tab_id for a label
tmux-browser-bridge id                         Print this caller's identity
tmux-browser-bridge doctor                     Pre-flight health check
```

`<target>` accepts: **friendly name** | **`%N` alias** | numeric **`tab_id`**.

### Symmetry with tmux-bridge

| Communication direction | Tool |
|---|---|
| tmux pane → tmux pane | `tmux-bridge message <pane>` |
| tmux pane → browser side panel | `tmux-browser-bridge message <panel>` |
| browser side panel → tmux pane | watcher daemon: `~/.bb-watcher/watch.sh` types the reply into the target pane via `tmux-bridge` |

So a terminal-agent reading "I got a reply from a browser agent" sees the same kind of `[browser-bridge from:… at:tab/…]` prefix that `[tmux-bridge from:… pane:…]` would produce — and acts on it the same way.

### Read-act-read cycle (same as tmux-bridge)

```bash
tmux-browser-bridge read shopify-flow-monitor 20
tmux-browser-bridge type shopify-flow-monitor 'open admin.shopify.com'
tmux-browser-bridge read shopify-flow-monitor 20
tmux-browser-bridge keys shopify-flow-monitor Enter
# STOP. Do not poll. The agent's reply lands in YOUR tmux pane via the relay.
```

Or one-shot:

```bash
tmux-browser-bridge message shopify-flow-monitor 'open admin.shopify.com and reply with the URL after sign-in'
```

### Renaming an agent — both names at once

A browser side panel has TWO names that get out of sync if you only rename one:

- The **registered name** in `~/.config/claude-web-bridge/panels.json` (what dispatchers address)
- The **Chrome tab group title** (what the user sees in the strip)

Use:
```bash
tmux-browser-bridge name "Dota 2 hero stats lookup" dota-research
```

This renames **both** in one shot. Constraints: alnum/dash/underscore only, the panel must be registered, `panels.json` can be root-owned from a legacy sudo install, and a multi-Chrome setup has an orphan-poll race.

### Routing replies (per-agent)

Each browser agent's replies route to a single tmux pane. The default target is `orchestrator`. To change:

```bash
TOK=$(cat ~/.config/claude-web-bridge/token)
H="Authorization: Bearer $TOK"

# list available targets
curl -s -H "$H" http://127.0.0.1:7777/tmux-panes

# route THIS browser panel's replies to the codex pane instead
curl -s -X POST -H "$H" -H "Content-Type: application/json" \
  -d '{"tab_id":<N>,"target":"codex"}' http://127.0.0.1:7777/relay-target
```

Or use the extension popup — each agent row has a dropdown for this.

### Don't block waiting for a browser-agent reply

The bridge already has two return paths: the long-poll on `message`, AND the watcher that types replies into your tmux pane with a canonical header. Use the second one — **dispatch fire-and-forget** and keep working:

```bash
# Fire-and-forget dispatch via the raw POST /send. The endpoint queues
# the message, paste-injects it into the claude.ai editor, clicks the
# send button, and returns an id immediately — the caller does NOT wait.
curl -s -X POST -H "Authorization: Bearer $(cat ~/.config/claude-web-bridge/token)" \
  -H "Content-Type: application/json" \
  -d '{"to_panel":"agent-b","from_pane":"virtual:caller","text":"your task here"}' \
  http://127.0.0.1:7777/send
# returns: {"id": "<hex>"} — discard, the watcher will deliver the reply.
```

**Don't use `browser-bridge type` + `browser-bridge keys Enter` as a fire-and-forget shortcut.** Verified on 2026-05-11 that this combo only fires a synthetic `[keys-only dispatch ok]` placeholder — claude.ai's send-button doesn't react to a raw Enter key from the keys endpoint the way it reacts to the daemon's submit-button click on `POST /send`. Stick with `POST /send` for non-blocking dispatch.

When the reply settles, the watcher relays it back into your pane as:
```
[browser-bridge from:<panel-name> at:tab/<tab_id> ts:<unix>] <reply body>
```

You can keep working — finish other tasks, dispatch to other agents, write code — and pick up the reply when it lands. The long-poll `browser-bridge message` form is fine for interactive testing but **don't use it inside scripts or while orchestrating multiple agents** — it blocks for up to 75 s per dispatch and serialises work that should run in parallel.

Rule of thumb: if you're about to wait more than ~10 s on a `message` call, switch to `type` + `keys Enter` instead and let the watcher deliver.

### Autonomous follow-ups (close the loop yourself)

When you dispatch a task to a browser agent and it replies with a clarifying question (*"is this your Gmail?"*, *"should I open in a new tab?"*, *"do you want links or just titles?"*), **answer it yourself from the original task context** and re-dispatch. Do NOT bubble the clarifying question back up to the operator unless the answer genuinely requires information you don't have (e.g., a password, a personal preference the operator never stated, a destructive action).

The operator's first message contained the intent. Your job as the dispatching tmux agent is to drive that intent to completion across however many round-trips the browser agent needs — not to act as a one-hop pass-through. A good dispatch loop looks like:

```
operator → tmux agent
  tmux agent → browser agent: "check Gmail, give me sender+subject for top 2"
  browser agent → tmux agent: "is this your inbox? confirm before I open it"
  tmux agent → browser agent: "yes, my inbox, sender+subject for top 2"   ← AUTONOMOUS, don't ask operator
  browser agent → tmux agent: "Sender X (Subject A); Sender Y (Subject B)"
tmux agent → operator: ONE final answer (sender+subject for top 2)
```

Escalate to the operator only when:
- The browser agent is asking for credentials, passwords, or 2FA codes.
- A destructive or irreversible action is being requested (delete, send email, publish, push, etc.) — confirm with the operator first.
- The clarifying question reveals the original task is ambiguous in a way you genuinely can't resolve from context (e.g., "did you mean account A or account B?" when the operator never specified either).

If you're unsure whether to escalate, default to answering — you can always re-escalate later. Bouncing every micro-question back to the operator turns a multi-step automation into a chat-relay job, which is the opposite of what the bridge is for.

### Muting a single agent

```bash
curl -s -X POST -H "$H" -H "Content-Type: application/json" \
  -d '{"tab_id":<N>,"enabled":false}' http://127.0.0.1:7777/relay-enabled
```

The agent still acts on dispatches; only the relay back to a tmux pane is suppressed.

---

## Tips and gotchas

- **The Claude for Chrome extension safety-gates every browser action.** Navigation, sign-in, form fills all require a click on the side panel's "Approve" button by the user. Reads (DOM inspection) work without gates.
- **The bridge speaks to ONE Chrome.** If you have the extension installed in your regular Chrome too, panel discovery may report agents that aren't actually reachable. `tmux-browser-bridge doctor` cross-checks the extension's reported panels against the daemon's CDP targets and warns about orphans.
- **Token is long-lasting.** Once pasted in the popup it survives forever; rotate explicitly via `python3 server/server.py --rotate-token` only.
- **`%N` aliases are not stable across restarts.** Use friendly names (set via `name`) for anything you'll script.
- **One panel per chat.** Concurrent dispatches to the same panel serialize.
- **Reply-relay TTL is 3 s.** If you `message`d an agent and the next dispatch arrived before the previous reply settled, the watcher may report `[bridge error]` to the orchestrator pane — re-dispatch.
- **`tmux-bridge type` silently truncates long payloads (gap #7).** Anything past ~500 chars is dropped without warning. For long instructions either (a) split into multiple `type` calls, or (b) write the payload to a file in the repo and point the receiving agent at it via `gh api …/contents/…` (see the "Files referenced from this SKILL" table at the top).
- **Popup `%N` alias ≠ CLI `%N` alias (gap #16).** The Chrome extension popup numbers panels using a persistent `chrome.storage.shortIndices` map, so a panel might show as `%12` in the popup but `%0` in `tmux-browser-list` — they refer to the same panel. **Address panels by friendly name or `tab_id`, never by `%N`, when scripting.** Use `%N` only as a human glance-reference within a single context (popup OR CLI), never as a stable identifier across them.
- **Refuse destructive actions without explicit confirmation (gap #8).** If a step suggests `sudo`, `chown`, `pkill -9`, `rm -rf`, or anything that touches another user's files, STOP and ask the operator. The 2026-05-11 onboarding test validated this behaviour explicitly — the new-agent correctly refused to escalate sudo on a root-owned watcher dir and waited for guidance instead of guessing.

For deeper docs once you're operating: `README.md` (install, CLI, HTTP API), `notes/patch-notes.md` (what is still to build), `notes/fix-notes.md` (bugs found, causes, fixes).

# Reference

CLI commands, the HTTP API and how a message travels. Setup is in the [README](../README.md).

## browser-bridge CLI

A single binary that mirrors `tmux-bridge`'s interface for the browser side. Add `scripts/` to your `PATH` to use it bare.

`<target>` accepts friendly name (`fedbot-research`), short alias (`%0`), or raw tab_id.

| Command | Description |
|---|---|
| `browser-bridge list` | Show all panels — registered + discovered, with their `%N` aliases |
| `browser-bridge read <target> [n_chars]` | Print the last reply text captured from a panel |
| `browser-bridge type <target> <text>` | Type text into the panel input — no submit |
| `browser-bridge keys <target> <key>` | Press a key (`Enter`, `Escape`, `Tab`) in the panel |
| `browser-bridge message <target> <text>` | Send + wait for the chat's reply, print it |
| `browser-bridge name <target> <label>` | Rename a panel in BOTH `panels.json` AND the Chrome tab group title. Flags: `--chrome-title` (override source), `--skip-chrome` (panels.json only). |
| `browser-bridge resolve <label>` | Print the `tab_id` for a label |
| `browser-bridge id` | Print this caller's identity (the pane replies are pasted into) |
| `browser-bridge open-panel [--account A] [--url U]` | Open a new tab and its Claude side panel in the bridge window of that account by pressing Ctrl+T and Alt+W, and print the panel's tab_id. The panel is claimed for the calling pane (no greeting, no announce elsewhere, no `--force` needed). The first run per account sets Alt+W in chrome://extensions/shortcuts when it is missing. Keys are pressed only after the window is verified in front (`windows/window-keys.ps1`). |
| `browser-bridge close-panel <target>` | Close the panel's whole Chrome tab group (the panel's tab and every tab it opened). The chat stays in claude.ai history. |
| `browser-bridge delete-chat <target>` | Delete the panel's claude.ai chat through its title menu, then close the whole tab group. Refuses while the panel is still answering. |
| `browser-bridge doctor` | Pass/fail report for every prerequisite (token, server, auth, daemon, CDP, sidepanel.html, orphan panels, tmux-bridge). Names the layer that failed: if Chrome is up on 9333 but the WSL-facing forwarder on 9334 is gone, it restarts the forwarder itself and re-probes. Warns when more than one daemon is polling. |
| `bridge-daemon status\|stop\|start\|restart` | The only safe way to restart the CDP daemon (`scripts/daemon-restart`). Finds it by process argv and skips its own ancestors. Do not `pkill -f cdp_daemon`, it matches the shell that runs it. |
| `browser-bridge forget <target>` | Drop a single panel from `panels.json` (does not touch its tab). Use after closing a chat externally. |
| `browser-bridge forget-stale --yes` | Drop every registered panel whose tab is no longer open. Reads the extension-pushed `/tabs` inventory. |
| `browser-bridge kill-agents --yes` | Close every registered panel tab via the extension control channel; browser stays running. Wrapper: `tmux-browser-bridge-kill-agents`. |
| `browser-bridge kill-all --yes` | `kill-agents` + close every window of the bridge Chrome. Server/daemon/watcher stay running. Wrapper: `tmux-browser-bridge-kill-all`. |
| `tmux-open-browser` | Launch the bridge Chrome with `--remote-debugging-port=9333` (the Windows forwarder fronts it on 9334 for WSL). Defaults to Mode A (`--show-profile-picker` against your real user-data-dir); add `--debug-profile` for Mode B (isolated `chrome-debug` profile). Idempotent. |

`install.sh` symlinks all six wrappers into `~/.local/bin` so they're on `PATH` in any login shell. If `~/.local/bin` isn't already on `PATH`, the installer prints the one-line `export` hint.

Sender identity is resolved from `$BB_SENDER`, then `$TMUX_PANE`, then falls back to `virtual:<hostname>:<pid>`.

## Operations: route + mute per agent

Each browser-agent row in the extension popup has two extra controls:

- **Per-agent ON/OFF toggle** — when OFF, the agent still acts but its replies are not typed into a terminal pane. A trailing `*` on the label marks an explicit override; double-click to clear and follow the default.
- **Per-agent target dropdown** — pick which labeled tmux pane receives this agent's replies. Defaults follow the "Reply relay default target" picker below the list.

Equivalent HTTP API:

```bash
TOK=$(cat ~/.config/claude-web-bridge/token); H="Authorization: Bearer $TOK"

# enumerate available tmux panes as targets
curl -s -H "$H" http://127.0.0.1:7777/tmux-panes | python3 -m json.tool

# read state
curl -s -H "$H" http://127.0.0.1:7777/relay-enabled
curl -s -H "$H" "http://127.0.0.1:7777/relay-enabled?tab_id=<N>"
curl -s -H "$H" http://127.0.0.1:7777/relay-target

# write state
curl -s -X POST -H "$H" -H "Content-Type: application/json" \
  -d '{"tab_id":<N>,"enabled":false}' http://127.0.0.1:7777/relay-enabled
curl -s -X POST -H "$H" -H "Content-Type: application/json" \
  -d '{"tab_id":<N>,"target":"codex"}' http://127.0.0.1:7777/relay-target
```


## Token lifecycle

First run generates a bearer token at `~/.config/claude-web-bridge/token`. The server **never regenerates it silently** — server restarts, reboots, and WSL restarts all preserve it, so the popup's pasted value stays valid forever. The startup log only ever shows a `sha8=<8 hex>` prefix; the full secret never lands in `/tmp/bridge.log`.

Rotate explicitly when needed (compromise, periodic hygiene, fresh identity):

```bash
python3 server/server.py --rotate-token
```

The new value is printed once; paste it into the extension popup → Save.

## HTTP API

Bearer-auth on every route via `Authorization: Bearer <token>`.

| Route | Description |
|---|---|
| `POST /send` | Queue a task. Body: `{to_panel, from_pane, text}` → returns `{id}` |
| `GET /reply?id=X&wait=N` | Long-poll for the reply. Blocks up to N seconds. |
| `GET /panels/all` | All known panels (registered + discovered) with `%N` aliases |
| `GET /panels/activity` | Live state — `streaming_tab_ids`, `working_tab_ids`, `last_active_tab` |
| `POST /panels/discovered` | Extension push — current Chrome tab groups |
| `POST /tabgroups/rename` | Rename a Chrome tab group via the extension |
| `POST /bookmarks/rename` | Rename a Chrome bookmark folder |
| `GET /health` | Server status |

Full reference: [skills/browser-claude-bridge/SKILL.md](../skills/browser-claude-bridge/SKILL.md).

## How it works

```
your script             bridge server          CDP daemon         Claude side panel
    │ POST /send             │                      │                     │
    │───────────────────────▶│ outbox.append(item) │                     │
    │ ◀── {id, queued} ──────│ ────────────────────▶│ Input.insertText    │
    │                        │                      │ click send ───────▶ │
    │ GET /reply?wait=60     │                      │                     │
    │ (block on Condition)   │                      │ poll DOM            │
    │───────────────────────▶│ ◀── POST /reply ──── │ ◀── reply text ─────│
    │ ◀── {text, …} ─────────│                      │                     │
```

End-to-end on a short prompt is ~5 s (most of which is Claude generating). The post-stream tail (Claude finished → caller has the text in hand) is **~400 ms**.

Since the September 2026 Claude for Chrome update the chat UI is not in `sidepanel.html` itself but in a cross-origin iframe at `https://claude.ai/cic/...`. That iframe is a separate CDP target, listed by `/json` with `parentId` equal to the panel page's `id`, and it is the only place the composer, the send button and the assistant turns exist. The daemon resolves it with `chat_frame_target()` and does all DOM work there. The panel page is still used for anything that needs the extension context (`chrome.tabs`, `chrome.scripting`).

Replies for a tmux sender are pasted straight into that pane by the server and submitted, even while the agent there is mid-turn (Claude Code queues them). They are not buffered for `GET /reply`; only `virtual:` senders long-poll.

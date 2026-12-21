# browser-claude-bridge

Send tasks from your terminal to Claude for Chrome side panels and get the replies back in the same terminal.

Each side panel becomes an agent you address by name or short alias (`/br1`). Scripts and terminal agents open panels, send messages, and get the replies pasted into their tmux pane. It uses your logged-in browser session, so no API key is needed.

```bash
browser-bridge open-panel                       # new tab with a Claude side panel
browser-bridge message /br1 "Open example.com and tell me the page title."
browser-bridge list                             # every panel the bridge can see
```

## Requirements

- Windows 10 or 11 with WSL2 (Ubuntu). Opening panels uses Windows key automation.
- Python 3.10+ in WSL and on Windows, plus git, curl and tmux in WSL.
- Google Chrome with the Claude for Chrome extension, signed in to claude.ai.
- `tmux-bridge` from smux on PATH, so replies can be pasted into tmux panes.

## Install

```bash
git clone https://github.com/demchukerik-id/browser-claude-bridge.git ~/agent-editor/tools/bridge
cd ~/agent-editor/tools/bridge && ./install.sh
bridge-ready
```

`install.sh` creates a token and the config folder `~/.config/claude-web-bridge/`, and links the CLIs into `~/.local/bin`. `bridge-ready` starts the server, the CDP daemon and a separate debug Chrome window. In that window:

1. Sign in to Google and claude.ai, and install Claude for Chrome.
2. Open `chrome://extensions`, turn on Developer mode, click **Load unpacked**, and pick `ui/extension` from the repo (`\\wsl$\Ubuntu\home\<you>\browser-claude-bridge\ui\extension`).
3. Open the bridge extension popup and paste the token from `cat ~/.config/claude-web-bridge/token`.
4. Set `"default"` in `~/.config/claude-web-bridge/accounts.json` to the Google account of that window.

Run `bridge-ready` again. Every line says `[OK  ]` and the last says `READY`. The full walkthrough is in [docs/NEW-PC-SETUP.md](docs/NEW-PC-SETUP.md).

## Usage

| Command | What it does |
|---|---|
| `browser-bridge open-panel [--url U] [--name N]` | Open a tab with a Claude side panel. The panel is bound to your pane. |
| `browser-bridge message <target> <text>` | Send a message and wait for the reply. |
| `browser-bridge list` | Show all panels with their aliases. |
| `browser-bridge read <target>` | Print the panel's last reply. |
| `browser-bridge close-panel <target>` | Close the panel's tab group. The chat stays in claude.ai. |
| `browser-bridge delete-chat <target>` | Delete the chat, then close its tab group. |
| `bridge-doctor` | Check every part of the bridge and name the one that failed. |

`<target>` is a name, an alias such as `/br1`, or a tab id. The full CLI and the HTTP API are in [docs/REFERENCE.md](docs/REFERENCE.md).

Write messages the way a person would type them. Claude for Chrome refuses text that looks machine-made, such as bracketed tags, role prompts or reply-format rules.

### Extension popup

- One row per panel, with the tmux pane its replies go to and an on/off switch.
- **FADE** keeps videos playing at a lower volume while you work in another app, and restores the volume when Chrome is in front again.
- **DASH** opens the web dashboard.

### Agent skill

`skills/browser-claude-bridge/` teaches a coding agent (Claude Code, Codex) to use the bridge:

```bash
ln -s ~/agent-editor/tools/bridge/skills/browser-claude-bridge ~/.claude/skills/
```

## Configuration

Settings live in `~/.config/claude-web-bridge/`.

| File | Purpose |
|---|---|
| `token` | Shared by the server and the extension. Rotate with `python3 server/server.py --rotate-token`. |
| `accounts.json` | Default Chrome account, window titles, short aliases ([example](examples/accounts.example.json)). |
| `panels.json` | Friendly names for panels ([example](examples/panels.example.json)). |
| `alert.env` | Optional Slack alerts: `BRIDGE_ALERT_CHANNEL` and `BRIDGE_ALERT_ACCOUNT`. |

## Uninstall

```bash
~/agent-editor/tools/bridge/install.sh --uninstall
rm -rf ~/.config/claude-web-bridge ~/agent-editor/tools/bridge
```

Remove the extension in `chrome://extensions`. On Windows, delete `%LOCALAPPDATA%\chrome-debug` if you no longer need the debug profile.

## Troubleshooting

- **No reply comes back.** Run `bridge-doctor`. It names the failing part and restarts the Windows CDP forwarder when that is the cause.
- **`open-panel` says "no account".** Set `"default"` in `accounts.json` or pass `--account <email>`.
- **"no window titled ...".** The debug Chrome is closed or has another title. Run `bridge-ready`, or set the title under `window_names` in `accounts.json`.
- **The daemon is stuck.** Run `bridge-daemon restart`. `pkill -f cdp_daemon` also kills the shell that runs it.
- **The extension shows 401.** Paste the token again from `~/.config/claude-web-bridge/token`.

claude.ai changes its page often, so selectors can break after an update. Automated use of claude.ai is a grey area under Anthropic's terms. For production automation, use the Claude API.

## License

MIT. See [LICENSE](LICENSE).

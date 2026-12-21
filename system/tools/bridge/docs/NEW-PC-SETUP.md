# Full setup

This is for a Windows PC running WSL2 (Ubuntu). The bridge keeps no
screenshots or transcripts of browser-agent work.

Nothing in the repo is tied to one PC. Windows paths are looked up at run time
(`scripts/_winenv.sh`), so the Windows username can be anything.

## Prerequisites

| What | Check |
|---|---|
| WSL2 with systemd | `/etc/wsl.conf` has `[boot]` `systemd=true`. If you add it, run `wsl --shutdown` from Windows |
| python3, git, curl, tmux | `python3 --version && git --version && tmux -V` |
| `tmux-bridge` on PATH (from smux) | `command -v tmux-bridge` |
| Python on **Windows** | `cmd.exe /c python --version`. The CDP forwarder runs on the Windows side |
| Google Chrome on Windows | `C:\Program Files\Google\Chrome\Application\chrome.exe` |
| Composio CLI, logged in | `~/.local/bin/composio whoami`. Only needed for Slack alerts |

## Steps

1. **Get the code.** It must live at `~/agent-editor/tools/bridge`.
   ```bash
   git clone https://github.com/demchukerik-id/browser-claude-bridge.git ~/agent-editor/tools/bridge
   ```
2. **Install.** `cd ~/agent-editor/tools/bridge && ./install.sh` (not as root). It
   creates the token and config, links every CLI into `~/.local/bin`, copies the
   forwarder to `%LOCALAPPDATA%`. Make sure `~/.local/bin` is on PATH.
3. **Chrome debug profile.** The bridge drives a separate Chrome user-data-dir at
   `%LOCALAPPDATA%\chrome-debug`, never your normal profile. Start it once with
   `bridge-ready`. In the window that opens, sign in to the Google accounts the
   agents use, install *Claude for Chrome*, and load the bridge extension
   (`chrome://extensions`, Developer mode, Load unpacked, pick
   `ui/extension` from the repo through `\\wsl$\...`). Paste the token from
   `~/.config/claude-web-bridge/token` into the extension popup.
4. **Profile group (optional).** `bridge-profiles --list` shows the signed-in
   profiles it will open. To choose them yourself, put one profile directory
   per line in `~/.config/claude-web-bridge/profile-group`.
5. **Accounts.** Set `"default"` in `~/.config/claude-web-bridge/accounts.json`
   to the Google account of the bridge Chrome window (see
   `examples/accounts.example.json`).
6. **Slack alerts (optional).** Put `BRIDGE_ALERT_CHANNEL=<channel or DM id>` and
   `BRIDGE_ALERT_ACCOUNT=<Composio Slack connection>` in
   `~/.config/claude-web-bridge/alert.env`, then run
   `bridge-alert --test "hello from $(hostname)"`.
7. **Bring it up.** Run `browser-bridge open-panel` (add
   `--account <email>` for another profile). Claude for
   Chrome has no Windows shortcut out of the box, so this first run sets
   Alt+W in chrome://extensions/shortcuts, prints `[setup] Claude shortcut
   set to Alt+W`, and opens the panel. Then run `bridge-ready`. Every line
   must say `[OK  ]` and it ends with `READY`.

## Verify end to end

```bash
browser-bridge list                         # note a panel alias, e.g. /br1
browser-bridge message /br1 "Open https://example.com and tell me the page title."
```

The reply lands in your pane.

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `CDP_PORT` | `9334` | WSL-facing forwarder port (Chrome itself is on 9333) |
| `BRIDGE_WIN_LOCALAPPDATA` / `BRIDGE_WIN_USERPROFILE` | auto | Only if `cmd.exe` lookup fails |
| `BRIDGE_PROFILE_GROUP` | signed-in profiles | e.g. `Default,Profile 3` |

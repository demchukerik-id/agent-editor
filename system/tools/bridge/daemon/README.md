# cdp-daemon

External CDP daemon that drives the Claude Chrome extension's side panel
(reachable via `chrome.debugger`-equivalent CDP, but only from outside Chrome
because cross-extension isolation blocks any in-Chrome path).

## Launch Chrome with the debug port

**Close all Chrome windows first** (Chrome ignores the flag if another instance
of the same profile is running). Then from PowerShell on Windows:

```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" `
  --remote-debugging-port=9333 `   # Windows: forwarder exposes it on 9334 to WSL
  --remote-debugging-address=0.0.0.0
```

`--remote-debugging-address=0.0.0.0` is required so the daemon (in WSL) can
reach Chrome's debug port across the WSL/Windows boundary. **Security caveat:**
this binds the debug port on all interfaces of your Windows machine. Anyone
who can reach your machine on TCP/9333 (or the 9334 forwarder) can drive your browser. Run only on
trusted networks; `netsh advfirewall` block is recommended.

After Chrome is up, **open the Claude side panel** by clicking the orange
Claude icon in the top-right toolbar. The panel must be visible/loaded before
the daemon can find its CDP target.

## Verify Chrome is reachable

```bash
python3 ~/agent-editor/tools/bridge/daemon/cdp_daemon.py targets
```

You should see a `★`-marked line for `chrome-extension://fcoe.../sidepanel.html`.

## Discover the side panel DOM

Once the panel is open and reachable:

```bash
python3 ~/agent-editor/tools/bridge/daemon/cdp_daemon.py discover
```

This dumps inputs, buttons, and message-like containers. Share the JSON output
so the selectors can be picked.

## Run the daemon

After selectors are picked and the send/reply logic is implemented:

```bash
python3 ~/agent-editor/tools/bridge/daemon/cdp_daemon.py run
```

Then, from any tmux pane:

```bash
~/agent-editor/tools/bridge/bin/claude-web send --mode sidepanel "your prompt"
```

The reply will be delivered into the originating pane via tmux-bridge, same as
the existing tab mode.

## Limitations

- Chrome must be relaunched with the debug flag every time you restart it.
- The yellow "is being debugged" infobar appears in Chrome and cannot be hidden.
- The side panel must remain open while the daemon is running.
- Selectors are guesses against the Claude extension's internal HTML, which is
  not a public API and will change without notice.
- Likely violates Anthropic's terms for the Claude extension. Personal use only.

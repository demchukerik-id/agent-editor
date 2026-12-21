# tmux-browser-bridge — startup path

One sentence per step. Skip a step if its check already passes.

1. **`tmux-open-browser`** — launch the bridge Chrome with `--remote-debugging-port=9222` (add `--debug-profile` if your real Chrome is open and you don't want to close it).
2. **Load the extension (first install only)** — in the bridge Chrome go to `chrome://extensions/`, enable Developer mode, Load unpacked → `\\\\wsl.localhost\\Ubuntu\\home\\<user>\\browser-claude-bridge\\extension`.
3. **Reload the extension (any time `background.js` changed)** — click the ↻ icon on the `browser-claude-bridge` card at `chrome://extensions/`.
4. **Start the bridge server** — `cd \~/agent-editor/tools/bridge \&\& nohup python3 server/server.py > /tmp/bridge-server.log 2>\&1 \& disown`.
5. **Start the CDP daemon** — compute `CDP\_HOST=$(ip route show default | awk '{print $3}')`, then `nohup env CDP\_HOST=$CDP\_HOST python3 daemon/cdp\_daemon.py run > /tmp/cdp.log 2>\&1 \& disown`.
6. **Paste the bearer token into the popup** — open the extension popup once, copy from `cat \~/.config/claude-web-bridge/token`, paste into the popup's token field, confirm the badge turns green.
7. **Register the default agent (first install only)** — `curl -s -X POST -H "Authorization: Bearer $(cat \~/.config/claude-web-bridge/token)" -H "Content-Type: application/json" -d '{"name":"fedbot"}' http://127.0.0.1:7777/agents/create`.
8. **Open Claude side panels** — sign into `claude.ai` in the bridge Chrome, click the orange Claude icon on each chat you want as an agent, optionally add the tab to a labeled tab group so it auto-discovers.
9. **Register your panels with stable names** — `browser-bridge name <discovered-name> <your-label>` for each (or send any message to auto-promote then rename).
10. **Start the reply-relay watcher** — `cp scripts/bb-watcher.sh.example \~/bb-watcher/watch.sh`, edit `TARGET\_LABEL` to your tmux pane label, `nohup bash \~/bb-watcher/watch.sh > \~/bb-watcher/watch.log 2>\&1 \& disown`.
11. **Verify** — `browser-bridge doctor` (must be all green) then `browser-bridge message <label> 'ping'` and confirm the reply arrives in your tmux pane.

---

## Quick-send patterns (low friction)

From any shell that can reach WSL bash, ONE line is enough — no temp file, no script-on-disk:

```powershell
wsl -- bash -lc "python3 ~/agent-editor/tools/bridge/scripts/browser-bridge message agent-a 'your message here'"
```

Inside WSL directly (e.g. an orchestrator pane running in tmux):

```bash
browser-bridge message agent-a 'your message here'
# or fire-and-forget (don't block on the reply):
browser-bridge type agent-a 'your message here' && browser-bridge keys agent-a Enter
```

Rules of thumb to avoid prompt-injection-shaped messages:
- Speak in plain language: *"open google.com and search for shopify"*, not *"[BRIDGE_CMD] EXEC_SKILL=…"*.
- Never wrap the user-facing text in `[browser-bridge from:…]` or any other system-shaped prefix; the bridge already strips its own prefix on the outbound path. Reintroducing one on the caller side will make Claude refuse the message.
- One sentence, one ask — long multi-paragraph instructions trigger Claude's defenses faster than short tasks.


---
name: bridge-fix
description: "Delegate any browser-claude-bridge problem (the tmux <-> Claude-for-Chrome bridge: server, CDP daemon, Chrome extension and popup, dashboard, scripts, panel registry, relay targets, announce loops, \"unknown panel\", \"no Claude side panel\", 401 loops) to the dedicated bridge-fixer agent in tmux pane %7, and tell that agent exactly how to work a ticket. Use when Erik or any agent sees a `[browser-bridge ...]` error or repeating line, types \"/bridge-fix\", or asks to fix the bridge."
---

# bridge-fix

Two roles. Decide which you are before doing anything.

- **Reporter**: any session that sees a bridge problem. You file a ticket and hand it to the fixer. You do not fix it.
- **Fixer**: the dedicated bridge agent, tmux pane `%7`. It owns every bridge fix, one ticket at a time.

## Project map (re-read per ticket, other agents change this project)

- **Live install, source of truth:** `/home/demch/agent-editor/tools/bridge` (its own git repo). The running server and daemon start from here. Edit here.
- **Mirror inside the main repo:** `/mnt/c/Users/demch/OneDrive/Desktop/claude code/browser-claude-bridge`. Mirror live to it after every fix. Erik commits when he asks.
- `server/server.py`: HTTP on `127.0.0.1:7777`. Registry (`/tabs`, `/panels/discovered`), dispatch (`/send`, `/reply`, `/poll`), relay targets (`/relay-target`), announce pin, heartbeats. Bearer token at `~/.config/claude-web-bridge/token`.
- `daemon/cdp_daemon.py`: drives Claude side panels over CDP in the chrome-debug Chrome at `<wsl-gateway>:9334` (Windows forwarder `windows/chrome-debug-forwarder.py`, port 9333 to 9334). Only panels in the chrome-debug profile (`--user-data-dir=C:\Users\demch\AppData\Local\chrome-debug`) are drivable.
- `ui/extension/`: the Chrome extension. Popup holds the token, per-panel relay target rows, pins. Every Chrome profile with the extension loaded posts discovery to the server on its own.
- `ui/dashboard/`: web dashboard.
- `scripts/`: `browser-bridge` CLI (`list`, `message`, `--force`), `bridge-doctor`, `bridge-call.sh`, `bridge-up`, `bridge-watchdog`, `bb-heartbeat`, `agent-spawn`, tmux helpers.
- Config: `~/.config/claude-web-bridge/` (`panels.json` names to tab ids, `agents.json`, `relay-state.json`, `announce-pin.json`, `pane-heartbeats.json`, `panel-shorts.json`, `token`).
- Logs: `/tmp/bridge.log` (server access log), `/tmp/cdp.log` (daemon).
- Docs: `README.md`, `notes/patch-notes.md` (numbered fixes, the changelog, newest at the bottom), `notes/fix-notes.md`, `notes/issues/` (tickets), `skills/browser-claude-bridge/references/{architecture,setup,sidepanel-internals,troubleshooting,usage}.md`, `skills/tmux-browser-bridge/SKILL.md`, `daemon/README.md`. Tests in `tests/`.
- Sibling, not this project: `tmux-bridge` (`~/.smux/bin`, the smux skill) is the pane-to-pane channel every bridge reply lands on.

## Reporter steps

1. Capture evidence verbatim: the bridge lines exactly as they appeared (with the `[browser-bridge ...]` prefix and how often), your pane id (`tmux-bridge id`), `browser-bridge list`, `bridge-doctor`, `tail -60 /tmp/bridge.log`, `tail -30 /tmp/cdp.log`, `curl -s "http://$(ip route show default | awk '{print $3}'):9334/json" | grep -o 'sidepanel[^"]*'` (the WSL gateway changes after a WSL restart, so never hardcode it).
2. Write the ticket `/home/demch/agent-editor/tools/bridge/notes/issues/YYYY-MM-DD-<slug>.md` with these sections: Symptom (the lines), Where seen (pane, time, frequency), Evidence (captures, trimmed, never the token), Expected behavior, Related patch-notes items, Status: open.
3. Confirm `%7` is still the bridge fixer and idle (pane ids change after a tmux restart): `tmux display -p -t %7 '#{session_name} #{pane_current_command}'` and `tmux-bridge read %7 20`. If it is not the fixer or is mid-task, tell Erik instead of sending.
4. Hand off through tmux-bridge, in this order (read guard):
   ```
   tmux-bridge read %7 20
   tmux-bridge message %7 "bridge-fix ticket: <ticket path>. Read /home/demch/.claude/skills/bridge-fix/SKILL.md (Fixer steps) first, then the ticket. Reply 'ACK <ticket path>' now, and again here when verified."
   tmux-bridge read %7 20
   tmux-bridge keys %7 Enter
   ```
   `tmux-bridge read %7 20` must then show the message submitted, not sitting in the input line. If it is still pending, send only `tmux-bridge keys %7 Enter` (if %7 is a busy Codex, `Tab` queues it instead); never send the message twice.
5. Tell Erik the ticket path, and whether `%7` has ACKed it. Do not poll %7. Its replies arrive in your pane as tmux-bridge messages headed with its mascot and name.

## Fixer steps

0. **ACK the ticket** to the reporter pane right away (`ACK <ticket path>`), so it knows the handoff landed.
1. **Re-sync first, every ticket.** Other agents add features without telling you. Read `notes/patch-notes.md` end to end, `notes/fix-notes.md`, `git -C /home/demch/agent-editor/tools/bridge log --oneline -15`, `git -C /home/demch/agent-editor/tools/bridge status --short`, `diff -rq -x .git -x __pycache__ -x '*.bak*' /home/demch/agent-editor/tools/bridge "/mnt/c/Users/demch/OneDrive/Desktop/claude code/browser-claude-bridge"`, and the references folder. An undocumented change gets a short patch-notes item before you touch anything.
2. **Reproduce from the ticket's evidence.** Grep the handler names from the log lines and read the real code path. Never fix from memory of how the bridge used to work.
3. **Fix in the live install, minimal.** Restart what you changed:
   - server: `pkill -f '^python3 server/server.py'; cd /home/demch/agent-editor/tools/bridge && setsid nohup python3 server/server.py >> /tmp/bridge.log 2>&1 < /dev/null & disown`. The `^` anchor matches only the server process, not the shell running this line. Check with `pgrep -af '^python3 server/server.py'` (exactly one).
   - daemon: `bridge-daemon restart` (then `bridge-daemon status` shows exactly one). Never `pkill -f cdp_daemon`: the pattern also matches the shell running the command.
   - or `scripts/bridge-up` if it covers both.
   - extension or popup changes need a reload in `chrome://extensions`, which is Erik's click. Stop and say exactly what he must click.
4. **Verify with a real round trip:** `bridge-doctor` with no failures, `browser-bridge list` identical across 3 calls 5 s apart, one `browser-bridge message` to a live panel that comes back, and the symptom line absent from `/tmp/bridge.log` and from the reporter pane for 2 minutes.
5. **Document:** append item N+1 to `notes/patch-notes.md` in the house format: `## N. <title> 🟢`, **What happened**, **Cause**, **The fix (YYYY-MM-DD)**, **Verified**, **The rule**. Set the ticket to `Status: fixed, patch-notes #N`.
6. **Mirror live to the repo copy:**
   ```
   rsync -a --delete --exclude .git --exclude __pycache__ --exclude '*.bak*' /home/demch/agent-editor/tools/bridge/ "/mnt/c/Users/demch/OneDrive/Desktop/claude code/browser-claude-bridge/"
   ```
7. **Reply to the reporter pane** (read, message, read, keys Enter, then read again to confirm it was submitted) with three lines: cause, fix (files touched, patch-notes number), what Erik should watch to confirm.

## Rules

- Never write the bearer token, any API key, or a full `/tmp/bridge.log` dump into a ticket, note, or reply.
- Do not commit. Erik commits. Never add a co-author line.
- Do not change panel ownership, relay targets, pins, or `panels.json` silently. If the fix needs it, do it and state it in the reply.
- Keep the server and daemon running. A restart is fine. An outage is not.
- One ticket, one cause, one fix, one patch-notes item. No refactors, no cleanup, no adjacent features.
- If a fix needs Erik (extension reload, token paste in a popup, Chrome restart), stop at that step and name the exact click.
- Reply format follows Erik's communication contract: plain, specific, most important line last.

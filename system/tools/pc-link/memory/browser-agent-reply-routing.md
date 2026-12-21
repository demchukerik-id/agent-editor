---
name: browser-agent-reply-routing
description: Dispatch browser-bridge prompts with the real tmux pane id as from_pane, never virtual:, so replies land back in Claude Code directly.
metadata:
  type: feedback
---

When dispatching to a Claude side panel via browser-claude-bridge, set `from_pane` to my own tmux pane id (`%N`), not `virtual:browser-agent-skill`. Erik asked for this on 2026-08-27 after a dispatch replied into a buffer I had to poll for.

**Why:** a real `%N` makes the bridge's `deliver_reply` push the answer into my pane as fresh stdin, so the browser agent answers me directly. `virtual:` callers buffer in `replies_buffer[id]` and require a manual `GET /reply?id=...` poll, which means I only see the reply if I remember to ask for it.

**How to apply:** find the pane with `wsl -e bash -c 'tmux list-panes -a -F "#{pane_id} #{pane_title}"'` and match on `pane_title` (it reflects the session topic, not a fixed name) — Bash spawns shells outside the pane, so `tmux-bridge id` reports "not in tmux" and lies. The `browser-agent` skill's own docs say to default to `virtual:`; ignore that and only fall back to it if a real pane id returns `403 forbidden: panel is assigned to ...`. Also: `send-now` rejects bare discovered tab ids with `unknown panel '<id>'` — pass the `/brN` alias or registered name instead. But `/brN` aliases are positional and re-order whenever a panel is registered, renamed, or dies, so re-list immediately before every dispatch and **check the `tab_id` in the send-now response against the tab you meant** — that is the only confirmation the message went to the right panel. A dispatch to a `live: False` panel still returns `ok:true` and simply never runs. See [[browser-bridge-runs-in-wsl]].

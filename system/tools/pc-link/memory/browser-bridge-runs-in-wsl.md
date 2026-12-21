---
name: browser-bridge-runs-in-wsl
description: "Windows-side Claude only: the browser-claude-bridge server, token, and state live in WSL, so calls from Windows must go through wsl -e."
metadata:
  type: project
---

**Scope:** applies to Claude Code running on Windows (claude.exe, Bash tool in Git Bash). An agent already running inside WSL reaches the bridge directly and needs no `wsl -e` wrapper.

The browser-claude-bridge daemon and server run inside WSL. The auth token is at `~/.config/claude-web-bridge/token` **in WSL** — the Windows-side path of the same name does not exist, and reading it from the Bash tool directly fails with "No such file or directory".

**Why:** the Bash tool starts in Git Bash on Windows, so every bridge call has to be wrapped: `wsl -e bash -c '...'`. Hitting `http://127.0.0.1:7777` from the Windows shell will not reach the server either.

**How to apply:** prefix every bridge curl with `wsl -e bash -c`, and reference Windows files from WSL through `/mnt/c/Users/Erik Demchuk/...` using the long directory name — the `ERIKDE~1` 8.3 short name does not resolve there. Related: [[browser-agent-reply-routing]].

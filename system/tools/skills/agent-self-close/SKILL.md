---
name: agent-self-close
description: Close your own agent session completely when the user asks, and optionally schedule your own reopen that resumes this same conversation later, even if WSL was off in between. Use when the user says to you "close your session", "close yourself", "shut yourself down", "exit", "quit", "you can close now", "close and reopen in an hour", "close yourself and come back at 3pm", "reopen me tomorrow at 8", or asks "what reopens are pending" or "cancel the reopen". Works for Claude Code and Codex. Not for closing another agent (use the agent-rename skill's agent-close).
---

# agent-self-close

You close yourself with one command. It closes everything: the agent, its tmux session, both shells, child processes it started and the editor tab. Nothing keeps running. With `--in` or `--at` it first schedules a Windows task that reopens this same conversation at that time, with a note to you about what you were doing.

Command: `~/agent-editor/tools/skills/agent-self-close/scripts/agent-self-close` (also `agent-self-close` on PATH where installed).

## Close now

1. If something you started is still running (a build, a server, a background job), it stops with you. Say so in your reply in a few words.
2. Run the command, then give a short final reply ("Closing."). Call no more tools after it: the session ends a few seconds after that reply.

```bash
agent-self-close
```

## Close and reopen later

Write the note first. It is all the reopened you will be told: what you were doing, what is done, the next step.

```bash
agent-self-close --in 1h --note "Building X. Done: A, B. Next: run the tests in tests/ and report."
agent-self-close --at 15:00 --note "..."          # the next 15:00; --at 2026-11-29T08:00 for a date
```

`--in` takes `45s`, `90m`, `1h`, `1h30m`. In your reply, say the reopen time and its id from the command's output, then stop.

At that time the conversation reopens in a new editor tab. The reopen waits until the user has not touched the keyboard or mouse for 30 s (10 min at most), so it never lands while they type. When the PC was asleep or off, it runs once the PC is awake. If the editor is closed, the agent starts in tmux and its tab shows once the editor opens. When the chat is already open again by then, nothing happens.

## Codex

Codex's sandbox blocks tmux. Run the command with escalated permissions from the start (`sandbox_permissions: "require_escalated"`, justification: "the user asked me to close this session"). Without that, it stops with an error saying the same.

## Pending reopens

```bash
agent-self-close list                 # id, time, agent, folder, note; flags a reopen whose Windows task is missing
agent-self-close cancel <id|name|all>
```

## If it refuses

It refuses rather than guess, and closes nothing:
- "cannot find the tmux pane": the chat is not in a tmux pane (or has no pinned-buddy pin). Tell the user to close the tab by hand.
- "could not register the Windows task": nothing was closed. Report the error and do not close.
- Check what would happen without changing anything: `agent-self-close --dry-run --in 1h`.

## How it works

- It finds the chat from `CLAUDE_CODE_SESSION_ID` or `CODEX_THREAD_ID` and its pane from the chat's pin in `~/.local/state/pinned-buddy/<id>.json`. Codex's `$TMUX_PANE` is not trusted, since it belongs to a shared app-server.
- A detached closer waits until your reply ends, then runs `agent-close <pane>`. It knows the reply has ended when the hook state `@tmax-agent` stops saying working, or for Codex when the screen has not changed for 3 s. It waits 60 s at most.
- The reopen is a one-shot task in Windows Task Scheduler (`\AgentReopen\<id>`, made with `schtasks.exe /Create /XML`, about 0.3 s; the PowerShell module took over 60 s under load), not cron. WSL stops its VM when no wsl.exe client is attached, and cron stops with it. The task runs `conhost.exe --headless wsl.exe ... agent-self-close fire <id>`, with no window flash. No time limit; a missed start (PC asleep or off) runs at wake. That command waits for the user to be idle, checks again that the chat is not already open, then runs `agent-spawn <agent> <dir> --resume <id> --context-file <note>`.
- If the editor is closed, the reopened agent runs in tmux and `fire` stays (up to 12 h) until a tab attaches, so WSL is not stopped under it.
- A failed reopen keeps its record, flagged in `list` with the command to resume it by hand; `cancel` removes it.
- Pins are trusted only when written after the tmux server started (pane ids are reused after a restart). Claude uses its own `$TMUX_PANE`.
- State: `~/.local/state/agent-self-close/` holds `pending/<id>.json` (deleted when it fires or is cancelled), `log` (capped at 400 lines) and `closer.out` (last close only).
- Needs `agent-close` and `agent-spawn` (cld-commands) and pinned-buddy.

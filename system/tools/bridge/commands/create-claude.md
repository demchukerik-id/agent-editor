---
description: Spin up a new Claude Code session in its own editor tab, with a handoff from this session
allowed-tools: Bash(agent-spawn:*), Bash(mkdir:*), Bash(git:*), Bash(tmux:*), Bash(cat:*), Bash(sleep:*), Write, Read
---
Spawn a new Claude agent. `$ARGUMENTS` decides how much context it gets.

1. Empty, or only a directory: run `agent-spawn claude [dir]`. No brief.

2. Starts with `extend` / `extended` / `continue` and nothing else: this agent
   takes over part of THIS session's work, so write it a handoff first.
   - Build the handoff exactly as the `handoff` skill specifies (sections: What
     the project is, Current step, Done in this chat, Pay attention to, Key
     resources, Commands that worked, Next actions; codes S#, R#, A#; facts from
     this conversation only; no secrets; under ~150 lines). Skip that skill's
     delivery step — the spawn below delivers it.
   - Write it to `<git root of cwd, else cwd>/handoffs/YYYY-MM-DD-<slug>.md`.
   - Then run, so the whole handoff lands in the new agent's first context:
     `agent-spawn claude --extend --context-file <absolute path of the handoff>`

3. Starts with `fresh` / `new` and nothing else: the agent works on a SEPARATE
   project. Run `agent-spawn claude --fresh --context "<one line naming the new
   project from what the user just asked for>"`, or with no `--context` if they have
   not said yet.

4. Anything else (a real brief, with or without an `extend:` / `fresh:` prefix):
   pass it through verbatim: `agent-spawn claude "$ARGUMENTS"`.

Then report in one line: tmux session name, its pane, the directory, and the
handoff path if you wrote one. Nothing else.

## Always finish in an editor tab (The user's rule, 2026-09-20)

`agent-spawn` now checks this itself and waits up to 20 s. Trust its last line:

- `[ok] <editor> tab open in the window with <your tab>`: done. Report it.
- `[warn] ...` (exit code 3): the spawn is NOT done. Never report it as done.
  Repair with the steps below, then re-check.

If you passed a brief, the SessionStart hook delivers it and a background
kickoff tells the agent to act on it (2026-10-25: without the kickoff, pane 38
had the brief but sat idle). The kickoff only types into an idle composer,
never into a menu or a draft, and gives up after 90 s. Its status file holds
`waiting` while it runs, then exactly one final line. Wait for that line:

```bash
L=~/.claude/agent-peers/<pane>.kickoff.log; for i in $(seq 60); do grep -qv '^waiting' "$L" 2>/dev/null && break; sleep 2; done; cat "$L"; tmux capture-pane -p -t <pane> | tail -15
```

- `sent`: done.
- `not-sent: ...`: the worker exited without typing. Run
  `agent-spawn composer <pane>`. Type the brief yourself only if it prints
  `empty` (`tmux send-keys -t <pane> -l "<brief>"`, then
  `tmux send-keys -t <pane> Enter` as a separate call). `none` means a menu
  (trust, approval) or no agent UI, and `draft` means someone else's text is
  in the input. In both cases do not type: show the user the capture and say the
  agent is blocked.
- `unconfirmed: ...`: the kickoff was typed and Enter pressed. Never type it
  again. If the capture shows the kickoff text still in the input line, send
  only `tmux send-keys -t <pane> Enter`. Otherwise treat it as sent.
- Still `waiting` after the loop: the worker is still running. Do not type
  anything. Check again in a minute.
- No brief (an empty or directory-only spawn) means no kickoff and no status
  file. Skip this step.

Repair a `[warn]`, then trust only a new `[ok]` from the same check:

- `tab opened in a different <editor> window`: detach that client
  (`tmux list-clients -t <session>`, then `tmux detach-client -t <tty>`),
  ask the user to focus their window, then run `agent-spawn retab <session>`.
- `request not picked up`: the editor or the agent-tabs extension is not running.
  Ask the user to reload the window (Ctrl+Shift+P, `Developer: Reload Window`),
  then run `agent-spawn retab <session>`.
- `picked up but no attached tab`: see the 2026-09-20 failure below.

`agent-spawn retab <session>` re-requests the tab and runs the same window
check as a fresh spawn. It prints `[ok]` only when the tab opened in the window
that holds your tab.

Since extension `move-7`, only the focused window claims a new-tab request. A
window still running an older version keeps grabbing requests until reloaded.

### The failure seen on 2026-09-20, and how to recognise it

Symptom the user reported: the tab appears and closes again within a second.

Root cause: WSL-to-Windows interop was dead, so `wsl.exe` could not start a
process inside the VM. The extension runs
`wsl.exe -d <distro> -- bash -lc "tmux attach -t '<session>'"`, that call failed
instantly, and the editor closed the empty terminal.

Diagnose in this order and stop at the first hit:

1. `cmd.exe /c "echo ok"`. If it prints `UtilAcceptVsock: accept4 failed 110`,
   interop is dead. Nothing inside WSL can fix it. The user must run
   `wsl --shutdown` from a **Windows** shell (Win+R, `powershell`, Enter), then
   reopen the session. Not from here and not with `!`, because both run inside
   the VM being restarted. Note that the restart kills every tmux session, so
   respawn afterwards rather than trying to reattach the old ones.
2. Queue file still sitting in `/mnt/c/Users/<you>/.claude/agent-tabs/` after
   ~10 s means the editor or the extension is not running. Ask the user to reload the
   window (Ctrl+Shift+P, `Developer: Reload Window`).
3. Queue file consumed but no tab: check `$WSL_DISTRO_NAME` matches the
   `distro` field written into the request, and that
   `tmux list-sessions` shows the session on the default socket.

The extension (source `windows/agent-tabs/extension.js` in this repo; built into
Agent Editor, or copied to `.vscode/extensions/local.agent-tabs-0.0.1/` for VS Code)
was patched so a failed attach prints the error and drops to `exec bash -i`
instead of closing. A tab that still vanishes instantly therefore proves the
failure is upstream of bash, which means case 1. A change to it takes effect after
it is installed (Agent Editor rebuild, or a copy into VS Code) and the window reloads.

Never report a spawn as finished while `attached=0` without naming the reason.

## Opening the tab under another tab

When the user wants the new session under a tab (for example "just below you"), prefix the
spawn with `AGENT_TAB_BELOW=<parent tab name>`. Tab names are in
`/mnt/c/Users/<you>/.claude/agent-tabs/state/tabs.json`. Moving tabs afterwards is the
`agent-tab-layout` skill.

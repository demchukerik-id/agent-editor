---
name: agent-rename
description: List the open agent sessions (the editor tabs Erik sees) and their tab names, plus the ones running in the background, rename them so each one says what that agent built, and close them completely including the editor tab. Use when Erik asks to "list current open sessions", "what are their names", "what are the tab names", "list active agents", "what agents are open", "rename the agents", "rename this agent", "close that agent", or when handing a machine over and the pane names are stale. Covers the three separate labels (Claude Code session name, tmux pane title, editor terminal tab), the agent-rename script that sets and reads back all three, and the four-layer close.
---

# agent-rename

Three jobs: **list** the open sessions, **rename** one, **close** one. Do the listing part
whenever Erik asks what is open. Do the rename and close parts only for the panes he names.

Moving tabs in the editor layout (under, left, full-height column) is the `agent-tab-layout` skill.

## 1. List open sessions

When Erik asks "list the open sessions", "what sessions do I have open", "what are their
names", "what agents are open" or "what are the tab names", he means **the terminal tabs he
can see in the editor** (Agent Editor; VS Code on mmh-012). He does not mean every agent
process tmux keeps alive.

A session is in one of three states:

| State | Test | What Erik sees |
|---|---|---|
| open | agent process in the pane, and the tmux session has a client attached | an editor tab |
| background | agent process in the pane, no client attached | nothing, no tab |
| not an agent | only a shell in the pane | ignore it |

Never call a background session "open". On 2026-10-04 an agent listed 24 agents as open
while Erik could see only 2 tabs: the other 22 were background sessions or tabs in another
window. Never guess from the pane title, and never call a bare `bash` pane an agent.

```bash
for p in $(tmux list-panes -a -F "#{pane_id}"); do
  pid=$(tmux display -p -t $p "#{pane_pid}")
  proc=$(ps -o args= --ppid $pid 2>/dev/null | grep -viE "^-?bash$" | head -1)
  [ -z "$proc" ] && continue
  case "$proc" in claude*) kind=cld;; *codex*) kind=cdx;; *) kind=?;; esac
  sess=$(tmux display -p -t $p "#{session_name}")
  att=$(tmux display -p -t $p "#{session_attached}")
  title=$(tmux display -p -t $p "#{pane_title}" | sed 's/^[^A-Za-z0-9]* //')
  [ "$p" = "$TMUX_PANE" ] && me=" (this agent)" || me=""
  [ "$att" -gt 0 ] && state=open || state=background
  echo "$state | $p | $kind | tab=$sess | $title$me"
done | sort -r   # open first
```

The **tab name is the tmux session name**. Hand-opened tabs show it through tmux
`set-titles`, and tabs opened by `agent-spawn` were created with it (`claude-pane-N`).
The pane title is what the agent is working on, set by Claude Code itself.

Report the open sessions first, one line each, and mark the one you are:

```
Open (tabs you can see):
1. 28 — Project review (this agent)
2. 29 — Claude Code

18 more run in the background with no tab: 0, 1, 2, 4cld-asset-studio-director, ...
```

Give the background ones as a single line of names, with full detail only if Erik asks.
Say `[no name]` when a pane has no title.

The shell cannot see which editor window holds a tab. If Erik sees fewer open tabs than
the list shows, the rest are in another editor window or scrolled out of the tab strip.
Say so instead of insisting.

## 2. Work out the context before proposing a name

Read the pane's own scrollback. Do not read transcript files for this.

```bash
tmux capture-pane -p -t %0 -S -300 | grep -v '^\s*$' | tail -60
```

The name answers Erik's question **"what have you done?"**: the system, feature or
result this agent built in its session, in a few words. Not where it stopped, not the
next step, not what failed. Read the scrollback for what was delivered and verified, and
name that. Never name an outcome he did not confirm.

Offer 3 to 4 candidates in a small table, recommend one, and wait. He picks.

## 3. Naming format

```
<pane number><kind>-<what it built>
```

- `8cld-agent-panel-control`: pane 8, Claude. It built the commands that let a terminal
  agent open a Claude panel in a browser profile, then close its tab group or delete its
  chat.
- `5cdx-...` for a Codex pane.

Rejected on 2026-09-26: names built from the project plus a position or the next task
(`8cld-bridge-panels-yt-next`, `8cld-youtube-history`). They do not say what the agent
did.

Rules learned the hard way:

- **No `%` prefix.** A tmux session name starting with `%` makes tmux read the target as
  a pane id, so `tmux rename-session -t "%1cld-..."` fails with `can't find pane`. Erik
  settled on the bare number: `0cld`, `1cdx`.
- **The name must be free in tmux.** tmux refuses a session name another session holds (often a dead agent's leftover shell), and the tab then flips back to the old name. `agent-rename` now reports `FAIL (tmux kept ...)`; rename or close the other session, then run it again (2026-11-06, "Doc Hudson").
- Keep it under about 30 characters. Longer is fine in tmux but truncates in the editor
  tab strip.

## 4. Rename: run `agent-rename`

```bash
agent-rename %51 51cld-topaz-safety-watch
```

It sets all three labels, reads the live editor tab names back from the agent-tabs
extension, retries the tab rename up to 3 times, and prints one line per label:

```
1 agent session name: PASS            (QUEUED when you rename your own pane)
2 tmux pane title:    PASS
3 editor tab:         PASS (try 1)
```

**Do not tell Erik the rename is done unless all three say PASS (or QUEUED for your own
pane).** On FAIL, the line says why. On 2026-10-04 an agent did the three steps below by
hand, reported done, and the tab still said `claude-pane-51`. The extension had consumed
the request and done nothing. Only a read-back catches that.

The script lives at `browser-claude-bridge/scripts/agent-rename`, symlinked into
`~/.local/bin`. The sections below explain what it does, for debugging and other machines.

**Codex has `/rename` too**, so it also gets all three. The only difference is where the
name shows: Claude puts it on the prompt divider, Codex at the end of its bottom status
line (`gpt-6-astra xhigh · <dir> · <name>`). Never send keys to a pane sitting on a
confirmation prompt, such as Codex's `Request increase? y/n` — the keystroke answers it.

### a. The session name inside the agent

Both agents take the same command. Takes effect immediately, no restart. This is the only
method that works.

```bash
tmux send-keys -t %0 -l '/rename 0cld-guydog-r2-shot06'; tmux send-keys -t %0 Enter   # Claude
tmux send-keys -t %7 -l '/rename 7cdx-...';              tmux send-keys -t %7 Enter   # Codex
```

Send the text (`-l`, literal) and the `Enter` as two separate `send-keys` calls for both
agents: Codex's slash menu filters as you type and can swallow a newline sent with the
text. Confirm it took: the new name shows on Claude's prompt divider or Codex's status line.

**Do not** edit `~/.claude/projects/<project>/<session-id>/custom-title.json`. Claude Code
ignores it, even after a full resume.

**Do not** append `custom-title` / `agent-name` records to the session `.jsonl`. The auto
mode classifier blocks it as Session Transcript Tampering, and it is right to.

### b. The tmux pane title

```bash
tmux select-pane -t %0 -T "0cld-guydog-r2-shot06"
tmux set -p -t %0 @name "0cld-guydog-r2-shot06"
```

Claude Code overwrites `pane_title` on its own turns. `@name` is what
`browser-claude-bridge/scripts/pane-title-sync.sh` reads to restore it. That watcher is
usually **not running** — start it if Erik wants the title to survive an active agent.

### c. The editor terminal tab

The tab label is what Erik sees, and it does not reliably follow tmux. `agent-rename`
renames the tmux session (tmux pushes it to the terminal title through `set-titles`), reads
the tab names back, and when the tab did not follow, asks the agent-tabs extension to rename
it from the label it shows now:

- the old session name: tabs opened by `agent-spawn` (`claude-pane-N`) ignore the title push;
- otherwise the one label that matches no tmux session: a hand-opened tab still saying
  `wsl`. On 2026-10-04 an agent pushed the title by hand, never read the tab back, and the
  tab stayed `wsl`.

With several such labels it renames nothing and fails with the list, because a guess can
rename the wrong tab: ask Erik which one it is. By hand:

```bash
echo '{"action":"rename","from":"<label now>","to":"<new name>"}' \
  > /mnt/c/Users/demch/.claude/agent-tabs/rename-$(date +%s%N).json
```

The title push needs `tmux set -g set-titles on`, `tmux set -g set-titles-string "#S"` and
`"terminal.integrated.tabs.title": "${sequence}"` in the editor's user settings
(`$EDITOR_USER_DIR/settings.json`, see `~/.config/pc-link/editor.env`). The extension rename
works without them.

### d. A connected browser panel (`/brN`)

When Erik says a browser panel is connected ("`[browser-bridge /br19 → %16] connected`")
and asks to connect and rename it, the panel gets the same name as the pane. Three steps.

**1. Route its replies to this pane.** The `→ %N` in the header is where replies go now,
and it can be the wrong pane. Set an override by tab id:

```bash
TOK=$(cat ~/.config/claude-web-bridge/token); H="Authorization: Bearer $TOK"
browser-bridge list                                   # /br19 -> tab_id 1531885267
curl -s -X POST -H "$H" -H "Content-Type: application/json" \
  -d '{"tab_id":1531885267,"target":"%15"}' http://127.0.0.1:7777/relay-target
```

**2. Rename the Chrome tab group first, by tab id.** `browser-bridge name` refuses a panel
that is only *discovered* ("send any message to it first"). A panel is registered on its
first successful reply, under its **tab group title** as the `panels.json` key. A new
Claude for Chrome panel is titled `Claude`, and if another panel already holds the key
`Claude`, the new one is skipped on every reply and never registers (`server.py`,
auto-promote: `gt not in panels`). So give the group a unique title before messaging:

```bash
curl -s -X POST -H "$H" -H "Content-Type: application/json" \
  -d '{"tab_id":1531885267,"to":"15cld-help-cmd-ticket-channels","from_pane":"%15"}' \
  http://127.0.0.1:7777/tabgroups/rename
# pane receives: [control:ok] tabGroup.rename tab_id=1531885267 "15cld-..."
```

**3. Send one message so it registers under the new title.**

```bash
browser-bridge message /br19 "Connected to %15. Reply OK."
# reply lands in %15; then check it is registered:
python3 -c "import json;d=json.load(open('$HOME/.config/claude-web-bridge/panels.json'));print([k for k,v in d.items() if isinstance(v,dict) and v.get('tab_id')==1531885267])"
```

`browser-bridge list` shows the new name as soon as the group is renamed, even before it
is registered. Registration is only confirmed by the `panels.json` entry. Worked out on
2026-09-24 connecting `/br19` to `%15`.

## 5. Checking by hand

```bash
tmux capture-pane -p -t %0 | grep -m1 '─.*─'      # session name on the divider
tmux display -p -t %0 "#{pane_title} | #{@name}"  # pane title
```

Every editor window writes its tab names to `agent-tabs/state/tabs-<pid>.json`. Read all of
them: `state/tabs.json` holds only the window that changed last. Rename results are logged in
`state/agent-tabs.log` (`rename ok ...` / `rename FAIL ...`). A tab in no list is in another
editor window: ask Erik.

## 6. Close an agent

**Use the `agent-close` script.** It does all four layers in about 3 seconds.

```bash
agent-close %2            # close it
agent-close %2 --dry-run  # print what it would kill, kill nothing
agent-close %2 --force    # skip the graceful quit
```

It lives at `browser-claude-bridge/scripts/agent-close`, symlinked into `~/.local/bin`.
On a machine that does not have it, copy that file and symlink it, or fall back to the
manual layers below.

What it handles on its own: Claude quits with `/exit`, Codex with `Esc` then two `Ctrl-C`;
it captures both ttys before the session dies; it refuses to close the pane it is running
in; and it will not kill a Windows terminal host it cannot positively identify.

Always `--dry-run` first on an unfamiliar machine. That is how the host-detection bug was
caught: with no PowerShell parenting a live `wsl.exe` there is nothing to anchor on, and a
guess would have killed an unrelated terminal. The script now skips layer 4 in that case
and tells Erik to close the tab by hand.

### The manual layers, for reference and for other machines

Closing is **four layers**. Stopping early leaves a tab open and Erik will say it did not
work. Capture the ttys before killing anything, because you lose them once the session
dies.

```bash
tmux display -p -t %N "#{pane_tty}"      # WSL shell tty, e.g. /dev/pts/5
tmux list-clients -F "#{client_tty} #{client_session}"   # which tty owns the tab
```

**Layer 1 — quit the agent.** Wait for the pane command to go back to `bash`, it takes
20-30 seconds.

```bash
tmux send-keys -t %N -l "/exit"; tmux send-keys -t %N Enter
for i in $(seq 60); do [ "$(tmux display -p -t %N '#{pane_current_command}')" = bash ] && break; sleep 1; done   # up to 60 s
```

**Layer 2 — kill the tmux session.** Use `=` for an exact name match.

```bash
tmux kill-session -t "=0cld-guydog-r2-shot06"
```

This only detaches the client. The tab is still open.

**Layer 3 — kill BOTH WSL shells.** There are two per tab, not one: the pane's shell
inside tmux (`#{pane_tty}`) and the outer shell that ran `tmux attach` (`#{client_tty}`).
Killing only the pane shell leaves the tab alive. `SIGTERM` is often not enough, use
`SIGHUP`.

```bash
ps -t pts/11 -o pid,args         # pane tty
ps -t pts/9  -o pid,args         # client tty — confirm neither is your own
kill -HUP <pids>
```

Now tmux shows `[exited]` and the tab falls back to its host shell. Still open.

**Layer 4 — kill the Windows terminal host.** Only needed for tabs Erik opened by hand
through PowerShell. Tabs created by `agent-spawn` close on their own after layer 3.

```bash
cd /mnt/c && powershell.exe -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { \$_.Name -match 'powershell|pwsh|wsl' } | Select-Object ProcessId,ParentProcessId,Name | Format-Table -AutoSize"
```

Before killing anything, check children:

```bash
cd /mnt/c && powershell.exe -NoProfile -Command "foreach (\$p in <pid1>,<pid2>) { \$kids = (Get-CimInstance Win32_Process -Filter \"ParentProcessId=\$p\" | Select-Object -ExpandProperty Name) -join ','; Write-Output \"\$p children=[\$kids]\" }"
```

Kill **only** a `powershell.exe` whose children list is empty and whose parent is the VS
Code terminal host. One with a live `wsl.exe` child is a running agent, leave it.

```bash
cd /mnt/c && powershell.exe -NoProfile -Command "Stop-Process -Id <pid1>,<pid2> -Force"
```

Afterwards, tell Erik the session is resumable and give him the command:

```bash
claude --resume "0cld-guydog-r2-shot06"
```

## What this does not control

The red `↓ claude code` header above the terminal is the editor's opened folder name. It is
the same for every pane in the window and is not per-agent. Renaming it means renaming the
project folder. Leave it alone.

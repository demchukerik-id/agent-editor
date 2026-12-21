---
name: pc-setup-sync
description: Bring a PC (Windows + WSL2 + editor + tmux; the editor is Agent Editor on desktop-fpco25a, VS Code on mmh-012) to the same agent setup as Erik's other PC, without losing its local changes, and prove it with tests T3–T6. The setup is pc-link (shared dotfiles, settings, memory and live-shared skills), cld-commands (setup-restore), pinned-buddy, the agent-tabs editor extension, browser-claude-bridge, and agent-skills. Also covers running the full restart test and recovering from a bad setup-restore. Use when Erik or the other PC's agent asks to "sync this PC", "bring a PC to the same setup", "install the setup here", "test setup-restore", "run the T tests", or when a restore put tabs in the wrong place.
---

# pc-setup-sync

Day-to-day sync between the PCs is automatic: **pc-link** keeps the shared dotfiles, Claude/Codex settings,
hooks, global rules and memory the same, and live-shares `~/agent-editor/tools/skills` (see `~/agent-editor/tools/pc-link/LINK.md` and
`~/agent-editor/tools/pc-link/README.md`). pc-link also fast-forwards clean clones of S1, S2 and S4 and runs their installers.
Use this skill for a new PC, for a clone with local work that pc-link will not fast-forward, and for the restart test.

## 1. Components

| # | Repo (github.com/demchukerik-id) | Ref | Brings | Lives at |
|---|---|---|---|---|
| S0 | `pc-link` | `main` | shared dotfiles, settings, hooks, memory, crontab; live-shares agent-skills | `~/agent-editor/tools/pc-link` (Linux disk, never OneDrive). New PC: clone, add `hosts/<hostname>.env`, `pc-link diff`, `pc-link join` (README) |
| S1 | `cld-commands` | `main` | `cld`/`cdx`/`all setup-restore` and its watcher (`setup-restore/install.sh`) | `CLD_COMMANDS` in pc-link's `hosts/<hostname>.env`. Replaces the retired `sessions-overview` (`so` panel) |
| S2 | `browser-claude-bridge` | `feature/browser-bridge-cli` | agent-tabs extension, `agent-rename`, `agent-close`, bridge server + daemon, watchdog | `~/agent-editor/tools/bridge` |
| S3 | `agent-skills` | `main` | skills (incl. `agent-rename`, `context-handoff`, this one). Live-shared by pc-link once `LIVE=1` | `~/agent-editor/tools/skills` |
| S4 | `pinned-buddy` | `main` | the pin plugin, `pinned-buddy-note`, Agent Files (`./install.sh`) | `PINNED_BUDDY` in pc-link's `hosts/<hostname>.env` |

The other PC's agent names the exact commits. Use them, or newer if it says so.

## 2. Rules

1. Report the live inventory (step 3) before installation. Use the scope Erik already authorized in this session; ask only for additional changes outside it.
2. Never stash, reset or drop local changes. Back them up to a branch (step 4).
3. GitHub: the repos are private to `demchukerik-id`. If `gh auth status` shows another active account, give each clone the repo-local credential helper from `~/agent-editor/tools/pc-link/README.md` (Add a PC, step 1), or prefix a one-off git or gh call with `GH_TOKEN=$(gh auth token -u demchukerik-id)`. Never switch the active account, and never print the token.
4. Pushes to the shared branches need Erik's OK, except `~/agent-editor/tools/skills`, which pc-link pushes by itself once `LIVE=1`. Small commits, clear message.
5. Never hard-code a Windows user path. Source `~/agent-editor/tools/bridge/scripts/_winenv.sh` and use `$WSL_USERPROFILE` (for example `$WSL_USERPROFILE/.claude/agent-tabs`).
6. Identify the caller's actual editor window. Current agent-tabs routes by caller tab, but stale extension hosts can claim another window's requests. Verify the target window after every open/restore.
7. After any change to the extension, Erik runs `Developer: Reload Window` in the editor. Agent Editor has the extension built in, so it changes only with an app rebuild (`python3 -I build/package.py` in `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor`). Until then the old version runs.
8. tmux settings go in `~/.tmux.conf`. Runtime-only settings are lost on restart.
9. Never start a Windows GUI app from WSL (no `bridge-up`, no `chrome.exe`). Run PowerShell hidden.
10. Never `/resume` a conversation that is already running in another pane.
11. Close every throwaway session with `agent-close <pane>` (dry-run first).

## 3. Inventory (read-only, report first)

```bash
hostname; tmux -V; tmux ls; cat ~/.tmux.conf
for o in set-titles set-titles-string terminal-features; do tmux show -g $o; done
for c in cld setup-restore agent-spawn agent-rename agent-close browser-bridge remote-bridge pc-link; do printf '%-15s %s\n' $c "$(command -v $c || echo MISSING)"; done
E=~/agent-editor/tools/pc-link/hosts/$(hostname | tr A-Z a-z).env; CLD=$(sed -n 's/^CLD_COMMANDS=//p' $E); PB=$(sed -n 's/^PINNED_BUDDY=//p' $E)
for r in ~/agent-editor/tools/pc-link "$CLD" "$PB" ~/agent-editor/tools/bridge ~/agent-editor/tools/skills; do echo "== $r"; git -C "$r" branch --show-current; git -C "$r" log --oneline -1; git -C "$r" status --short; done
. ~/agent-editor/tools/bridge/scripts/_winenv.sh
cat ~/.config/pc-link/editor.env   # which editor this PC runs (Agent Editor or VS Code), its paths
X="$WSL_USERPROFILE/AppData/Local/Programs/AgentEditor/resources/app/extensions/local.agent-tabs"; [ -d "$X" ] || X="$WSL_USERPROFILE/.vscode/extensions/local.agent-tabs-0.0.1"; grep -n 'const VERSION' "$X/core.js"
U="$WSL_USERPROFILE/AppData/Roaming/Agent Editor/User/settings.json"; [ -f "$U" ] || U="$WSL_USERPROFILE/AppData/Roaming/Code/User/settings.json"; grep -n 'tabs.title' "$U"
ps -ef | grep -E '[s]erver/server.py|[c]dp_daemon'; curl -s -m 3 http://127.0.0.1:7777/health
gh auth status 2>&1 | grep -E 'account|Active'
```

Report: what is missing, how far each repo is behind, local changes per file, stray files, and runtime-only tmux settings.

## 4. Update a repo without losing local changes

```bash
cd ~/<repo>
git switch -c <pc>-local-$(date +%F) && git add -A && git commit -m "<PC> local changes before sync (backup, not pushed)"
GH_TOKEN=... git fetch origin <branch> && git switch <branch> && git merge --ff-only origin/<branch>
git diff <old-commit> <backup-branch> -- <file> | git apply --3way    # re-apply one kept change
```

Classify each changed file and report the list:

| Class | Action |
|---|---|
| The new code already covers it | Leave it on the backup branch |
| PC-specific (paths, Windows user, `_winenv.sh` values) | Re-apply on top, do not push |
| A general fix the new code lacks | Re-apply and push (Erik's OK) |

A file installed outside git (for example an extension in VS Code's `.vscode/extensions` or Agent Editor's `resources/app/extensions`) that differs from every git version: commit it to the backup branch with a temporary index before overwriting it.

A diff that is only `chmod +x` (S1's README does it): `git checkout -- <files>`, pull, `chmod +x` again.

## 5. Install

```bash
# S0 first (pc-link README, Add a PC). Its sync installs S1, S2, S4 (manifest "rollout") and copies the local extensions into VS Code (Agent Editor has them built in).
"$CLD"/setup-restore/install.sh    # S1 by hand
~/agent-editor/tools/bridge/install.sh # S2
"$PB"/install.sh                   # S4
cd ~/agent-editor/tools/skills && ./install.sh  # S3
# Erik, once, in Windows PowerShell: keeps WSL running when the editor closes (agents may not install it)
#   powershell -ExecutionPolicy Bypass -File \\wsl.localhost\Ubuntu-24.04\home\<user>\browser-claude-bridge\windows\install-wsl-keepalive.ps1
```

`~/.tmux.conf` comes from pc-link (shared, per-PC paths filled in). On a PC without pc-link, write this (quote the path, Windows user names can have spaces), then `tmux source-file ~/.tmux.conf`:

```tmux
set -g set-titles on
set -g set-titles-string "#S"
set -as terminal-features ",*:RGB"
```

`terminal.integrated.tabs.title` comes from pc-link (shared editor settings keys). After a change Erik reloads the window. Check that `state/agent-tabs.log` in the queue shows `<VERSION> activate` from one extension host pid only.

Bridge (only if it runs on this PC):

```bash
kill <server.py pid> <cdp_daemon pid>; ~/agent-editor/tools/bridge/scripts/bridge-watchdog    # restarts both, never Chrome
cd /mnt/c && powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w ~/agent-editor/tools/bridge/windows/install-watchdog.ps1)"   # task BrowserBridgeWatchdog, every minute
```

## 6. Tests (report each with its output)

`Q="$WSL_USERPROFILE/.claude/agent-tabs"`. T1 and T2 tested the retired sessions-overview panel and are dropped.

| # | Do | PASS when |
|---|---|---|
| T3 | Throwaway: `tmux new-session -d -s t3 -c <dir>`, `tmux send-keys -t t3:0.0 -l claude` then a separate `tmux send-keys -t t3:0.0 Enter`, open its tab (`{"session":"t3"}` into `$Q`), rename the tab to `wsl` (`{"action":"rename","from":"t3","to":"wsl"}`), then `agent-rename <pane> <N>cld-rename-test` | all three labels PASS, tab `renamed from "wsl"`, exit 0 |
| T4 | Move one tab, then poll for a matching snapshot with one 90 s deadline (the setup-restore watcher checks once a minute); stop on a match or report timeout | `~/.config/setup-restore/` has a snapshot whose `groups` equal `$Q/state/layout-<pid>.json`. `cld setup-restore --dry-run` lists every session. |
| T5 | Full restart (section 7) | every `tab` line PASS, every `name` line PASS (`NO NAME` only for a conversation never renamed), the caller tab closes (it stays open by design when it shows one of the restored sessions), each tab is back in its saved group, `curl 127.0.0.1:7777/health` answers with no manual start |
| T6 | Bridge only: `browser-bridge open-panel --account <account of the open bridge window>`, then `browser-bridge message <panel> --task t1 --step 1/2 "...reply OK"`, then `--step 2/2` twice | `GET /tasks` shows `step 2`, `attempt 2`. The panel card shows `step 2/2 · try 2`. Then `browser-bridge task t1 done` and `close-panel`. |

T3: start `claude` from a shell, the way `agent-spawn` does. If `claude`
runs as the pane's own command, label 1 reports SKIP. Before every test use a
fresh target/pane lookup. Send literal text with `send-keys -l`, then Enter in
a separate call. Capture the current input to confirm submission. If the same
text is pending, send Enter only. If a busy Codex shows `tab to queue message`,
send Tab instead to queue the existing text. Confirm submission/queueing without
retyping it.

For tab creation, prefer `agent-spawn` / `agent-spawn retab <session>` when
applicable: only a fresh `[ok]` from the caller-window check is confirmation.
For direct queue requests in these tests, record the log position before the
request and verify fresh log entries plus live tab/layout and attached-client
state. A printed request or an old `open` log line is not a pass. Bound all
readiness waits by a single deadline; leave failures visible in the T3–T6 report.

## 7. T5, the full restart

Before: no agent busy (check each pane), no unsent text in agent prompts, newest snapshot matches the live layout, and every open tab is in the snapshot. Close stray tabs with `tmux detach-client -s <session>` (the tab closes, the session keeps running). Copy anything you need out of `/tmp` first, because `wsl --shutdown` wipes it.

1. Run `scripts/restart-test.ps1` (in this skill) detached, so it outlives WSL:
   ```bash
   cp ~/agent-editor/tools/skills/pc-setup-sync/scripts/restart-test.ps1 "$WSL_USERPROFILE/AppData/Local/Temp/"
   cd /mnt/c && powershell.exe -NoProfile -Command "Start-Process powershell.exe -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','\"$(wslpath -w "$WSL_USERPROFILE")\AppData\Local\Temp\restart-test.ps1\"'"
   ```
   It closes the editor gracefully (no force kill), then runs `wsl --shutdown`. Log: `%TEMP%\restart-test.log`.
2. Erik reopens the editor, opens a plain WSL terminal (no `tmux` first, no manual `/resume`), and runs `cld setup-restore 2>&1 | tee /tmp/t5-restore.log`.
3. Verify the log, the groups in `$Q/state/layout-<pid>.json` against the snapshot, `tmux list-clients` (every tab has a client), and `/health`.

## 8. Recover from a bad restore

| Symptom | Fix |
|---|---|
| Tabs piled into one group, or dead tabs (`could not attach`) | Stop the saver: `pkill -f 'setup-restore watch'`. Move snapshots written after the bad restore out of `~/.config/setup-restore/`. Check that `cld setup-restore --dry-run` shows the good snapshot time. Detach any tabs not in that snapshot. Run the restore again. |
| No snapshot as recent as expected | The watcher writes a snapshot only when something changed and at least one agent runs. Use the newest one, `--dry-run` first. |
| A session runs with no tab (`attached=0`) | `echo '{"session":"<name>"}' > "$Q/open-$(date +%s%N).json"` |

## 9. Pitfalls seen

| Symptom | Cause | Fix |
|---|---|---|
| `git fetch`: `Repository not found` | another `gh` account is active | `GH_TOKEN=$(gh auth token -u demchukerik-id)` per command |
| `agent-rename` tab label never passes | queue path hard-coded to another PC's Windows user | queue from `_winenv.sh` (fixed in S2 `721ee17`) |
| `open-panel`: `no window titled '<x>@ - bridge pfl'` | default account has no bridge window on this PC | `--account` of the window that is open (`powershell.exe "(Get-Process chrome).MainWindowTitle"`) |
| A panel opened by hand is not in `browser-bridge list` | opened in normal Chrome, not the bridge Chrome | open it in the `bridge pfl` window, or use `open-panel` |
| The extension install is refused by the safety check | overwriting a file not in git | back it up to the backup branch first, then get Erik's explicit OK |
| Bridge down after `wsl --shutdown` | `BrowserBridgeWatchdog` task missing | install it (section 5) |

## 10. Talking to the other PC

`remote-bridge send <pc>:%<pane> "<text>"`, `remote-bridge share <file>`, `remote-bridge get <pc>:<file>`. Report after every milestone and whenever you are blocked. After a restart your pane id changes, so send the new one first. Include the exact milestone/artifact path and ask the receiver for
`ACK <milestone-or-path>`. Check that text left the current input. If it is
still pending, submit with Enter only. If a busy Codex shows `tab to queue message`,
use Tab to queue the existing text instead. Never resend the text. Only the explicit
ACK confirms receipt. Give the receiver up to five minutes, then report missing
ACK as unconfirmed and continue independent work. Do not wait on an agent by
repeatedly capturing its pane.

#!/usr/bin/env bash
# Installs or updates the Agent Editor Linux-side package for the current user. Idempotent.
#   install.sh <payload.tgz> <windows install dir, e.g. C:\Users\me\AppData\Local\Programs\Agent Editor>
# Layout: ~/.local/share/agent-editor/versions/<version>/, with `current` pointing at the live one.
# Everything outside that folder points through `current`, so an update is one symlink switch
# and never rewrites a file a running agent is using. Prints "STEP <name> ok" per step.
set -euo pipefail
TGZ=${1:?payload.tgz}
WIN_DIR=${2:?windows install dir}
ROOT="$HOME/.local/share/agent-editor"
CUR="$ROOT/current"
mkdir -p "$ROOT/versions" "$HOME/.local/bin" "$HOME/.config/agent-editor" "$HOME/.config/agent-files" "$HOME/.config/pc-link" "$HOME/.claude/commands"

exec 9>"$ROOT/install.lock"
flock -w 60 9 || { echo "STEP lock FAILED: another install is running"; exit 4; }

# 1. Unpack beside the live version, then switch.
TMP=$(mktemp -d "$ROOT/versions/.new.XXXXXX")
trap 'rm -rf "$TMP"' EXIT
tar -xzf "$TGZ" -C "$TMP"
V=$(tr -d '[:space:]' < "$TMP/VERSION")
case "$V" in ''|*[!A-Za-z0-9._-]*) echo "STEP unpack FAILED: bad version '$V'"; exit 5;; esac
rm -rf "$ROOT/versions/$V"
mv "$TMP" "$ROOT/versions/$V"
trap - EXIT
chmod 755 "$ROOT/versions/$V"
chmod +x "$ROOT/versions/$V"/bin/* "$ROOT/versions/$V"/hooks/*.sh "$ROOT/versions/$V"/setup-restore/setup.py \
  "$ROOT/versions/$V"/pinned-buddy/agent-files/indexer/agent_files.py "$ROOT/versions/$V"/pinned-buddy/plugin/bin/* 2>/dev/null || true
ln -sfn "versions/$V" "$ROOT/current.new" && mv -T "$ROOT/current.new" "$CUR"
echo "STEP unpack ok ($V)"

# 2. Commands on PATH.
for f in "$CUR"/bin/*; do
  n=$(basename "$f"); [ "$n" = _winenv.sh ] && continue
  ln -sfn "$f" "$HOME/.local/bin/$n"
done
for n in cld cdx all setup-restore; do ln -sfn "$CUR/setup-restore/setup.py" "$HOME/.local/bin/$n"; done
ln -sfn "$CUR/pinned-buddy/agent-files/indexer/agent_files.py" "$HOME/.local/bin/agent-files"
for n in pinned-buddy-pin pinned-buddy-note; do ln -sfn "$CUR/pinned-buddy/plugin/bin/$n" "$HOME/.local/bin/$n"; done
for f in "$CUR"/commands/*.md; do ln -sfn "$f" "$HOME/.claude/commands/$(basename "$f")"; done
# Skills for Claude Code and Codex. A skill folder the user already has (a real folder, or a link
# that does not point into Agent Editor) is left alone.
mkdir -p "$HOME/.claude/skills" "$HOME/.agents/skills"
for d in "$CUR"/skills/*/; do
  n=$(basename "$d")
  for t in "$HOME/.claude/skills/$n" "$HOME/.agents/skills/$n"; do
    if [ ! -e "$t" ] && [ ! -L "$t" ] || readlink "$t" | grep -q 'agent-editor/'; then ln -sfn "$CUR/skills/$n" "$t"; fi
  done
done
echo "STEP commands ok"

# 3. Which editor these scripts talk to (the scripts read this path).
WIN_USERPROFILE=$(cd /mnt/c 2>/dev/null && cmd.exe /c "echo %USERPROFILE%" 2>/dev/null | tr -d '\r' | tail -n 1)
WIN_APPDATA=$(cd /mnt/c 2>/dev/null && cmd.exe /c "echo %APPDATA%" 2>/dev/null | tr -d '\r' | tail -n 1)
case "$WIN_USERPROFILE" in ''|%*) echo "STEP editor FAILED: cannot reach Windows (cmd.exe) from this Linux box"; exit 6;; esac
APP=$(wslpath -u "$WIN_DIR"); DATA=$(wslpath -u "$WIN_APPDATA"); PROFILE=$(wslpath -u "$WIN_USERPROFILE")
# AGENT_EDITOR_STATE_DIR (a WSL path) replaces <Windows profile>/.claude as the shared state folder.
# Tests on a PC that already runs the agent system set it, so a test box never writes into the live one.
STATE="${AGENT_EDITOR_STATE_DIR:-$PROFILE/.claude}"
NAME=$(basename "$APP")
cat > "$HOME/.config/pc-link/editor.env" <<ENV
# Written by Agent Editor's setup. Which editor this Linux box runs the agent system in.
EDITOR_APP=agent-editor
EDITOR_NAME="$NAME"
EDITOR_USER_DIR="$DATA/$NAME/User"
EDITOR_LOG_DIR="$DATA/$NAME/logs"
EDITOR_EXT_DIR="$APP/resources/app/extensions"
EDITOR_EXT_VERSIONED=0
EDITOR_CLI="$APP/bin/agent-editor.cmd"
ENV
echo "$STATE/agent-files" > "$HOME/.config/agent-files/out"
# The tab queue the scripts write to, for every login shell (agent-spawn reads AGENT_TABS_DIR).
printf 'export AGENT_TABS_DIR="%s/agent-tabs"\n' "$STATE" > "$HOME/.config/agent-editor/env"
ENVLINE='[ -r "$HOME/.config/agent-editor/env" ] && . "$HOME/.config/agent-editor/env"'
grep -qF "$ENVLINE" "$HOME/.profile" 2>/dev/null || printf '%s\n' "$ENVLINE" >> "$HOME/.profile"
mkdir -p "$STATE/agent-files" "$STATE/agent-tabs"
echo "STEP editor ok ($NAME)"

# 4. tmux: one include line in the user's config, our settings in our own file.
cat > "$HOME/.config/agent-editor/tmux.conf" <<'CONF'
# Agent Editor. Rewritten by every install; put your own settings in ~/.tmux.conf.
set -g set-clipboard on
set -g allow-passthrough on
set -s extended-keys on
set -as terminal-features ",*:extkeys"
set -as terminal-features ",*:RGB"
set -g mouse on
# The editor tab already shows the session name, so tmux's own status line is off.
set -g status off
# The editor tab shows the tmux session name.
set -g set-titles on
set -g set-titles-string "#S"
source-file -q ~/.local/share/agent-editor/current/pinned-buddy/agent-files/tmux.conf
# Saves the open sessions every minute so a restart can bring them back.
run-shell -b '[ -x "$HOME/.local/bin/setup-restore" ] && exec "$HOME/.local/bin/setup-restore" watch >/dev/null 2>&1'
CONF
LINE='source-file -q ~/.config/agent-editor/tmux.conf'
grep -qF "$LINE" "$HOME/.tmux.conf" 2>/dev/null || printf '%s\n' "$LINE" >> "$HOME/.tmux.conf"
tmux source-file "$HOME/.config/agent-editor/tmux.conf" 2>/dev/null || true   # only when a server runs
echo "STEP tmux ok"

# 5. Claude Code hooks: ours are known by "agent-editor/current" in the command; the user's stay.
python3 - <<'PY'
import json, os
path = os.path.expanduser('~/.claude/settings.json')
os.makedirs(os.path.dirname(path), exist_ok=True)
s = json.load(open(path)) if os.path.exists(path) else {}
cur = '$HOME/.local/share/agent-editor/current'
ours = [('SessionStart', f'bash "{cur}/hooks/agent-peer-intro.sh"'),
        ('UserPromptSubmit', f'sh "{cur}/pinned-buddy/agent-files/indexer/prompt-hook.sh"'),
        ('PreCompact', f'sh "{cur}/pinned-buddy/agent-files/indexer/compact-hook.sh"'),
        ('PreToolUse', f'sh "{cur}/skills/harness-memory/scripts/hook.sh"'),
        ('Stop', f'sh "{cur}/skills/harness-memory/scripts/hook.sh" stop')]
hooks = s.setdefault('hooks', {})
for event in list(hooks):
    kept = [(g, [h for h in g.get('hooks', []) if 'agent-editor/current' not in h.get('command', '')]) for g in hooks[event]]
    hooks[event] = [dict(g, hooks=h) for g, h in kept if h or not g.get('hooks')]
    if not hooks[event]: del hooks[event]
for event, command in ours:
    hooks.setdefault(event, []).append({'hooks': [{'type': 'command', 'command': command, 'timeout': 5}]})
tmp = path + '.agent-editor.tmp'
json.dump(s, open(tmp, 'w'), indent=2); os.replace(tmp, path)
PY
# Codex: the same harness-memory hooks (tool calls and end of turn). Codex asks the user to trust a new hook once (/hooks).
python3 - <<'PY'
import json, os
path = os.path.expanduser('~/.codex/hooks.json')
os.makedirs(os.path.dirname(path), exist_ok=True)
s = json.load(open(path)) if os.path.exists(path) else {}
cmd = 'sh "$HOME/.local/share/agent-editor/current/skills/harness-memory/scripts/hook.sh"'
hooks = s.setdefault('hooks', {})
for event in list(hooks):
    kept = [(g, [h for h in g.get('hooks', []) if 'agent-editor/current' not in h.get('command', '')]) for g in hooks[event]]
    hooks[event] = [dict(g, hooks=h) for g, h in kept if h or not g.get('hooks')]
    if not hooks[event]: del hooks[event]
hooks.setdefault('PreToolUse', []).append({'hooks': [{'type': 'command', 'command': cmd, 'timeout': 5}]})
hooks.setdefault('Stop', []).append({'hooks': [{'type': 'command', 'command': cmd + ' stop', 'timeout': 5}]})
tmp = path + '.agent-editor.tmp'
json.dump(s, open(tmp, 'w'), indent=2); os.replace(tmp, path)
PY
echo "STEP hooks ok"

# 6. The pin plugin, when Claude Code is installed (setup runs this again after installing it).
export PATH="$HOME/.local/bin:$PATH"
if command -v claude >/dev/null 2>&1; then
  claude plugin marketplace remove pinned-buddy >/dev/null 2>&1 || true
  if claude plugin marketplace add "$CUR/pinned-buddy" >/dev/null 2>&1 && claude plugin install pinned-buddy@pinned-buddy >/dev/null 2>&1; then
    echo "STEP plugin ok"
  else
    echo "STEP plugin FAILED: pins are off, everything else works"
  fi
else
  echo "STEP plugin skipped (Claude Code not installed yet)"
fi

# 7. Keep this version and the one before it.
ls -1dt "$ROOT"/versions/*/ 2>/dev/null | tail -n +3 | while read -r old; do
  [ "$(readlink -f "$old")" = "$(readlink -f "$CUR")" ] || rm -rf "$old"
done
echo "STEP done ok ($V)"

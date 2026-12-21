#!/bin/sh
# Installs pinned-buddy (Claude Code plugin) and agent-files (editor extension + indexer).
# The editor is Agent Editor or VS Code, from pc-link's ~/.config/pc-link/editor.env (VS Code without it).
#   ./install.sh              install both
#   ./install.sh --plugin     install only the pinned-buddy plugin
#   ./install.sh --uninstall  remove both
set -e
REPO=$(cd "$(dirname "$0")" && pwd)
INDEXER="$REPO/agent-files/indexer"
HOOK="sh '$INDEXER/prompt-hook.sh'"
COMPACT_HOOK="sh '$INDEXER/compact-hook.sh'"
TMUX_LINE="source-file -q '$REPO/agent-files/tmux.conf'"
# tmux reads ~/.tmux.conf, or ~/.config/tmux/tmux.conf when that is the one in use.
TMUX_CONF="$HOME/.tmux.conf"
[ ! -e "$TMUX_CONF" ] && [ -e "$HOME/.config/tmux/tmux.conf" ] && TMUX_CONF="$HOME/.config/tmux/tmux.conf"
VERSION=$(sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' "$REPO/agent-files/extension/package.json")

# The editor this PC runs agent-files in: pc-link writes its profile per PC. Without one it is
# VS Code, with versioned extension folders in the Windows profile's .vscode\extensions.
EDITOR_ENV="${PC_LINK_EDITOR_ENV:-$HOME/.config/pc-link/editor.env}"
# shellcheck source=/dev/null
[ -r "$EDITOR_ENV" ] && . "$EDITOR_ENV"
EDITOR_NAME=${EDITOR_NAME:-VS Code}

say() { printf '%s\n' "$*"; }
need() { command -v "$1" >/dev/null || { say "Missing: $1. $2"; exit 1; }; }

# The Windows profile folder, as a WSL path (empty outside WSL).
win_home() {
  command -v cmd.exe >/dev/null || return 0
  wslpath "$(cd /mnt/c && cmd.exe /c 'echo %USERPROFILE%' 2>/dev/null | tr -d '\r')"
}

# The agent-files extension folder for Windows profile $1: local.agent-files in Agent Editor's
# extension folder (EDITOR_EXT_VERSIONED=0), local.agent-files-<version> otherwise.
ext_path() {
  dir=${EDITOR_EXT_DIR:-$1/.vscode/extensions}
  if [ "${EDITOR_EXT_VERSIONED:-1}" = 0 ]; then echo "$dir/local.agent-files"; else echo "$dir/local.agent-files-$VERSION"; fi
}

# A removed repo or missing Bun is a quiet skip even before the updater can start.
pin_start_command() {
  python3 - "$REPO" "$1" <<'EOF'
import shlex, sys
pin = shlex.quote(sys.argv[1] + '/plugin/bin/pinned-buddy-pin')
print('PATH="$HOME/.bun/bin:$PATH"; if [ -x ' + pin + ' ] && command -v bun >/dev/null; then ' + pin + ' ' + sys.argv[2] + '; else mkdir -p "$HOME/.local/state/pinned-buddy"; printf "%s\\n" "skipped: repository or bun missing" >> "$HOME/.local/state/pinned-buddy/plugin-update.log"; fi 2>/dev/null || :')
EOF
}

# Adds (add) or removes (remove) the agent-files hooks in ~/.claude/settings.json: the prompt
# hook, and the compaction hook that updates the Agent Sessions view when a chat compacts.
# With Codex (~/.codex), in ~/.codex/hooks.json: the prompt hook, an index run when a turn ends
# or a compaction is done, and the pin's strip reopened when a chat starts and closed when it
# ends (Codex has no plugin).
# Codex runs a new or changed hook only after you trust it in Codex (/hooks).
prompt_hook() {
  python3 - "$1" "$HOOK" "$COMPACT_HOOK" "$INDEXER" "$REPO" "$(pin_start_command --attach)" <<'EOF'
import json, os, sys
action, prompt, compact, indexer, repo, attach = sys.argv[1:]
# Each hook is known by its script's path inside the repo, so only these entries are touched.
both = [('UserPromptSubmit', '/agent-files/indexer/prompt-hook.sh', prompt), ('PreCompact', '/agent-files/indexer/compact-hook.sh', compact)]
# Codex: an index run when a turn ends and after a compaction (PostCompact; the Claude
# PreCompact watcher waits for a line Codex does not write).
index = f"(setsid '{indexer}/agent_files.py' index --quiet >/dev/null 2>&1 &)"
codex = [both[0], ('PreCompact', both[1][1], None),
         ('Stop', "/agent-files/indexer/agent_files.py' index", index), ('PostCompact', "/agent-files/indexer/agent_files.py' index", index),
                ('SessionStart', '/plugin/bin/pinned-buddy-pin', attach),
                ('SessionEnd', '/plugin/bin/pinned-buddy-pin', f'PATH="$HOME/.bun/bin:$PATH" \'{repo}/plugin/bin/pinned-buddy-pin\' --detach')]
for path, hooks in (('~/.claude/settings.json', both), ('~/.codex/hooks.json', codex)):
    path = os.path.expanduser(path)
    if not os.path.isdir(os.path.dirname(path)):
        continue
    settings = json.load(open(path)) if os.path.exists(path) else {}
    for event, script, command in hooks:
        groups = settings.setdefault('hooks', {}).setdefault(event, [])
        # Only these entries go: other hooks in a group (and its matcher) stay, and a group is
        # dropped only when it held nothing else.
        kept = [(g, [h for h in g.get('hooks', []) if script not in h.get('command', '')]) for g in groups]
        groups[:] = [dict(g, hooks=h) for g, h in kept if h or not g.get('hooks')]
        if action == 'add' and command:
            # Codex allows a SessionEnd hook 3 s at most (more is cut to 3, with a warning).
            groups.append({'hooks': [{'type': 'command', 'command': command, 'timeout': 3 if event == 'SessionEnd' else 5}]})
        if not groups:
            del settings['hooks'][event]
    json.dump(settings, open(path, 'w'), indent=4 if 'codex' in path else 2)
EOF
}

# Claude's plugin mod and Codex have different start paths. Keep the update check outside
# the cached plugin, so even an old mod gets the new check after installation.
plugin_start_hook() {
  python3 - "$1" "$REPO" "$(pin_start_command --check-update)" <<'EOF'
import json, os, sys
action, repo, command = sys.argv[1:]
path = os.path.expanduser('~/.claude/settings.json')
if not os.path.isdir(os.path.dirname(path)):
    sys.exit(0)
settings = json.load(open(path)) if os.path.exists(path) else {}
groups = settings.setdefault('hooks', {}).setdefault('SessionStart', [])
for group in groups:
    group['hooks'] = [h for h in group.get('hooks', []) if '/plugin/bin/pinned-buddy-pin' not in h.get('command', '') or '--check-update' not in h.get('command', '')]
groups[:] = [g for g in groups if g.get('hooks')]
if action == 'add':
    groups.append({'hooks': [{'type': 'command', 'command': command, 'timeout': 5}]})
if not groups:
    del settings['hooks']['SessionStart']
with open(path, 'w') as f:
    json.dump(settings, f, indent=2)
EOF
}

if [ "$1" = "--uninstall" ]; then
  claude plugin marketplace remove pinned-buddy || true
  rm -f "$HOME/.local/bin/agent-files" "$HOME/.local/bin/pinned-buddy-note" "$HOME/.local/bin/pinned-buddy-pin" "$HOME/.config/agent-files/out"
  plugin_start_hook remove
  prompt_hook remove
  [ -e "$TMUX_CONF" ] && sed -i '\#agent-files/tmux.conf#d' "$TMUX_CONF"
  tmux set-hook -gu client-focus-in 2>/dev/null || true
  WIN=$(win_home)
  [ -n "$WIN" ] && rm -rf "$(ext_path "$WIN")"
  say "Removed. Reload Window in $EDITOR_NAME (Developer: Reload Window)."
  exit 0
fi

need claude "Install Claude Code: https://claude.com/claude-code"
need tmux "Install it with: sudo apt install tmux"
need python3 "Install it with: sudo apt install python3"

# pin-buddy is this plugin's old name: its pins move over at the next chat start.
claude plugin marketplace list 2>/dev/null | grep -qw pin-buddy && claude plugin marketplace remove pin-buddy
claude plugin marketplace add "$REPO"
claude plugin marketplace update pinned-buddy
claude plugin update pinned-buddy@pinned-buddy --scope user || claude plugin install pinned-buddy@pinned-buddy --scope user
plugin_start_hook add
mkdir -p "$HOME/.local/bin" && for b in pinned-buddy-note pinned-buddy-pin; do ln -sfn "$REPO/plugin/bin/$b" "$HOME/.local/bin/$b"; done
say "pinned-buddy installed. Run /reload-plugins in open chats."
[ "$1" = "--plugin" ] && exit 0

mkdir -p "$HOME/.local/bin" "$HOME/.config/agent-files"
chmod +x "$INDEXER/agent_files.py"
ln -sfn "$INDEXER/agent_files.py" "$HOME/.local/bin/agent-files"
prompt_hook add
# Codex chats draw their pin with Bun (pinned-buddy-pin and its hooks).
[ -d "$HOME/.codex" ] && ! command -v bun >/dev/null && [ ! -x "$HOME/.bun/bin/bun" ] &&
  say "Codex found but not Bun: Codex chats get no pin until you install it (curl -fsSL https://bun.sh/install | bash)."
# The focus hook tells the editor view which tab's chat is active.
grep -qF "$TMUX_LINE" "$TMUX_CONF" 2>/dev/null || echo "$TMUX_LINE" >> "$TMUX_CONF"
tmux source-file "$REPO/agent-files/tmux.conf" 2>/dev/null || true

WIN=$(win_home)
if [ -z "$WIN" ]; then
  say "Not in WSL: the agent-files command is installed, the $EDITOR_NAME extension is not."
  exit 0
fi
echo "$WIN/.claude/agent-files" > "$HOME/.config/agent-files/out"
EXT=$(ext_path "$WIN")
rm -rf "$EXT" && mkdir -p "$EXT" && cp -r "$REPO/agent-files/extension/." "$EXT/"
"$HOME/.local/bin/agent-files" index --quiet
say "agent-files installed into $EXT. Reload Window in $EDITOR_NAME (Developer: Reload Window)."

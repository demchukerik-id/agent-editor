#!/bin/sh
# Installs detonate-session: the detonate-session command and the /detonate-session slash command.
#   ./install.sh              install
#   ./install.sh --allow      install, and let Claude run detonate-session without a permission prompt
#   ./install.sh --uninstall  remove
set -e
REPO=$(cd "$(dirname "$0")" && pwd)
BIN="$HOME/.local/bin/detonate-session"
CMD="$HOME/.claude/commands/detonate-session.md"
RULE='Bash(detonate-session:*)'

say() { printf '%s\n' "$*"; }
need() { command -v "$1" >/dev/null || { say "Missing: $1. $2"; exit 1; }; }

# Adds (add) or removes (remove) the allow rule in ~/.claude/settings.json.
allow_rule() {
  python3 - "$1" "$RULE" <<'EOF'
import json, os, sys
action, rule = sys.argv[1:]
path = os.path.expanduser('~/.claude/settings.json')
settings = json.load(open(path)) if os.path.exists(path) else {}
allow = settings.setdefault('permissions', {}).setdefault('allow', [])
allow[:] = [r for r in allow if r != rule] + ([rule] if action == 'add' else [])
json.dump(settings, open(path, 'w'), indent=2)
EOF
}

if [ "$1" = "--uninstall" ]; then
  rm -f "$BIN" "$CMD"
  allow_rule remove
  say "Removed. Its log stays in ~/.local/state/detonate/."
  exit 0
fi

need claude "Install Claude Code: https://claude.com/claude-code"
need tmux "Install it with: sudo apt install tmux"
need python3 "Install it with: sudo apt install python3"

mkdir -p "$HOME/.local/bin" "$HOME/.claude/commands"
chmod +x "$REPO/bin/detonate-session"
ln -sf "$REPO/bin/detonate-session" "$BIN"
ln -sf "$REPO/commands/detonate-session.md" "$CMD"
[ "$1" = "--allow" ] && allow_rule add && say "Added $RULE to ~/.claude/settings.json."

say "Installed: $BIN and /detonate-session."
command -v detonate-session >/dev/null || say "Add ~/.local/bin to your PATH."
command -v agent-files >/dev/null || say "Optional: install pinned-buddy (agent-files) so files made by shell commands are found too."
command -v agent-close >/dev/null || say "Optional: without agent-close the session's tmux window closes, but its VS Code tab stays open."

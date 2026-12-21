#!/bin/sh
# Installs setup-restore: the cld/cdx/all commands, the saver link, and the ~/.tmux.conf line
# that starts the saver with every tmux server. Run again any time; it changes nothing twice.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$HOME/.local/bin"
for name in cld cdx all setup-restore; do ln -sfn "$HERE/setup.py" "$HOME/.local/bin/$name"; done
WATCH='exec "$HOME/.local/bin/setup-restore" watch >/dev/null 2>&1'
grep -qF "$WATCH" "$HOME/.tmux.conf" 2>/dev/null || printf '%s\n%s\n' \
  "# setup-restore's saver: one per tmux server, checks every minute, exits with the server." \
  "run-shell -b '$WATCH'" >> "$HOME/.tmux.conf"
tmux run-shell -b "$WATCH" 2>/dev/null || true   # start it now when tmux runs
echo "setup-restore installed: cld/cdx/all setup-restore [--dry-run]"

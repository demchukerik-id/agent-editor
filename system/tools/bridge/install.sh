#!/usr/bin/env bash
# browser-claude-bridge — one-command setup
set -euo pipefail

VERSION="0.1.0"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/claude-web-bridge"

# --- colors ---
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
RED='\033[0;31m'
BOLD='\033[1m'
NC='\033[0m'

info()  { printf "${GREEN}[bridge]${NC} %s\n" "$*"; }
warn()  { printf "${YELLOW}[bridge]${NC} %s\n" "$*"; }
error() { printf "${RED}[bridge]${NC} %s\n" "$*" >&2; exit 1; }

# --- uninstall ---
# Removes the links install.sh made. Config and token stay; delete them with
# rm -rf "$CONFIG_DIR" if you want them gone too.
if [[ "${1:-}" == "--uninstall" ]]; then
  REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  for l in "$HOME/.local/bin"/* "$HOME/.claude/commands"/*; do
    [ -L "$l" ] && [[ "$(readlink "$l")" == "$REPO_DIR"/* ]] && rm -f "$l"
  done
  info "Removed links into $REPO_DIR. Config left in $CONFIG_DIR."
  exit 0
fi

# --- prereqs ---
require() { command -v "$1" >/dev/null 2>&1 || error "missing dependency: $1 (install it and re-run)"; }
require python3
require curl
require git

# --- refuse to run as root ---
# A previous install with sudo can leak root-owned files into $CONFIG_DIR
# (e.g. panels.json). The operator's normal user then can't edit them and
# `tee` / `chown` workarounds are needed. The server doesn't need root to
# bind 7777, so refuse sudo by default.
if [[ "${EUID}" -eq 0 && -z "${ALLOW_ROOT_INSTALL:-}" ]]; then
  error "do not run install.sh as root. The server runs as your user; root-owned config files break the extension. Set ALLOW_ROOT_INSTALL=1 to override."
fi

# --- config dir + token ---
mkdir -p "$CONFIG_DIR"
TOKEN_FILE="$CONFIG_DIR/token"
if [[ ! -s "$TOKEN_FILE" ]]; then
  python3 -c 'import secrets; print(secrets.token_urlsafe(32))' > "$TOKEN_FILE"
  chmod 600 "$TOKEN_FILE"
  info "Generated bearer token: $TOKEN_FILE"
else
  info "Bearer token already exists at $TOKEN_FILE"
fi

# --- panels.json seed ---
PANELS_FILE="$CONFIG_DIR/panels.json"
if [[ ! -f "$PANELS_FILE" ]]; then
  REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  if [[ -f "$REPO_DIR/examples/panels.example.json" ]]; then
    cp "$REPO_DIR/examples/panels.example.json" "$PANELS_FILE"
    info "Seeded $PANELS_FILE from examples/panels.example.json — edit tab IDs for your chats"
  fi
fi

# --- accounts.json seed ---
ACCOUNTS_FILE="$CONFIG_DIR/accounts.json"
if [[ ! -f "$ACCOUNTS_FILE" ]]; then
  REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  cp "$REPO_DIR/examples/accounts.example.json" "$ACCOUNTS_FILE"
  info "Seeded $ACCOUNTS_FILE: set \"default\" to the Chrome account the bridge uses"
fi

# --- defensive ownership reset ---
# If any bridge state dir is root-owned (legacy sudo install), fix it now
# so the fresh user can write into it without sudo. Gap #14 from the
# 2026-05-11 onboarding test. The watcher itself is decommissioned, but its
# directories are still chowned below so an old root-owned install does not
# block the fresh user.
USER_UID_GID="$(id -u):$(id -g)"
chown -R "$USER_UID_GID" "$CONFIG_DIR" 2>/dev/null || true
for d in "$HOME/.bb-watcher" "$HOME/bb-watcher" "$HOME/.smux"; do
  [ -e "$d" ] && chown -R "$USER_UID_GID" "$d" 2>/dev/null || true
done

# --- ensure scripts + executables have the +x bit ---
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
chmod +x "$REPO_DIR"/scripts/* 2>/dev/null || true
chmod +x "$REPO_DIR/server/server.py" "$REPO_DIR/daemon/cdp_daemon.py" 2>/dev/null || true

# --- symlink CLI wrappers into ~/.local/bin so they're on PATH ---
# Without this, fresh tmux panes hit "browser-bridge: command not found"
# (the 2026-05-11 onboarding test surfaced this when error-log tried to
# dispatch and couldn't find the binary). Linking by name keeps both the
# short `browser-bridge` and the parallel `tmux-browser-bridge*` family
# discoverable from any login shell.
LOCAL_BIN="$HOME/.local/bin"
mkdir -p "$LOCAL_BIN"
for f in browser-bridge tmux-browser-bridge tmux-browser-list tmux-open-browser \
         tmux-browser-bridge-kill-agents tmux-browser-bridge-kill-all \
         agent-spawn agent-resume agent-close agent-project agent-workgroup agent-freeze \
         bridge-ready bridge-up bridge-doctor bridge-profiles bridge-send \
         bridge-verify-all bridge-watchdog bridge-alert bridge-open-panel bridge-close-panel bridge-login bridge-notify bridge-ram-check bridge-load agent-reaper; do
  src="$REPO_DIR/scripts/$f"
  [ -e "$src" ] || continue
  ln -sf "$src" "$LOCAL_BIN/$f"
done
ln -sf "$REPO_DIR/scripts/daemon-restart" "$LOCAL_BIN/bridge-daemon"

# --- link the slash commands so /create-claude and /create-codex resolve ---
# The commands call agent-spawn, so they belong with it. Without this a fresh
# machine has the script on PATH but no way to invoke it from a session.
CLAUDE_COMMANDS="$HOME/.claude/commands"
if [ -d "$HOME/.claude" ]; then
  mkdir -p "$CLAUDE_COMMANDS"
  for f in create-claude.md create-codex.md claim-group.md create-work-group.md; do
    ln -sf "$REPO_DIR/commands/$f" "$CLAUDE_COMMANDS/$f"
  done
fi
# --- Windows side: the CDP forwarder lives in %LOCALAPPDATA% ---
# Chrome binds 127.0.0.1:9333, which WSL cannot reach; the forwarder fronts it
# on 9334. bridge-ready starts it from %LOCALAPPDATA%, so put a copy there.
# The Windows username differs per PC, so the folder is asked for, not assumed.
if command -v cmd.exe >/dev/null 2>&1; then
  WIN_LAD="${BRIDGE_WIN_LOCALAPPDATA:-$(cd /mnt/c && cmd.exe /c 'echo %LOCALAPPDATA%' 2>/dev/null | tr -d '\r' | tail -n 1)}"
  WSL_LAD="$(wslpath -u "$WIN_LAD" 2>/dev/null || true)"
  if [ -n "$WSL_LAD" ] && [ -d "$WSL_LAD" ]; then
    cp "$REPO_DIR/windows/chrome-debug-forwarder.py" "$WSL_LAD/chrome-debug-forwarder.py"
    info "Copied the CDP forwarder to $WIN_LAD\\chrome-debug-forwarder.py"
  else
    warn "could not find %LOCALAPPDATA% on the Windows side; copy windows/chrome-debug-forwarder.py there by hand"
  fi
fi

# Remind the user if ~/.local/bin isn't already on PATH so the symlinks
# actually resolve. Don't fight bashrc — just print the hint.
case ":$PATH:" in
  *":$LOCAL_BIN:"*) ;;
  *) warn "add $LOCAL_BIN to PATH so the CLIs are discoverable. Append this to your shell rc:"
     printf '       export PATH="$HOME/.local/bin:$PATH"\n' >&2 ;;
esac

# --- summary ---
cat <<EOF

${BOLD}browser-claude-bridge installed.${NC}

  Config:        $CONFIG_DIR
  Bearer token:  $TOKEN_FILE
  Panels file:   $PANELS_FILE

Next steps:
  1. Start the bridge server:
       python3 server/server.py
  2. Start the CDP daemon (set CDP_HOST=<windows-host-ip> on WSL2):
       python3 daemon/cdp_daemon.py run
  3. Load the Chrome extension:
       chrome://extensions → Developer mode → Load unpacked → select ./ui/extension
  4. Open Claude in Chrome → click the orange Claude icon → side panel appears
  5. Open the bridge extension popup → paste the bearer token from $TOKEN_FILE
  6. Edit $PANELS_FILE to map friendly names (e.g. fedbot-research) to your tab IDs
  7. Send a test from any shell:
       scripts/bridge-call.sh examples/send-fast.json

Read more: skills/browser-claude-bridge/SKILL.md
EOF

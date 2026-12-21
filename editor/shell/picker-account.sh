#!/usr/bin/env bash
# picker-account.sh: one more signed-in account for Claude Code or Codex, used at the same time as the first.
#
#   picker-account.sh claude|codex new         make the next account folder, print its id (2, 3, ...)
#   picker-account.sh claude|codex link <id>   bring an account folder up to date, print its path
#
# The first account is the tool's own folder (~/.claude, ~/.codex), id "default", and is never touched.
# Each further account is a folder of its own (~/.claude-accounts/<id>, ~/.codex-accounts/<id>) that the tool
# is pointed at with CLAUDE_CONFIG_DIR or CODEX_HOME, so its login stays apart. Everything else in it is a link
# to the first account's folder: one set of settings, skills, hooks, memory and past chats for every account.
# No login file is read, copied or written here: the user signs in inside the tool.
set -euo pipefail
tool="${1:-}"; cmd="${2:-}"; id="${3:-}"
case "$tool" in
  claude) base="$HOME/.claude"; root="$HOME/.claude-accounts" ;;
  codex)  base="$HOME/.codex";  root="$HOME/.codex-accounts" ;;
  *) sed -n '2,5p' "$0"; exit 2 ;;
esac

link() {   # link <account folder>
  local dir="$1" name
  mkdir -p "$dir"
  if [[ "$tool" == claude ]]; then
    # all of ~/.claude but the login
    for path in "$base"/* "$base"/.[!.]*; do
      name="${path##*/}"
      [[ -e "$path" && "$name" != .credentials.json && "$name" != .claude.json ]] || continue
      [[ -e "$dir/$name" || -L "$dir/$name" ]] || ln -s "$path" "$dir/$name"
    done
    # Claude Code keeps its state (trusted folders, MCP servers, which account) in .claude.json beside the login:
    # start from the first account's, without anything that names or caches an account.
    [[ -e "$dir/.claude.json" || ! -e "$HOME/.claude.json" ]] || python3 - "$HOME/.claude.json" "$dir/.claude.json" <<'PY'
import json, re, sys
state = json.load(open(sys.argv[1], encoding='utf-8'))
keep = {k: v for k, v in state.items() if not re.search(r'oauth|account|subscription|cache|eligib|userid', k, re.I)}
json.dump(keep, open(sys.argv[2], 'w', encoding='utf-8'), indent=2)
PY
  else
    # Codex keeps databases and locks in its folder: those stay per account, only the shared setup and chats link
    for name in AGENTS.md config.toml hooks.json rules skills plugins memories sessions session_index.jsonl history.jsonl .hook-trust; do
      [[ -e "$base/$name" ]] || continue
      [[ -e "$dir/$name" || -L "$dir/$name" ]] || ln -s "$base/$name" "$dir/$name"
    done
  fi
}

case "$cmd" in
  new)
    n=2; while [[ -e "$root/$n" ]]; do n=$((n + 1)); done
    link "$root/$n"; echo "$n" ;;
  link)
    [[ "$id" =~ ^[A-Za-z0-9_-]+$ && -d "$root/$id" ]] || { echo "picker-account: no $tool account '$id'" >&2; exit 1; }
    link "$root/$id"; echo "$root/$id" ;;
  *) sed -n '2,5p' "$0"; exit 2 ;;
esac

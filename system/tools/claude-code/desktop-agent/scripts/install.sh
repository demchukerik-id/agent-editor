#!/usr/bin/env bash
# Install the desktop tools for every agent on this PC: build DesktopAgent.exe, then register the MCP server "desktop"
# for Claude Code (user scope) and Codex, and allow its tools without a prompt (Erik's yes, 2026-12-18). The daemon still
# asks on screen before a new app or a send/delete-like step, and refuses terminals and security apps.
# Safe to run again; new agent sessions get the tools, running ones after a restart.
set -eo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)   # the project folder (this script lives in scripts/)
"$ROOT/native/build.sh"
LAD=$(wslpath "$(cmd.exe /c 'echo %LOCALAPPDATA%' 2>/dev/null | tr -d '\r')")
EXE="$LAD/AgentEditor/tools/desktop-agent/DesktopAgent.exe"
PICS="$LAD/AgentEditor/desktop-agent/pictures"
NODE=$(command -v node)

claude mcp remove --scope user desktop >/dev/null 2>&1 || true
claude mcp add --scope user desktop -e DESKTOP_AGENT_EXE="$EXE" -e DESKTOP_AGENT_PICTURES="$PICS" -- "$NODE" "$ROOT/server/index.mjs"
python3 -I - "$HOME/.claude/settings.json" <<'PY'
import json, sys
p = sys.argv[1]; s = json.load(open(p))
allow = s.setdefault('permissions', {}).setdefault('allow', [])
if 'mcp__desktop' not in allow: allow.append('mcp__desktop')
with open(p, 'w') as f: json.dump(s, f, indent=2); f.write('\n')
PY

CFG="$HOME/.codex/config.toml"
if [ -f "$CFG" ]; then
	python3 -I - "$CFG" "$NODE" "$ROOT/server/index.mjs" "$EXE" "$PICS" <<'PY'
import re, sys
p, node, server, exe, pics = sys.argv[1:]
text = open(p).read()
text = re.sub(r'\n?\[mcp_servers\.desktop(\.[^\]]+)?\][^\[]*', '\n', text).rstrip() + '\n'
block = f'\n[mcp_servers.desktop]\ncommand = "{node}"\nargs = ["{server}"]\ntool_timeout_sec = 70\n\n[mcp_servers.desktop.env]\nDESKTOP_AGENT_EXE = "{exe}"\nDESKTOP_AGENT_PICTURES = "{pics}"\n'
tools = ['list_windows', 'get_window_state', 'act', 'create_annotation', 'clear_annotations', 'ask_user', 'set_status', 'set_cursor_speed', 'stop', 'move_cursor', 'release_cursor', 'locate_on_screen', 'computer']
block += ''.join(f'\n[mcp_servers.desktop.tools.{t}]\napproval_mode = "approve"\n' for t in tools)
open(p, 'w').write(text + block)
print('codex: desktop added to', p)
PY
fi
echo "installed: new agent sessions have mcp__desktop__list_windows and the rest"

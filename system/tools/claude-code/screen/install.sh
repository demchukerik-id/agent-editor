#!/usr/bin/env bash
# Install the screen tools for every agent on this PC: build the Windows helper, then register the MCP server
# "screen" for Claude Code (user scope, every project) and Codex, and allow its tools without a prompt.
# Safe to run again; new agent sessions get the tools, running ones after a restart.
set -eo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
"$HERE/helper/build.sh"
LAD=$(wslpath "$(cmd.exe /c 'echo %LOCALAPPDATA%' 2>/dev/null | tr -d '\r')")
EXE="$LAD/AgentEditor/tools/screen/ScreenCapture.exe"
CAPS="$LAD/AgentEditor/captures"
NODE=$(command -v node)

# Claude Code
claude mcp remove --scope user screen >/dev/null 2>&1 || true
claude mcp add --scope user screen -e SCREEN_CAPTURE_EXE="$EXE" -e SCREEN_CAPTURES_DIR="$CAPS" -- "$NODE" "$HERE/server/index.mjs"
python3 -I - "$HOME/.claude/settings.json" "$HERE" <<'PY'
import json, sys
p = sys.argv[1]; s = json.load(open(p))
allow = s.setdefault('permissions', {}).setdefault('allow', [])
if 'mcp__screen' not in allow:
    allow.append('mcp__screen')
# After each screen tool call the chat shows the capture's short name ([Image 1]) right under the call.
hook = {'type': 'command', 'command': f'python3 -I {sys.argv[2]}/hooks/show-capture.py'}
post = s.setdefault('hooks', {}).setdefault('PostToolUse', [])
post[:] = [g for g in post if g.get('matcher') != 'mcp__screen__.*']
post.append({'matcher': 'mcp__screen__.*', 'hooks': [hook]})
with open(p, 'w') as f: json.dump(s, f, indent=2); f.write('\n')
print('claude: mcp__screen tools allowed without a prompt; the chat shows [Image N] after each capture')
PY

# Codex
CFG="$HOME/.codex/config.toml"
if [ -f "$CFG" ]; then
	python3 -I - "$CFG" "$NODE" "$HERE/server/index.mjs" "$EXE" "$CAPS" <<'PY'
import re, sys
p, node, server, exe, caps = sys.argv[1:]
text = open(p).read()
# drop an earlier copy of our block, then append the current one
text = re.sub(r'\n?\[mcp_servers\.screen(\.[^\]]+)?\][^\[]*', '\n', text).rstrip() + '\n'
tools = ['take_screenshot', 'get_latest_screenshot', 'get_active_window', 'list_windows', 'start_recording', 'stop_recording']
block = f'\n[mcp_servers.screen]\ncommand = "{node}"\nargs = ["{server}"]\n\n[mcp_servers.screen.env]\nSCREEN_CAPTURE_EXE = "{exe}"\nSCREEN_CAPTURES_DIR = "{caps}"\n'
block += ''.join(f'\n[mcp_servers.screen.tools.{t}]\napproval_mode = "approve"\n' for t in tools)
open(p, 'w').write(text + block)
print('codex: screen added to', p)
PY
fi
echo "installed: new agent sessions have mcp__screen__take_screenshot and the rest"

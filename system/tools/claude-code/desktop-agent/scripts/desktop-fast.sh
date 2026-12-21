#!/bin/sh
# A fast desktop worker: Claude with only the desktop tools (no hooks, plugins, skills or other MCP servers), so it starts
# in about 0.5 s instead of 7 s. Usage: desktop-fast.sh "<task>" [more claude options]   MODEL=claude-haiku-5-5 for another model
HERE=$(cd "$(dirname "$0")/.." && pwd); TASK=$1; shift
[ -n "$DESKTOP_AGENT_EXE" ] || LAD=$(wslpath "$(cd /mnt/c && cmd.exe /c 'echo %LOCALAPPDATA%' 2>/dev/null | tr -d '\r')")
EXE=${DESKTOP_AGENT_EXE:-$LAD/AgentEditor/tools/desktop-agent/DesktopAgent.exe}; PICS=${DESKTOP_AGENT_PICTURES:-$(dirname "$(dirname "$(dirname "$EXE")")")/desktop-agent/pictures}
cd /tmp && exec claude -p "$TASK" --model "${MODEL:-claude-sonnet-5-5}" --allowedTools mcp__desktop --strict-mcp-config --setting-sources "" --disable-slash-commands --tools "" --effort low \
	--mcp-config "{\"mcpServers\":{\"desktop\":{\"type\":\"stdio\",\"command\":\"node\",\"args\":[\"$HERE/server/index.mjs\"],\"env\":{\"DESKTOP_AGENT_EXE\":\"$EXE\",\"DESKTOP_AGENT_PICTURES\":\"$PICS\"}}}}" \
	--system-prompt "You operate the user's Windows PC with the desktop tools. Do exactly the task, in as few calls as possible, then answer in a few words." "$@"

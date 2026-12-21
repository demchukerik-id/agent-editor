#!/usr/bin/env bash
# End to end: a headless Claude and a headless Codex each act in a test Notepad through the desktop tools.
# Waits for 30 s without user input, starts Notepad minimized without activation and shows it behind every window,
# pre-approves only "notepad" for the test, then removes the test Notepad, its approval and the notes again.
set -uo pipefail
LAD=/mnt/c/Users/demch/AppData/Local; E=$LAD/AgentEditor/tools/desktop-agent/DesktopAgent.exe; S=$LAD/AgentEditor/tools/screen/ScreenCapture.exe
OUT='C:\Users\demch\AppData\Local\Temp\kestrel-shots'; POL=$LAD/AgentEditor/desktop-agent/policy.json
for i in $(seq 120); do [ "$($E idle | tr -d '\r')" -gt 30000 ] && break; sleep 5; done
[ "$($E idle | tr -d '\r')" -gt 30000 ] || { echo "user stayed active; not testing"; exit 2; }
had=$( [ -f "$POL" ] && cat "$POL" || echo "" )
python3 -I -c "import json,sys,os;p=sys.argv[1];d=json.load(open(p)) if os.path.exists(p) else {};d['notepad']='always';json.dump(d,open(p,'w'))" "$POL"
PID=$($E spawn notepad.exe | tr -d '\r'); echo "spawn: $PID"; PID=${PID%% *}
sleep 1; W=$($E call '{"id":1,"method":"list_windows","params":{"app_name":"notepad"}}' | python3 -c "import sys,json;print(json.load(sys.stdin)['result']['windows'][0]['window_id'])")
echo "place: $($E place $W 1180 560 560 380 | tr -d '\r')"
cd /tmp/claude-1000
timeout 240 claude -p "Use the desktop MCP tools. Window $W is a test Notepad. 1) get_window_state on it (include_picture false). 2) act: type_text 'Hello from Claude' into the Document element, label 'Typing a greeting'. 3) create_annotation with that snapshot: a note on the Document element, step '1', text 'Claude typed this without your mouse'. Reply with one line: the act status and focus_changed." --allowedTools mcp__desktop --model claude-sonnet-5-5 < /dev/null 2>&1 | grep -v VOICE | tail -2
$S capture --target screen --out "$OUT\\e2e-claude.png" >/dev/null
timeout 300 codex exec --skip-git-repo-check "Use the desktop MCP tools. Window $W is a test Notepad. 1) clear_annotations. 2) get_window_state on it (include_picture false). 3) act: type_text ' and hello from Codex' into the Document element. Reply with one line: the act status, focus_changed and the Document value from the tree_diff." < /dev/null 2>&1 | grep -iv 'hook\|^\s*$\|tokens\|VOICE' | tail -3
$S capture --target screen --out "$OUT\\e2e-codex.png" >/dev/null
TXT=$($E call "{\"id\":1,\"method\":\"get_window_state\",\"params\":{\"window_id\":\"$W\",\"max_elements\":3}}" | python3 -c "import sys,json;print(json.load(sys.stdin)['result']['elements'].split(chr(10))[1].strip())")
case "$TXT" in *'value="Hello from Claude and hello from Codex"'*) echo "PASS e2e text exact";; *) echo "FAIL e2e text: $TXT";; esac
echo "text now: $($E call "{\"id\":1,\"method\":\"get_window_state\",\"params\":{\"window_id\":\"$W\",\"max_elements\":3}}" | python3 -c "import sys,json;print(json.load(sys.stdin)['result']['elements'].split(chr(10))[1].strip())")"
$E call '{"id":1,"method":"clear_annotations","params":{}}' >/dev/null
printf '%s\n' '{"id":1,"method":"clear_annotations","params":{}}' | $E client >/dev/null
taskkill.exe /PID $PID /F >/dev/null
if [ -n "$had" ]; then printf '%s' "$had" > "$POL"; else rm -f "$POL"; fi
echo cleaned

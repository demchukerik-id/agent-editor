#!/usr/bin/env bash
# Act round trip (M1) on the current build: test Notepad (minimized, not activated), test-only approval, 20 acts, cleanup. Waits for idle.
LAD=/mnt/c/Users/demch/AppData/Local; E=$LAD/AgentEditor/tools/desktop-agent/DesktopAgent.exe; POL=$LAD/AgentEditor/desktop-agent/policy.json
until [ "$($E idle | tr -d '\r')" -gt 30000 ]; do sleep 5; done
had=$( [ -f "$POL" ] && cat "$POL" ); python3 -I -c "import json,sys,os;p=sys.argv[1];d=json.load(open(p)) if os.path.exists(p) else {};d['notepad']='always';json.dump(d,open(p,'w'))" "$POL"
PID=$($E spawn notepad.exe | tr -d '\r'); PID=${PID%% *}; sleep 1
W=$($E call '{"id":1,"method":"list_windows","params":{"app_name":"notepad"}}' | python3 -c "import sys,json;print(json.load(sys.stdin)['result']['windows'][0]['window_id'])")
python3 -I "$(dirname "$0")/act_round_trip.py" "$E" "$W"
taskkill.exe /PID $PID /F >/dev/null; if [ -n "$had" ]; then printf '%s' "$had" > "$POL"; else rm -f "$POL"; fi

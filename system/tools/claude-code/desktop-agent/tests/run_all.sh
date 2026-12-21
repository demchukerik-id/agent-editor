#!/usr/bin/env bash
# Every live test in order on the current build: the safety regression, then both agents end to end.
# Offline checks: unit/. Measurements: bench/. Supervisor checks with SupProbe/SupTarget: probes/.
# Each test waits for 30 s without user input and cleans up what it created.
H=$(cd "$(dirname "$0")" && pwd); LAD=/mnt/c/Users/demch/AppData/Local; E=$LAD/AgentEditor/tools/desktop-agent/DesktopAgent.exe
echo "== regression"; python3 -I "$H/live/safety_regression.py" "$E" "$LAD"
echo "== agents end to end"; "$H/live/agents_end_to_end.sh"

#!/usr/bin/env bash
# A private test editor for the recorder: the "Agent Editor Test" install with a fresh profile, a fake home (so its
# agent-tabs can never attach a live tmux session), its own recordings folder, and the recorder loaded from this
# project as a development extension. The window is shown without focus at the bottom of the window stack, on screen
# (window capture fails on a window parked off-screen), so it never covers the user's work.
#   tests/throwaway.sh start | stop | hwnd | root
set -euo pipefail
HERE="$(dirname "$(readlink -f "$0")")"
cd /mnt/c
EXE='C:\Users\demch\AppData\Local\Temp\mica-rec-test\app\AgentEditor.exe'   # a staged build of the work tree (stage-mica)
WT_WSL=/mnt/c/Users/demch/AppData/Local/Temp/mica-rec-test
WT='C:\Users\demch\AppData\Local\Temp\mica-rec-test'
EXT="$(wslpath -w "$HERE/../extension")"
PORT=9411
ps() { powershell.exe -NoProfile -Command "$1" | tr -d '\r'; }
PIDS="Get-CimInstance Win32_Process -Filter \"Name='AgentEditor.exe'\" | Where-Object { \$_.CommandLine -like '*mica-rec-test*' -and \$_.CommandLine -notlike '*--type=*' }"
WINPS="$(wslpath -w "$HERE/win.ps1")"
win() { powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$WINPS" "$@" >/dev/null; }

case "${1:-}" in
  start)
    # the app is a copy of a staged build (fast loop: ~/agent-editor/build/stage-fast), made once:
    #   powershell.exe robocopy "$(wslpath -w ~/agent-editor/build/stage-fast)" "$WT\app" /MIR
    [ -f "$WT_WSL/app/AgentEditor.exe" ] || { echo "no test app: copy a staged build to $WT\app first (see this script)"; exit 1; }
    mkdir -p "$WT_WSL"/{data,ext,home,ws,rec}
    ps "\$env:USERPROFILE='$WT\\home'; \$env:AGENT_RECORD_DIR='$WT\\rec'; \$env:PATH=\"\$env:SystemRoot\\System32;\$env:PATH\";
        Start-Process '$EXE' -WindowStyle Minimized -ArgumentList '--user-data-dir=\"$WT\\data\"','--extensions-dir=\"$WT\\ext\"','--extensionDevelopmentPath=\"$EXT\"','--remote-debugging-port=$PORT','--disable-workspace-trust','\"$WT\\ws\"'"
    for i in $(seq 1 60); do
      h=$(ps "$PIDS | ForEach-Object { (Get-Process -Id \$_.ProcessId).MainWindowHandle } | Where-Object { \$_ -ne 0 } | Select-Object -First 1")
      [ -n "$h" ] && break; sleep 1
    done
    [ -n "$h" ] || { echo "no window after 60 s"; exit 1; }
    win place "$h"
    echo "$h" ;;
  hwnd) ps "$PIDS | ForEach-Object { (Get-Process -Id \$_.ProcessId).MainWindowHandle } | Where-Object { \$_ -ne 0 }" ;;
  root) echo "$WT_WSL/rec" ;;
  stop)
    for h in $("$HERE/throwaway.sh" hwnd); do win close "$h"; done
    for i in $(seq 1 15); do [ -z "$(ps "$PIDS | Select-Object -ExpandProperty ProcessId")" ] && exit 0; sleep 1; done
    ps "$PIDS | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force }" ;;
  *) echo "usage: $0 start|stop|hwnd|root"; exit 2 ;;
esac

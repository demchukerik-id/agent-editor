#!/bin/bash
# Throwaway Agent Editor for testing the Agents tab, per Doc Hudson's rule (2026-11-06): its own
# copy of the app (never the installed one), its own profile, agent-tabs disabled.
#   tests/throwaway.sh copy    copy the build's stage-source into %TEMP%\roster-throwaway\app (once)
#   tests/throwaway.sh start   fresh profile, launch with this extension, wait for the workbench
#   tests/throwaway.sh stop    kill it (only processes started from the throwaway copy)
#   tests/throwaway.sh delete  stop and remove the whole folder
set -u
WT='C:\Users\demch\AppData\Local\Temp\roster-throwaway'
LT=/mnt/c/Users/demch/AppData/Local/Temp/roster-throwaway
EXT='C:\Users\demch\OneDrive\Desktop\agent-editor\roster\extension'
D='C:\Users\demch\OneDrive\Desktop\agent-editor\roster\tests\drive.js'
stop() {
  (cd /mnt/c && powershell.exe -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { \$_.ExecutablePath -like '*roster-throwaway*' } | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force -ErrorAction SilentlyContinue }")
  sleep 2
}
case "${1:-}" in
  copy) (cd /mnt/c && cmd.exe /c "robocopy \\\\wsl.localhost\\Ubuntu-24.04\\home\\demch\\agent-editor-build\\stage-source $WT\\app /E /NFL /NDL /NJH /NP /R:1 /W:1" >/dev/null); ls "$LT/app/AgentEditor.exe" ;;
  start)
    stop
    rm -rf "$LT/data" "$LT/ext" "$LT/queue"; mkdir -p "$LT/data/User" "$LT/ext" "$LT/queue"
    cp -r /mnt/c/Users/demch/.agent-editor/extensions/lilinhuang.burgundy-cream-theme-1.1.1 "$LT/ext/"
    printf '{"workbench.colorTheme":"Burgundy Cream Light","agentTabs.queueDir":"%s","workbench.startupEditor":"none","window.restoreWindows":"none","security.workspace.trust.enabled":false}' 'C:\\Users\\demch\\AppData\\Local\\Temp\\roster-throwaway\\queue' > "$LT/data/User/settings.json"
    (cd "$LT/app" && ./AgentEditor.exe --user-data-dir "$WT\\data" --extensions-dir "$WT\\ext" --extensionDevelopmentPath="$EXT" --disable-extension=local.agent-tabs --remote-debugging-port=9333 --new-window "$WT\\queue" >/dev/null 2>&1 &)
    cd /mnt/c; for i in 1 2 3 4; do cmd.exe /c node "$D" 9333 wait >/dev/null 2>&1 && { echo up; exit 0; }; done; echo "did not start"; exit 1 ;;
  stop) stop ;;
  delete) stop; rm -rf "$LT" && echo deleted ;;
  *) sed -n 2,8p "$0" ;;
esac

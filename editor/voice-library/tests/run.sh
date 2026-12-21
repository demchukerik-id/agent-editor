#!/usr/bin/env bash
# run.sh [--purge]: the gesture checks, start to end: a throwaway editor (off screen) on a copy of
# voices.json, the Voice Library opened, gestures.js, the editor closed. --purge also deletes the
# private app copy the throwaway runs from (560 MB in %TEMP%, copied on the first run).
T=$(cd "$(dirname "$0")" && pwd)
CFG=/tmp/vl-test-cfg
rm -rf "$CFG"; mkdir -p "$CFG"
cp ~/.config/agent-voice/voices.json "$CFG/"; cp ~/.config/agent-voice/voice-library-order.json "$CFG/" 2>/dev/null
ps() { (cd /mnt/c && powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$T/$1")" "${@:2}"); }
ps launch.ps1 -Cfg "$CFG/voices.json"
"$T/d.sh" wait
# The extensions need a moment after the window is up, longer on the first run from a new app copy:
# ask for the page until it is there (a command sent too early finds no such command and does nothing).
for try in 1 2 3 4; do
  sleep 8; "$T/d.sh" cmd "Voice Library: Open"; sleep 6
  "$T/d.sh" webview "d => d.querySelectorAll('#grid .card').length" | grep -q '^[0-9]' && break
done
(cd /mnt/c && timeout 160 node.exe "$(wslpath -w "$T/gestures.js")" 9398); code=$?
[[ $1 == --purge ]] && ps kill.ps1 -Purge || ps kill.ps1
rm -rf "$CFG"
exit $code

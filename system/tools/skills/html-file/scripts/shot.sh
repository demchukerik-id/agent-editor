#!/usr/bin/env bash
# Screenshot a local HTML file with Windows Chrome, fully hidden.
# Usage: shot.sh <file.html> [width] [height]   -> prints the PNG path
# Own throwaway profile + hidden window: never opens a visible window and never
# touches Erik's running Chrome. Do NOT call chrome.exe directly.
set -euo pipefail
src=$(realpath "$1"); w=${2:-1000}; h=${3:-900}
T=$(wslpath "$(cd /mnt/c && cmd.exe /c 'echo %TEMP%' 2>/dev/null | tr -d '\r')")  # Windows %TEMP%, any user name
rm -f "$T/chart-shot.png"; cp "$src" "$T/chart-shot.html"
cd /mnt/c
powershell.exe -NoProfile -WindowStyle Hidden -Command "\$d = Join-Path \$env:TEMP 'chart-shot-profile'; \$u = 'file:///' + ((Join-Path \$env:TEMP 'chart-shot.html') -replace '\\\\','/'); Start-Process -FilePath 'C:\Program Files\Google\Chrome\Application\chrome.exe' -WindowStyle Hidden -Wait -ArgumentList @('--headless=new','--disable-gpu','--hide-scrollbars','--no-first-run',('--user-data-dir=' + \$d),'--window-size=$w,$h','--virtual-time-budget=4000',('--screenshot=' + (Join-Path \$env:TEMP 'chart-shot.png')),\$u)" >/dev/null 2>&1
rm -f "$T/chart-shot.html"
[ -f "$T/chart-shot.png" ] || { echo "shot failed" >&2; exit 1; }
echo "$T/chart-shot.png"

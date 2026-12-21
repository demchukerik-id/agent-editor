#!/usr/bin/env bash
# screenshot_html.sh PAGE.html OUT.png [WIDTHxHEIGHT]
# Renders a local HTML page with Windows Chrome headless and writes a PNG you can Read.
set -euo pipefail
[ $# -ge 2 ] || { echo 'usage: screenshot_html.sh PAGE.html OUT.png [WIDTHxHEIGHT]' >&2; exit 2; }
page=$(readlink -f "$1") out=$2 size=${3:-800x700}
chrome="/mnt/c/Program Files/Google/Chrome/Application/chrome.exe"
[ -x "$chrome" ] || { echo "Chrome not found at $chrome" >&2; exit 1; }
# Windows Chrome writes only to a Windows path: render into the user's Temp, then move it.
wtemp=$(cd /mnt/c && cmd.exe /c 'echo %TEMP%' 2>/dev/null | tr -d '\r')
tmp="$(wslpath "$wtemp")/project-run-shot.png"
rm -f "$tmp"
(cd /mnt/c && timeout 60 "$chrome" --headless=new --disable-gpu --hide-scrollbars \
  --user-data-dir="$wtemp\\project-run-chrome" --screenshot="$(wslpath -w "$tmp")" \
  --window-size="${size/x/,}" "$(wslpath -w "$page")" >/dev/null 2>&1) || true
[ -s "$tmp" ] || { echo "no screenshot written" >&2; exit 1; }
mkdir -p "$(dirname "$out")"
mv "$tmp" "$out"
echo "$out"

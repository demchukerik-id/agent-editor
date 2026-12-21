#!/usr/bin/env bash
# open_review.sh <page.html> - open a review page in the user's default browser and say so.
# WSL: hands the Windows path to cmd.exe start. Linux: xdg-open. macOS: open.
set -euo pipefail
page="${1:?usage: open_review.sh <page.html>}"
[[ -f "$page" ]] || { echo "no such file: $page" >&2; exit 2; }
[[ "$page" == *.htm || "$page" == *.html ]] || { echo "not an HTML file: $page" >&2; exit 2; }
page="$(cd "$(dirname "$page")" && pwd)/$(basename "$page")"
if command -v cmd.exe >/dev/null 2>&1 && command -v wslpath >/dev/null 2>&1; then
  cmd.exe /c start "" "$(wslpath -w "$page")" 2>/dev/null </dev/null
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "$page" >/dev/null 2>&1 &
elif command -v open >/dev/null 2>&1; then
  open "$page"
else
  echo "no way to open a browser here; give the user the path: $page" >&2; exit 3
fi
echo "opened $page"

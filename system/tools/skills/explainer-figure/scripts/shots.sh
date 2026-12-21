#!/usr/bin/env bash
# Screenshot a built figure at several states with headless Windows Chrome.
#   shots.sh OUT.html [query ...]        e.g. shots.sh fig.html "" "labels=1" "t=3" "t=3&labels=1" "yaw=200&pitch=40"
# Writes <WORK>/shot-NN.png (path printed) and, if ffmpeg exists, a contact sheet sheet.png.
# Each state must come from a URL param (params() in the figure). Never rely on ?press= with a long
# virtual-time budget: an animation that never stops makes headless Chrome hang and dump nothing.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; . "$here/winenv.sh"
src="$1"; shift; [ $# -eq 0 ] && set -- "" "labels=1"
cp "$src" "$WORK/fig.html"
W=${W:-900}; H=${H:-1150}; n=0; list=()
for q in "$@"; do n=$((n+1)); o=$(printf 'shot-%02d.png' $n)
  timeout 45 "$CHROME_WSL" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
    --user-data-dir="$WORK_WIN\\prof$n" --window-size=$W,$H --virtual-time-budget=4000 \
    --screenshot="$WORK_WIN\\$o" "file:///${WORK_WIN//\\//}/fig.html?free=1&$q" >/dev/null 2>&1 || echo "timeout on '$q'"
  ef_cleanup; list+=("$WORK/$o"); echo "$WORK/$o  <- ?$q"
done
if command -v ffmpeg >/dev/null && [ ${#list[@]} -gt 1 ]; then
  args=(); for f in "${list[@]}"; do args+=(-i "$f"); done
  cols=$(( ${#list[@]} < 4 ? ${#list[@]} : 4 ))
  ffmpeg -loglevel error -y "${args[@]}" -filter_complex "$(for i in "${!list[@]}"; do printf '[%d]scale=450:-1[s%d];' $i $i; done)$(for i in "${!list[@]}"; do printf '[s%d]' $i; done)xstack=inputs=${#list[@]}:grid=${cols}x$(( (${#list[@]}+cols-1)/cols )):fill=white" "$WORK/sheet.png" 2>/dev/null \
    && echo "$WORK/sheet.png" || true
fi

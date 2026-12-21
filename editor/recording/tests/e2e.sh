#!/usr/bin/env bash
# End-to-end checks against the private test editor (tests/throwaway.sh start first). Real ffmpeg, real clicks over
# CDP, real WSL pipeline. Touches only the test editor's own recordings folder. Prints PASS/FAIL per check.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
W=/mnt/c/Users/demch/AppData/Local/Temp/mica-rec-test
export REC_ROOT="$W/rec"
cp "$HERE"/cdp/*.mjs "$W"/ 2>/dev/null
fails=0
ok() { echo "PASS $1"; }
no() { echo "FAIL $1"; fails=$((fails + 1)); }
st() { python3 -c "import json;s=json.load(open('$REC_ROOT/control/state.json'));print(s.get('$1') or '')" 2>/dev/null; }
note_ready() { for _ in $(seq 1 60); do [ -f "$REC_ROOT/${1:0:4}-${1:4:2}/$1/note.md" ] && return 0; sleep 2; done; return 1; }

# 1 agent start/stop through the queue, then the note made by the editor's own WSL call
before=$(st last)
rec start --reason "e2e agent check" --max 2 >/dev/null && sleep 4
[ "$(st state)" = recording ] && ok "agent start -> recording (by $(st by))" || no "agent start (state $(st state))"
rec stop >/dev/null; sleep 4
id=$(st last)
[ "$id" != "$before" ] && [ "$(st state)" = idle ] && [ -f "$REC_ROOT/${id:0:4}-${id:4:2}/$id/video.mp4" ] && ok "agent stop -> video.mp4 ($id)" || no "agent stop"
note_ready "$id" && ok "note made automatically by the editor's WSL call" || no "no note for $id in 120 s"

# 2 the title-bar button with real mouse clicks
(cd "$W" && node.exe click.mjs 9411 >/dev/null); sleep 4
[ "$(st state)" = recording ] && [ "$(st by)" = user ] && ok "button click 1 -> user recording" || no "button click 1 (state $(st state))"
cid=$(st id)
(cd "$W" && node.exe click.mjs 9411 >/dev/null); sleep 5
[ "$(st state)" = idle ] && [ -n "$cid" ] && [ "$(st last)" = "$cid" ] && ok "button click 2 -> saved $cid" || no "button click 2 (state $(st state), last $(st last), expected $cid)"

# 3 idle cost: nothing running between recordings
n=$(cd /mnt/c && powershell.exe -NoProfile -Command "(Get-CimInstance Win32_Process -Filter \"Name='ffmpeg.exe'\" | Measure-Object).Count" | tr -d '\r')
[ "$n" = 0 ] && ok "no ffmpeg while idle" || no "$n ffmpeg running while idle"

echo "$fails failed"
exit $fails

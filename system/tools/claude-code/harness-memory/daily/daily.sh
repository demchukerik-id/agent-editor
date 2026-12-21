#!/bin/bash
# Daily harness-memory gap check, 2026-11-29 to 2026-12-05 (cron, 09:00). Local to this PC, not part of the app.
# Opens one agent only when harness files changed in the last 24 h without a record (and always on the last day,
# for the week report), and only after Windows has had no keyboard or mouse input for 3 minutes.
D="$(dirname "$(readlink -f "$0")")"
SIM="$HOME/.claude/skills/harness-memory/scripts/sim.py"
LAST=2026-12-05
today=$(date +%F)
[[ "$today" > "$LAST" ]] && exit 0
gaps=$(python3 -I "$SIM" gaps --hours 24 2>"$D/.gaps.err")
n=$(printf '%s\n' "$gaps" | grep -c .)
echo "$today $(date +%H:%M) $(cat "$D/.gaps.err")" >> "$D/daily.log"
[ "$n" -eq 0 ] && [ "$today" != "$LAST" ] && exit 0
if [ -z "$DRY" ]; then
  for _ in $(seq 300); do  # up to 10 h
    s=$(powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$D/idle.ps1")" 2>/dev/null | tr -dc 0-9)
    [ "${s:-0}" -ge 180 ] && break
    sleep 120
  done
fi
brief="$D/brief-$today.md"
{ cat "$D/brief.md"; echo; echo "## Today ($today)"; echo; [ "$today" = "$LAST" ] && echo "This is the LAST day: also do the week report (step 6)."; echo
  echo "Harness files changed in the last 24 h with no record ($n):"; echo; printf '%s\n' "$gaps" | sed 's/^/- /'; echo
  echo "Log so far:"; echo; sed 's/^/    /' "$D/daily.log"; } > "$brief"
if [ -n "$DRY" ]; then echo "DRY: would spawn with $brief"; else agent-spawn claude "$D" --context-file "$brief"; fi

#!/usr/bin/env bash
# chatgpt-plugins-supervise.sh
#
# Keeps the ChatGPT plugin disable batch (chatgpt-plugins-batch.py --run) going until it
# reports that only keep-list plugins are left. Checks once a minute:
#   - batch running            -> nothing to do
#   - batch finished the job   -> Slack DM "done" with the counts, stop
#   - batch stopped early      -> start it again (a run picks up where the last one ended,
#                                 because disabled plugins drop out of the Enabled list)
# Three restarts in a row that disable nothing (signed out, page down, PC was asleep) send one
# Slack DM through bridge-alert and the checks slow to every 15 minutes until a run works again.
#
# While it runs, a hidden Windows helper keeps the PC from going to sleep (SetThreadExecutionState).
# The helper (%LOCALAPPDATA%\\Temp\\jev-keepawake.ps1) stops by itself when this script ends (it watches a flag file).
#
# Start:  nohup ~/agent-editor/tools/skills/jev-suite/jev-engine/scripts/chatgpt-plugins-supervise.sh > ~/jev-runs/chatgpt-plugins/supervise.out 2>&1 &
# Stop:   kill $(pgrep -f "[c]hatgpt-plugins-supervise"); then stop the batch the same way ("[c]hatgpt-plugins-batch").
set -u
DIR=~/jev-runs/chatgpt-plugins
BATCH=~/agent-editor/tools/skills/jev-suite/jev-engine/scripts/chatgpt-plugins-batch.py
FLAG_WIN='C:\Users\Erik Demchuk\AppData\Local\Temp\jev-keepawake.flag'
FLAG="/mnt/c/Users/Erik Demchuk/AppData/Local/Temp/jev-keepawake.flag"
say() { printf '%s %s\n' "$(date '+%F %T')" "$*"; }

# --- keep the PC awake while supervising ---------------------------------------------------
touch "$FLAG"
trap 'rm -f "$FLAG"; say "supervisor stopped"' EXIT
powershell.exe -NoProfile -Command "Start-Process -WindowStyle Hidden powershell.exe -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','C:\\Users\\Erik Demchuk\\AppData\\Local\\Temp\\jev-keepawake.ps1'" </dev/null >/dev/null 2>&1
say "supervisor started, keep-awake helper on"

latest_out() { ls -t "$DIR"/batch-*.out 2>/dev/null | head -1; }
oks() { grep -c ': OK$' "$1" 2>/dev/null || true; }
total_ok() { cat "$DIR"/2026-*/results.tsv 2>/dev/null | awk -F'\t' '$NF=="OK"' | wc -l; }

dry=0; wait=60
while true; do
  if pgrep -f "[c]hatgpt-plugins-batch" >/dev/null; then sleep "$wait"; continue; fi
  out=$(latest_out)
  if [ -n "$out" ] && grep -q "only keep-list plugins" "$out"; then
    skipped=$(cut -f1 "$DIR/refused.txt" 2>/dev/null | sort -u | tr '\n' ',' | sed 's/,$//; s/,/, /g')
    say "batch finished: $(total_ok) disabled in total"
    bridge-alert --plain --key chatgpt-plugins-done --source chatgpt-plugins \
      ":white_check_mark: *ChatGPT plugins cleanup done* · Jev disabled $(total_ok) plugins. Only the keep list is enabled now. OpenAI blocked: ${skipped:-none}" || true
    exit 0
  fi
  # stopped early: did the last run disable anything?
  if [ -n "$out" ] && [ "$(oks "$out")" -eq 0 ]; then dry=$((dry + 1)); else dry=0; fi
  if [ "$dry" -ge 3 ]; then
    say "3 restarts in a row disabled nothing, alerting and slowing down"
    bridge-alert --plain --key chatgpt-plugins-stuck --cooldown 120 --source chatgpt-plugins \
      ":warning: *ChatGPT plugins cleanup* · Jev restarted 3 times and disabled nothing. Check that ops@ is still signed in to admin.openai.com in the erik@ bridge window. Last log: $out" || true
    wait=900
  else
    wait=60
  fi
  new="$DIR/batch-$(date +%H%M%S).out"
  say "batch not running, starting it again -> $new"
  ( cd "$DIR" && nohup python3 -u "$BATCH" --run > "$new" 2>&1 & )
  sleep "$wait"
done

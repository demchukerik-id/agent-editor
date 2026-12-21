#!/usr/bin/env bash
# Puts agent-reaper back on cron (every 5 min) in its own block, with a lock. Safe to run twice.
set -euo pipefail
mkdir -p "$HOME/.local/state/agent-reaper"
{
  crontab -l 2>/dev/null | sed '/# agent-reaper begin/,/# agent-reaper end/d'
  echo '# agent-reaper begin (closes agents whose editor tab is closed; was in the pc-link block until 2026-11-06)'
  echo '*/5 * * * * PATH=/usr/local/bin:/usr/bin:/bin:/mnt/c/Windows/System32:/mnt/c/Windows/System32/WindowsPowerShell/v1.0 flock -n $HOME/.local/state/agent-reaper/cron.lock $HOME/agent-editor/tools/bridge/scripts/agent-reaper >> $HOME/.local/state/agent-reaper/run.log 2>&1'
  echo '# agent-reaper end'
} | crontab -
crontab -l

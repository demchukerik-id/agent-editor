#!/usr/bin/env bash
# pane-title-sync.sh — keep tmux pane_title in sync with the @name user-option.
#
# The browser-claude-bridge popup writes @name on each pane when the operator
# renames it. The pane's visible title (rendered in the tmux status bar and
# inside Claude Code's prompt) is `pane_title`, which is set by whatever
# process runs inside the pane — Claude Code overrides it each turn.
#
# This watcher closes the loop: every 2 s it reads every pane's @name and,
# if pane_title doesn't match, force-sets pane_title via `tmux select-pane -T`.
# Result: the popup rename appears in the terminal within ~2 s.
#
# Run once per machine, backgrounded. Idempotent — safe to start twice.

set -u

INTERVAL="${PANE_TITLE_SYNC_INTERVAL:-1}"

trap 'echo "[pane-title-sync] exiting"; exit 0' INT TERM

echo "[pane-title-sync] started (interval=${INTERVAL}s)"

while :; do
  # Read all panes in one tmux call. Format: <pane_id>|<title>|<@name>
  # @name is empty when unset — we leave such panes alone.
  #
  # Strategy: always force the title to start with "<pane_id> ".
  # • If Claude Code wrote a task title (`⠂ doing thing`), we prepend
  #   `%N ` so the IDE / status bar reads "%6 ⠂ doing thing". This keeps
  #   Claude Code's spinner+task visible while making pane_id permanent.
  # • If the title is empty OR equals bare @name, set to "%N <@name>".
  # • If already prefixed, leave it.
  while IFS='|' read -r pane_id pane_title at_name; do
    [ -z "$at_name" ] && continue
    prefix="$pane_id "
    case "$pane_title" in
      "$prefix"*) continue ;;
    esac
    if [ -z "$pane_title" ] || [ "$pane_title" = "$at_name" ]; then
      target="$prefix$at_name"
    else
      target="$prefix$pane_title"
    fi
    tmux select-pane -t "$pane_id" -T "$target" 2>/dev/null && \
      echo "[pane-title-sync] $pane_id: '$pane_title' -> '$target'"
  done < <(tmux list-panes -a -F '#{pane_id}|#{pane_title}|#{@name}' 2>/dev/null)
  sleep "$INTERVAL"
done

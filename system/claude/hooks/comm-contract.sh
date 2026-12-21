#!/usr/bin/env bash
# Hook stdin is JSON with the submitted prompt. A prompt injected by the
# browser bridge or tmux-bridge is NOT the operator typing here, and must not
# refresh this pane's heartbeat: otherwise every bridge delivery makes its
# target look like the last-prompted pane and the next panel announcement
# follows it (2026-09-12).
HOOK_INPUT=$(cat 2>/dev/null)
INJECTED=0
if printf '%s' "$HOOK_INPUT" | python3 -c '
import sys, json, re
try:
    p = json.load(sys.stdin).get("prompt", "")
except Exception:
    p = ""
# tmux-bridge heads a message with "[" and the sender mascot (Private Use Area-B) or a robot icon (2026-11-28)
sys.exit(0 if re.match(r"^\s*\[(browser-bridge\b|tmux-bridge\b|[\U0001F916\U00100000-\U0010FFFD])", p) else 1)
' 2>/dev/null; then INJECTED=1; fi

# Tell the bridge this pane just took a user prompt (feeds "last active agent"
# routing for browser-panel announcements). Never blocks or fails the turn.
#
# Done inline rather than by calling bb-heartbeat in the background. That path
# was broken two ways: a bare `&` let the hook shell exit and kill the child
# before its curl finished, and wrapping it in setsid detached the process from
# the tmux process tree, which is exactly what bb-heartbeat walks to work out
# which pane it belongs to. Resolving the pane here keeps the correct ancestry,
# and a localhost POST is fast enough to run synchronously.
{
  TOKEN_FILE="$HOME/.config/claude-web-bridge/token"
  if [ "$INJECTED" = 0 ] && [ -r "$TOKEN_FILE" ]; then
    pane_id=""
    declare -A _PANE_OF
    while read -r _pid _pane; do
      [ -n "$_pid" ] && _PANE_OF["$_pid"]="$_pane"
    done < <(tmux list-panes -a -F '#{pane_pid} #{pane_id}' 2>/dev/null)
    _p=$$
    for _ in $(seq 1 12); do
      [ -n "${_PANE_OF[$_p]:-}" ] && { pane_id="${_PANE_OF[$_p]}"; break; }
      _pp=$(awk '{print $4}' "/proc/$_p/stat" 2>/dev/null)
      [ -n "${_pp:-}" ] && [ "$_pp" != "0" ] && [ "$_pp" != "$_p" ] || break
      _p=$_pp
    done
    [ -n "$pane_id" ] && curl -s -m 2 -X POST \
      -H "Authorization: Bearer $(cat "$TOKEN_FILE")" \
      -H "Content-Type: application/json" \
      -d "{\"pane_id\":\"$pane_id\"}" \
      "http://127.0.0.1:7777/tmux-pane/heartbeat" >/dev/null 2>&1
  fi
} >/dev/null 2>&1 || true
exit 0

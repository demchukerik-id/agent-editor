#!/usr/bin/env bash
# bridge-call.sh — fire an action at a browser agent and block until done.
#
# Usage:
#   bridge-call.sh <send-body.json>
#
# Reads the bearer token from ~/.config/claude-web-bridge/token by default.
# Long-polls the /reply endpoint in 60 s windows until the agent finishes —
# no caller-side timeout to manage.
#
# Env:
#   BRIDGE_URL       default http://127.0.0.1:7777
#   BRIDGE_TOKEN     default $(cat ~/.config/claude-web-bridge/token)
#   POLL_WINDOW_S    default 60
#   HARD_LIMIT_S     default 3600
set -euo pipefail
URL=${BRIDGE_URL:-http://127.0.0.1:7777}
TOK=${BRIDGE_TOKEN:-$(cat "${XDG_CONFIG_HOME:-$HOME/.config}/claude-web-bridge/token")}
WIN=${POLL_WINDOW_S:-60}
HARD=${HARD_LIMIT_S:-3600}

[[ $# -eq 1 ]] || { echo "usage: bridge-call.sh <send-body.json>" >&2; exit 2; }
BODY=$1
[[ -r $BODY ]] || { echo "cannot read $BODY" >&2; exit 2; }

RESP=$(curl -sS -H "Authorization: Bearer $TOK" \
            -H "Content-Type: application/json" \
            --data "@$BODY" \
            "$URL/send")
ID=$(echo "$RESP" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
echo ">> sent id=$ID" >&2

START=$(date +%s)
while true; do
  R=$(curl -sS --max-time $((WIN + 10)) \
       -H "Authorization: Bearer $TOK" \
       "$URL/reply?id=$ID&wait=$WIN" || true)
  if echo "$R" | grep -q '"text"'; then
    echo "$R"
    exit 0
  fi
  ELAPSED=$(( $(date +%s) - START ))
  if (( ELAPSED >= HARD )); then
    echo "{\"error\":\"hard_limit_${HARD}s_exceeded\",\"id\":\"$ID\"}" >&2
    exit 124
  fi
  echo ">> ${ELAPSED}s elapsed, still waiting…" >&2
done

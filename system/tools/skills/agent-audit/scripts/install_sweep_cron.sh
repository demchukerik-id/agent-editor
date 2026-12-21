#!/bin/bash
# Add (or with --remove, take out) the agent-audit cron lines: the daily full sweep and the 5-minute quick refresh. Safe to run twice.
LINE='0 19 * * * PATH=$HOME/.local/bin:$HOME/.smux/bin:/usr/local/bin:/usr/bin:/bin flock -n $HOME/.cache/agent-audit/cron.lock nice -n19 timeout 1800 agent-audit --sweep --mb 1 >/dev/null 2>&1 # agent-audit sweep'
LINE2='*/5 * * * * PATH=$HOME/.local/bin:$HOME/.smux/bin:/usr/local/bin:/usr/bin:/bin nice -n19 timeout 240 agent-audit --refresh >/dev/null 2>&1 # agent-audit sweep'
mkdir -p "$HOME/.cache/agent-audit"
OLD=$(crontab -l 2>/dev/null | grep -v '# agent-audit sweep$')
if [ "$1" = "--remove" ]; then printf '%s\n' "$OLD" | sed '/^$/d' | crontab -; echo "agent-audit sweep removed"; exit 0; fi
printf '%s\n%s\n%s\n' "$OLD" "$LINE" "$LINE2" | sed '/^$/d' | crontab - && crontab -l | grep 'agent-audit sweep$' && echo "agent-audit installed: full sweep daily at 19:00, quick refresh every 5 min"

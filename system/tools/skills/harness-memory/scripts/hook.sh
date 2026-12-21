#!/bin/sh
# PreToolUse hook (Claude Code and Codex): remind an agent of the harness memory
# the first time its session changes the harness. Never blocks a tool call; always exits 0.
# 'hook.sh stop' (Stop hook): once, names harness files the session changed without a record.
if [ "$1" = stop ]; then
  # Stop hook: only when some session wrote a harness file since its last check.
  # or a session recorded an attempt that still waits for its observed result.
  st="${XDG_STATE_HOME:-$HOME/.local/state}/harness-memory"
  set -- "$st/touched"/* "$st/pending"/*
  for f do [ -e "$f" ] && break; f=; done
  [ -n "$f" ] || { cat >/dev/null; exit 0; }
  python3 -I "$(dirname "$(readlink -f "$0")")/sim.py" stop 2>/dev/null
  exit 0
fi
in=$(cat)
if [ -z "$HARNESS_MEMORY_ROOTS" ]; then
  # Fast path without starting python: the tool call names no harness path.
  case "$in" in
    *agent-editor/tools/skills*|*.claude/skills*|*.agents/skills*|*.claude/hooks*|*.claude/scripts*|*global-rules.md*|*CLAUDE.md*|*AGENTS.md*|*settings.json*|*hooks.json*|*config.toml*) ;;
    *)
      # Roots derived from the hook settings and plugins, cached until one of those files changes.
      c="${XDG_STATE_HOME:-$HOME/.local/state}/harness-memory/roots.txt"
      if [ ! -f "$c" ] || [ "$HOME/.claude/settings.json" -nt "$c" ] || [ "$HOME/.codex/hooks.json" -nt "$c" ] \
         || [ "$HOME/.claude/plugins/installed_plugins.json" -nt "$c" ]; then
        python3 -I "$(dirname "$(readlink -f "$0")")/sim.py" roots --refresh >/dev/null 2>&1
      fi
      hit=
      if [ -f "$c" ]; then
        while IFS= read -r r; do
          [ -n "$r" ] && case "$in" in *"$r"*) hit=1; break ;; esac
        done < "$c"
      fi
      [ -n "$hit" ] || exit 0 ;;
  esac
fi
printf '%s' "$in" | python3 -I "$(dirname "$(readlink -f "$0")")/sim.py" hook 2>/dev/null
exit 0

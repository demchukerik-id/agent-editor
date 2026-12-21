#!/usr/bin/env bash
# new-window-agent.sh claude|codex [account] [chat id] [chat folder]: run by new-window.ps1 (from the folder the
# window opened in). Makes the agent's tmux session with agent-spawn, then shows it in this window once its pin
# strip is up and Claude Code's logo is gone (as agent-spawn waits before it opens a tab), so the first frame has
# our mascot only.
#   account      default (the tool's own login), an id made by picker-account.sh, or "new" for one more account:
#                the tool then opens on its sign-in
#   chat id      resume that past chat instead of starting a new one, in the folder it ran in
here="$(cd "$(dirname "$0")" && pwd)"
tool="$1"; account="${2:-default}"; chat="${3:-}"; dir="${4:-}"
[ -d "$dir" ] || dir="$PWD"
args=()
if [ "$account" = new ]; then account="$("$here/picker-account.sh" "$tool" new)" || { echo "could not make the account"; sleep 5; exit 1; }
elif [ "$account" != default ]; then "$here/picker-account.sh" "$tool" link "$account" >/dev/null || account=default; fi
[ "$account" = default ] || args+=(--account "$account")
[ -z "$chat" ] || args+=(--resume "$chat")
s=$(agent-spawn "$tool" "$dir" --no-tab --no-kickoff "${args[@]}" 2>/dev/null | sed -n 's/.*tmux session: \([^ ]*\).*/\1/p')
[ -n "$s" ] || { echo "could not start $tool"; sleep 5; exit 1; }
p=$(tmux list-panes -t "=$s" -F '#{pane_id} #{@pinned-buddy-for}' | awk 'NF==1{print $1; exit}')   # the chat, not its strip
ok=0 told=0  # as agent-spawn's pin_ready: strip up, the agent's own mode line, no logo or banner, two checks in a row
for _ in $(seq 40); do
  screen=$(tmux capture-pane -p -t "$p")
  # The strip is up, so the chat's pin is saved: the tab names are written now, so the tab reads the agent's name
  # from its first frame.
  if [ $told = 0 ] && [ "$(tmux list-panes -t "=$s" | wc -l)" -ge 2 ]; then
    told=1
    if [ -n "$chat" ]; then   # a resumed chat opens on its conversation: its facts go in the box beside the pin
      note="$(python3 "$here/agent-start-note.py" "$tool" "$account" "$dir" 2>/dev/null)"
      [ -z "$note" ] || pinned-buddy-note --pane "$p" --id start --status resumed "$note" >/dev/null 2>&1
    fi
    agent-files names >/dev/null 2>&1; named=$(date +%s%N)
  fi
  if [ "$(tmux list-panes -t "=$s" | wc -l)" -ge 2 ] && grep -qE 'mode on|permissions on|accept edits on' <<<"$screen" \
     && ! grep -qE '▛███▜|OpenAI Codex|Update available' <<<"$screen"; then ok=$((ok + 1)); [ $ok -ge 2 ] && break; else ok=0; fi
  sleep 0.2
done
# a chat that was still starting can be missed: a few more runs while its tab shows (as agent-spawn does)
( for d in 0 1 1 2 4 8; do sleep "$d"; agent-files names >/dev/null 2>&1; done ) </dev/null >/dev/null 2>&1 &
# A new chat: its start card, which the editor draws at the top of the chat while the chat is still empty. Written
# now, when the chat is ready, with what its first rows hold.
[ -n "$chat" ] || python3 "$here/agent-start-note.py" --card "$tool" "$account" "$dir" "$s" "$p" >/dev/null 2>&1
# the editor picks the names up about half a second after they are written: attach after that, so the tab goes from
# "new" straight to the agent's name and never shows the session's name
[ -z "${named:-}" ] || { left=$(( 800 - ($(date +%s%N) - named) / 1000000 )); [ $left -le 0 ] || sleep "0.$(printf %03d $left)"; }
exec tmux attach -t "=$s"

#!/usr/bin/env bash
# Fresh test chats zz-keys-cl (Claude) and zz-keys-cx (Codex).   sessions.sh start <empty work folder> | stop
for s in zz-keys-cl zz-keys-cx; do tmux kill-session -t "=$s" 2>/dev/null; done
[ "$1" = start ] || exit 0
tmux new-session -d -s zz-keys-cl -x 110 -y 40 -c "$2" "env -u TMUX_PANE claude --setting-sources project --model haiku"
tmux new-session -d -s zz-keys-cx -x 110 -y 40 -c "$2" codex
for _ in $(seq 75); do tmux capture-pane -p -t =zz-keys-cx: | grep -q 'Hooks need' && { tmux send-keys -t =zz-keys-cx: 3; break; }; sleep .2; done   # continue without trusting hooks

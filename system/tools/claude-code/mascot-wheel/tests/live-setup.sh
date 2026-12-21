#!/usr/bin/env bash
# A test agent for the throwaway editor: tmux session zz-tabtest-1 (the throwaway's fake Agent Files index names it
# "Testbird"), pinned with a test-only session id so its strip shows, then opened as an agent tab through the
# throwaway's agent-tabs queue.   live-setup.sh up | down
# Touches only what it creates: the zz-tabtest-1 session and the pin file named by $ID.
set -euo pipefail
ID=mwtest-0000-0000-0000-wheel000001
WT=$(cmd.exe /c 'echo %TEMP%' 2>/dev/null | tr -d '\r')\\ae-canvas-test; W=$(wslpath -u "$WT")
PIN=$HOME/.local/state/pinned-buddy/$ID.json
case "${1:-up}" in
  up)
    tmux has-session -t =zz-tabtest-1 2>/dev/null || tmux new-session -d -s zz-tabtest-1 -x 160 -y 40
    P=$(tmux list-panes -t =zz-tabtest-1 -F '#{pane_id}' | head -1)
    # agent-files is left off PATH: the test agent must not enter the real Agent Files index
    env PATH="$HOME/.bun/bin:/usr/bin:/bin" CODEX_THREAD_ID=$ID "$HOME/.local/bin/pinned-buddy-pin" --pane "$P" --name Testbird --version v1.0 \
      --subline "a test agent for the mascot wheel" --color plum --mascot enoki
    echo '{"session":"zz-tabtest-1"}' > "$W/fast-queue/zz-tabtest-1.json"
    echo "test agent up: pane $P, pin $PIN" ;;
  down)
    tmux kill-session -t =zz-tabtest-1 2>/dev/null || true
    rm -f "$PIN" "$W/fast-queue/zz-tabtest-1.json"
    echo "test agent down" ;;
esac

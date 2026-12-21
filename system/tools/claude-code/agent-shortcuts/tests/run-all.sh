#!/usr/bin/env bash
# Patch, build, gates, then the key tests and the clipboard tests, one after the other. One run at a time.
#   run-all.sh <source-build folder> [--promote]     needs tmux sessions zz-keys-cl (claude) and zz-keys-cx (codex)
HERE=$(cd "$(dirname "$0")" && pwd); SB=${1:?source-build folder}
exec 9> /tmp/agent-keys-tests.lock; flock -n 9 || { echo "another run is active"; exit 4; }
"$HERE/../source/mkpatch.sh" "$SB"
[ "$2" = --promote ] || export FAST_NO_PROMOTE=1
LOG=$(mktemp); trap 'rm -f "$LOG"' EXIT
loop() { FAST_DESKTOP=aekeys "$SB/tools/fast/fast-loop.sh" 9>&- 2>&1 | tee "$LOG"; return "${PIPESTATUS[0]}"; }
# Windows node sometimes dies while exiting, after wait-ready.mjs has already reported the editor ready: only that is retried, once.
loop || { grep -q 'workbench ready after' "$LOG" && grep -q 'UV_HANDLE_CLOSING' "$LOG" && echo "RETRY: node crashed on exit after ready" && loop; } || { echo "RESULT build FAIL"; exit 1; }
WT=$(cmd.exe /c 'echo %TEMP%' 2>/dev/null | tr -d '\r')\\ae-canvas-test; K=$(wslpath -u "$WT")/keys; mkdir -p "$K"; cp "$HERE"/keys-e2e.mjs "$HERE"/clip.ps1 "$K/"
(cd "$K" && timeout 80 cmd.exe /c "node keys-e2e.mjs $WT\\fast-queue keys $WT\\keys"); echo "RESULT keys exit $?"
"$HERE/clipboard-test.sh" "$WT"; echo "RESULT clipboard exit $?"

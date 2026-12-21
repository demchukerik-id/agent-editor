#!/usr/bin/env bash
# Fast build -> test loop for Agent Editor source-build changes (see README.md here).
#   fast-loop.sh [steps.mjs ...]
# Edit the work tree (~/agent-editor/build/work/vscodium/vscode) or a renderer script, then run this. It:
#   1 regenerates patch 99 from the work tree        2 bundles, only if src changed (NLS cache, no maps)
#   3 stages the app (package.py --no-install)        4 checks patches 90-99 apply on a fresh base = work tree
#   5 starts the throwaway on the new stage           6 restart test: tabs and their labels come back
#   7 records each steps.mjs with motion-check        8 saves a screenshot to read
#   9 promotes: only when every gate passed, out-fast -> out-vscode-min and stage-fast -> stage-source
#     (what installs use), so a failed build never reaches an install.
# Every step prints its time. Any failed gate stops the loop with exit 1. FAST_NO_PROMOTE=1 skips step 9.
# FAST_NO_MKPATCH=1 skips step 1 (for a deliberate broken build that must not reach patch 99).
set -eo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../.." && pwd)
V=$HOME/agent-editor/build/work/vscodium/vscode
WT=$(cmd.exe /c 'echo %TEMP%' 2>/dev/null | tr -d '\r')\\ae-canvas-test; W=$(wslpath -u "$WT")
STAMP=$HOME/agent-editor/build/fast-bundle.stamp
T0=$EPOCHREALTIME; t=$T0; STEPS=; SRC=0
lap() { local d; d=$(echo "$EPOCHREALTIME - $t" | bc); printf 'STEP %-10s %6.1f s  %s\n' "$1" "$d" "$2"; STEPS+=",$1=$d"; t=$EPOCHREALTIME; }
# Every run, passed or failed, is one line in the speed log (`speed show`, `speed page`); a deliberately broken
# build (FAST_NO_MKPATCH) is not a real round and is not recorded.
on_exit() {
  local rc=$?
  [ "$(type -t tabtest)" = function ] && tabtest down
  if [ -z "$FAST_NO_MKPATCH" ] && command -v speed >/dev/null; then
    speed run "$(cd "$REPO/.." && pwd)" --total "$(echo "$EPOCHREALTIME - $T0" | bc)" --result "$([ $rc = 0 ] && echo pass || echo fail)" \
      --src "$SRC" --steps "${STEPS#,}" || true
  fi
}
trap on_exit EXIT

# 1 patch 99 is regenerated from the work tree (the tree is the source of truth while iterating)
if [ -z "$FAST_NO_MKPATCH" ]; then "$REPO/tools/canvas-test/mkpatch.sh" >/dev/null; lap patch99; fi

# 2 bundle only when src differs from the last bundle
cd "$V"
git apply --check -R "$HERE/bundle-cache.patch" 2>/dev/null || git apply "$HERE/bundle-cache.patch"   # re-apply after a prepare-local reset
sum=$( { git diff HEAD -- src; git ls-files -o --exclude-standard src | xargs -r cat; } | sha1sum | cut -c1-16)
if [ -d out-fast ] && [ "$(cat "$STAMP" 2>/dev/null)" = "$sum" ]; then lap bundle "skipped: src unchanged"
else
  export PATH=$HOME/.nvm/versions/node/v$(cat ../.nvmrc)/bin:$PATH
  VSCODE_BUNDLE_NO_MAPS=1 VSCODE_NLS_CACHE=$HOME/agent-editor/build/nls-cache.json \
    heavy-run node build/next/index.ts bundle --out out-fast --target desktop --minify --nls > "$W/fast-bundle.log" 2>&1 \
    || { rm -f "$STAMP"; tail -20 "$W/fast-bundle.log"; echo "FAIL: bundle (log $W/fast-bundle.log)"; exit 1; }
  echo "$sum" > "$STAMP"; SRC=1; lap bundle
fi

# 3 stage, 4 patch gate
FAST_STAGE=$HOME/agent-editor/build/stage-fast
AGENT_EDITOR_OUT=out-fast AGENT_EDITOR_STAGE=$FAST_STAGE python3 -I "$REPO/../build/package.py" --source "$V" --no-install > "$W/fast-stage.log" 2>&1 || { tail "$W/fast-stage.log"; echo "FAIL: stage"; exit 1; }
lap stage
[ -n "$FAST_NO_MKPATCH" ] || { "$HERE/verify-patches.sh" | tail -3; lap patches; }
export STAGE=$FAST_STAGE

# 5 throwaway on the new stage, 6 restart test
"$HERE/throwaway.sh" start | sed "s/^/  /"; lap throwaway
cd "$HERE"
# Two short-lived tmux sessions with fake names, so agent-tabs reopens the tabs by label after the restart
# exactly as it does for real agents (a tab whose session is not live is left to the editor's own revive).
tabtest() { for n in zz-tabtest-1 zz-tabtest-2; do tmux kill-session -t "=$n" 2>/dev/null || true; [ "$1" = up ] && tmux new-session -d -s "$n"; done; true; }
clients() { tmux list-clients -F '#{client_tty} #{session_name}' 2>/dev/null | grep -v ' zz-tabtest-' | sort; }
tabtest up
clients=$(clients)
# The first setup after a fresh throwaway start sometimes misses its tabs (agent-tabs' first queue request; measured
# 2026-12-06: 5 of 12 loops failed here, then passed unchanged). One automatic retry instead of a whole new loop.
cmd.exe /c node restart-test.mjs setup "$WT\\fast-queue" "$WT\\fast-restart.json" | tr -d '\r' \
  || { echo "  restart setup failed once (first-run flake): retrying"; tabtest up; sleep 2; cmd.exe /c node restart-test.mjs setup "$WT\\fast-queue" "$WT\\fast-restart.json" | tr -d '\r'; }
"$HERE/throwaway.sh" restart > /dev/null
cmd.exe /c node restart-test.mjs check "$WT\\fast-queue" "$WT\\fast-restart.json" | tr -d '\r'
[ "$(clients)" = "$clients" ] || { echo "FAIL: (d) tmux clients changed after the restart"; exit 1; }
lap restart "(d) tmux clients unchanged"

# 7 recordings (fresh window for each, so every run starts from the same state)
mkdir -p "$W/fast-rec"; cp ~/agent-editor/tools/skills/motion-check/scripts/record.mjs "$W/fast-rec/"
for s in "$@"; do
  name=$(basename "$s" .mjs); cp "$s" "$W/fast-rec/$name.mjs"; "$HERE/throwaway.sh" start > /dev/null; sleep 3   # the side bar fills in after "ready": let it settle
  (cd "$W/fast-rec" && cmd.exe /c "node record.mjs --cdp http://127.0.0.1:${PORT:-9399} --actions $name.mjs --out $WT\\fast-rec\\$name" 2>/dev/null) \
    | tr -d '\r' | grep -E '^(hitches|long tasks|pops|sheet)' | sed "s/^/  [$name] /" | tee "$W/fast-rec/$name.txt"
  grep -q 'pops (sudden jumps): 0' "$W/fast-rec/$name.txt" || { echo "  FAIL: $name has pops"; recfail=1; }
  lap "rec:$name"
done

# 8 screenshot for the agent to read
cmd.exe /c node cdp.mjs shot "$WT\\fast-shot.png"; lap shot "$W/fast-shot.png"
[ -z "$recfail" ] || { echo "FAIL: a recording has pops"; exit 1; }
if [ -z "$FAST_NO_PROMOTE$FAST_NO_MKPATCH" ]; then
  rsync -a --delete "$V/out-fast/" "$V/out-vscode-min/" && rsync -a --delete "$FAST_STAGE/" "$HOME/agent-editor/build/stage-source/"
  lap promote "stage-source = this tested build"
fi
printf 'TOTAL %6.1f s\n' "$(echo "$EPOCHREALTIME - $T0" | bc)"

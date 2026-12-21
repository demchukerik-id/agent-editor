#!/usr/bin/env bash
# Regenerate source-build/patches/99-recording.patch from the work tree. The new files are diffed against nothing,
# workbench.desktop.main.ts against its copy after patches 90-99-mascot-wheel (workbench.desktop.main.orig.ts here).
set -e
S=$(cd "$(dirname "$0")" && pwd); cd ~/agent-editor/build/work/vscodium/vscode
P=/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/source-build/patches/99-recording.patch
F="src/vs/workbench/contrib/agentRecording/browser/agentRecording.contribution.ts src/vs/workbench/contrib/agentRecording/browser/media/agentRecording.css src/vs/workbench/services/layout/browser/layoutService.ts"   # layoutService: window.customTitleBarVisibility never also on Windows (no title bar)
M=src/vs/workbench/workbench.desktop.main.ts
git add -N $F
{ git diff -- $F
  diff -u --label a/$M --label b/$M "$S/workbench.desktop.main.orig.ts" $M | sed "1i diff --git a/$M b/$M"; } > "$P"
echo "$(grep -c '^diff' "$P") files in $(basename "$P")"

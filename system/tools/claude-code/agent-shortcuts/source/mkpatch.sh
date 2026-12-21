#!/usr/bin/env bash
# Regenerate source-build/patches/99-agent-keys.patch from the editor's work tree.
# Usage: mkpatch.sh <agent-editor source-build folder>
set -e
OUT=${1:?source-build folder}/patches/99-agent-keys.patch
cd "${VSCODE_TREE:-$HOME/agent-editor/build/work/vscodium/vscode}/src/vs/workbench/contrib"
F="terminalContrib/agentKeys/browser terminal/terminal.all.ts"
git add -N $F
git diff -- $F > "$OUT"
echo "$(grep -c '^diff' "$OUT") files in $(basename "$OUT")"

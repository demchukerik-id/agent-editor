#!/usr/bin/env bash
# Compile the patched workbench in WSL, then stage it into VSCodium's Windows app with package.py.
# Usage: tools/build-local.sh [--install]   (without --install: stage only, nothing on Windows changes)
set -eo pipefail
REPO=$(cd "$(dirname "$0")/.." && pwd)
W=$HOME/agent-editor/build/work
"$REPO/tools/prepare-local.sh" "$W" | grep -v '^applying patch'
cd "$W/vscodium/vscode"
export PATH=$HOME/.nvm/versions/node/v$(cat ../.nvmrc)/bin:$PATH
[ -d node_modules ] || nice npm ci --ignore-scripts --no-audit --no-fund
chmod +x node_modules/rcedit/bin/rcedit.exe   # package.py sets the exe icon with it
[ -d build/node_modules ] || (cd build && nice npm ci --ignore-scripts --no-audit --no-fund)
nice npm run gulp copy-codicons >/dev/null
# Bundle beside the live output and swap at the end, so a package.py run meanwhile never sees half a tree.
nice -n 15 node build/next/index.ts bundle --out out-vscode-min.new --target desktop --minify --nls | tail -2
rm -rf out-vscode-min.old; [ -d out-vscode-min ] && mv out-vscode-min out-vscode-min.old; mv out-vscode-min.new out-vscode-min; rm -rf out-vscode-min.old
python3 -I "$REPO/../build/package.py" --source "$PWD" $([ "$1" = --install ] || echo --no-install)

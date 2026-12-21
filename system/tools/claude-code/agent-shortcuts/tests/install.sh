#!/usr/bin/env bash
# Install the promoted build: agents agree, the user is away for 30 s, then the editor closes, updates and reopens.
#   install.sh <agent-editor folder>
cd "$(dirname "$0")"; AE=${1:?agent-editor folder}; V=${VSCODE_TREE:-$HOME/agent-editor/build/work/vscodium/vscode}
FAST_DESKTOP=aekeys "$AE/source-build/tools/fast/throwaway.sh" stop >/dev/null 2>&1
editor-restart "install: agent-shortcuts update" --ask-only || { echo "INSTALL not agreed"; exit 2; }
for _ in $(seq 240); do s=$(powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "$(wslpath -w clip.ps1)" idle | tr -d '\r'); [ "${s:-0}" -ge 30 ] && break; sleep 5; done
[ "${s:-0}" -ge 30 ] || { echo "INSTALL not done: the user was active for 20 min"; exit 3; }
python3 -I "$AE/build/package.py" --source "$V" --restart 2>&1 | grep -v "renderer script\|built in\|helper:"; echo "INSTALL exit ${PIPESTATUS[0]}"
R="$(wslpath -u "$(cmd.exe /c 'echo %LOCALAPPDATA%' 2>/dev/null | tr -d '\r')")/Programs/AgentEditor/resources/app"
cmp "$R/out/vs/workbench/workbench.desktop.main.js" "$V/out-fast/vs/workbench/workbench.desktop.main.js" && echo "VERIFIED workbench = tested build"
for f in extension.js resolve.py; do cmp "$R/extensions/local.file-popup/$f" ../../file-popup/extension/$f && echo "VERIFIED file popup $f"; done
sleep 8; echo "tabs: $(tmux list-clients -F '#{client_session}' | sort | tr '\n' ' ')"

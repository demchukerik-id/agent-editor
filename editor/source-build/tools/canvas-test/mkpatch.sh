#!/usr/bin/env bash
# Regenerate source-build/patches/99-agent-canvas.patch from the work tree (relative to patches 90-98 applied).
set -e
S=$(dirname "$0"); cd ~/agent-editor/build/work/vscodium/vscode
P=/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/source-build/patches
F="src/vs/workbench/contrib/agentEditor/browser/agentCanvas.ts src/vs/workbench/contrib/agentEditor/browser/chatEdge.ts src/vs/workbench/contrib/agentEditor/browser/startCard.ts src/vs/workbench/contrib/agentEditor/browser/media/agentCanvas.css src/vs/workbench/contrib/terminal/browser/terminalCanvasHost.ts src/vs/workbench/contrib/terminal/browser/terminalEditor.ts src/vs/workbench/contrib/terminal/browser/terminalEditorInput.ts src/vs/workbench/contrib/agentEditor/browser/columnsPan.ts src/vs/workbench/browser/parts/editor/editorGroupView.ts src/vs/workbench/browser/parts/editor/editorTabsControl.ts src/vs/workbench/contrib/agentEditor/browser/filePanel.ts src/vs/workbench/contrib/agentEditor/browser/media/filePanel.css src/vs/workbench/contrib/terminalContrib/links/browser/terminalLinkManager.ts src/vs/workbench/contrib/terminalContrib/links/browser/terminalLink.ts src/vs/workbench/browser/parts/editor/editorDropTarget.ts"
C=src/vs/workbench/contrib/agentEditor/browser/agentEditor.contribution.ts
E=src/vs/workbench/contrib/agentEditor/browser/evenColumns.ts
# files other patches create or edit first: diffed against their post-98 copy here (*.orig.*)
EP=src/vs/workbench/browser/parts/editor/editorPart.ts
EC=src/vs/workbench/contrib/agentEditor/browser/media/evenColumns.css
TD=src/vs/workbench/contrib/terminal/browser/terminalResizeDebouncer.ts
TL=src/vs/workbench/contrib/terminalContrib/links/browser/terminalLinkOpeners.ts
git add -N $F
{ git diff -- $F
  diff -u --label a/$C --label b/$C "$S/agentEditor.contribution.orig.ts" $C | sed "1i diff --git a/$C b/$C"
  diff -u --label a/$E --label b/$E "$S/evenColumns.orig.ts" $E | sed "1i diff --git a/$E b/$E"
  diff -u --label a/$EP --label b/$EP "$S/editorPart.orig.ts" $EP | sed "1i diff --git a/$EP b/$EP"
  diff -u --label a/$EC --label b/$EC "$S/evenColumns.orig.css" $EC | sed "1i diff --git a/$EC b/$EC"
  diff -u --label a/$TD --label b/$TD "$S/terminalResizeDebouncer.orig.ts" $TD | sed "1i diff --git a/$TD b/$TD"
  diff -u --label a/$TL --label b/$TL "$S/terminalLinkOpeners.orig.ts" $TL | sed "1i diff --git a/$TL b/$TL"; } > $P/99-agent-canvas.patch
grep -c "^diff" $P/99-agent-canvas.patch

// Spike: can a card dragged out of a webview view be dropped onto an editor tab group?
const vscode = require('vscode');
const fs = require('fs');
const path = require('path');
const LOG = path.join(__dirname, 'spike.log');
const log = (...a) => fs.appendFileSync(LOG, new Date().toISOString().slice(11, 23) + ' ' + a.join(' ') + '\n');

exports.activate = ctx => {
  log('activate');
  // Who receives the drop: any editor that opens at all.
  ctx.subscriptions.push(vscode.workspace.onDidOpenTextDocument(d => log('doc opened', d.uri.toString())));
  ctx.subscriptions.push(vscode.window.tabGroups.onDidChangeTabGroups(() => log('active group', vscode.window.tabGroups.activeTabGroup.viewColumn)));
  if (vscode.window.tabGroups.all.length < 2) vscode.commands.executeCommand('workbench.action.splitEditor');
  // Test fixture: a tab named like a live agent (Vega), so a dropped Vega row has a tab to move.
  setTimeout(() => vscode.window.createTerminal({ name: 'Vega', location: { viewColumn: 1 } }), 1500);
  ctx.subscriptions.push(vscode.window.tabGroups.onDidChangeTabs(e => e.changed.concat(e.opened).forEach(t => t.label === 'Vega' && log('Vega tab in group', t.group.viewColumn))));
  ctx.subscriptions.push(vscode.workspace.registerTextDocumentContentProvider('agent-session', {
    provideTextDocumentContent: uri => (log('provide', uri.toString()), `agent ${uri.path}`),
  }));
  ctx.subscriptions.push(vscode.window.tabGroups.onDidChangeTabs(e => {
    for (const t of e.opened) {
      const uri = t.input && t.input.uri;
      log('tab opened', t.label, uri ? uri.toString() : '-', 'viewColumn', t.group.viewColumn);
      if (uri && uri.scheme === 'agent-session') {
        const col = t.group.viewColumn;
        vscode.window.tabGroups.close(t).then(() => {
          const term = vscode.window.createTerminal({ name: 'dropped ' + uri.path.slice(1), location: { viewColumn: col } });
          term.show();
          log('terminal opened in viewColumn', col);
        });
      }
    }
  }));
  ctx.subscriptions.push(vscode.window.registerWebviewViewProvider('dragSpike.view', {
    resolveWebviewView(view) {
      view.webview.options = { enableScripts: true };
      view.webview.onDidReceiveMessage(m => {
        log('webview', JSON.stringify(m));
        // The renderer focuses the group under the drop point on the drag's end; read it after.
        if (m.ev === 'dragend') setTimeout(() => {
          const col = vscode.window.tabGroups.activeTabGroup.viewColumn;
          vscode.window.createTerminal({ name: 'dropped Argus', location: { viewColumn: col } }).show();
          log('opened in group', col);
        }, 250);
      });
      view.webview.html = `<!doctype html><body style="font:14px sans-serif">
<div id="card" draggable="true" style="padding:16px;margin:8px;background:#c98e3a;color:#fff;cursor:grab">Argus (drag me)</div>
<script>
const vscode = acquireVsCodeApi();
let armed = false;
card.addEventListener('dragstart', e => {
  const u = 'agent-session:/Argus';
  e.dataTransfer.setData('CodeEditors', JSON.stringify([{ resource: u, options: { pinned: true } }]));
  e.dataTransfer.setData('ResourceURLs', JSON.stringify([u]));
  e.dataTransfer.setData('application/vnd.code.uri-list', u);
  e.dataTransfer.setData('text/uri-list', u);
  e.dataTransfer.setData('text/plain', u);
  e.dataTransfer.effectAllowed = 'copyMove';
  armed = true;
  vscode.postMessage({ ev: 'dragstart' });
});
// The webview host only hands a drag to the workbench for file drags: tell it one started.
window.addEventListener('dragover', () => {
  if (!armed) return;
  armed = false;
  const dt = new DataTransfer();
  dt.items.add(new File(['x'], 'agent.txt'));
  window.dispatchEvent(new DragEvent('dragenter', { dataTransfer: dt }));
  vscode.postMessage({ ev: 'handed-over' });
});
card.addEventListener('dragend', e => vscode.postMessage({ ev: 'dragend', x: e.screenX, y: e.screenY, effect: e.dataTransfer.dropEffect }));
</script></body>`;
    },
  }));
};

const vscode = require('vscode');
const fs = require('fs');
const os = require('os');
const path = require('path');
const cp = require('child_process');
const crypto = require('crypto');

const VIEW = path.join(os.homedir(), '.claude', 'colony', 'view.json');
const maximizePages = () => Promise.resolve(vscode.commands.executeCommand('agentEditor.maximizePages')).catch(() => {});
let panel, opening, maximized = false;

function localDay() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function empty() {
  const d = new Date();
  return { day: localDay(), today: true, now: d.getHours() + d.getMinutes() / 60, seats: 4, agents: [] };
}

function wsl(args) {
  return new Promise((resolve, reject) => {
    // A login shell: colony and the agent-spawn it calls live in ~/.local/bin, which `wsl.exe -e` alone leaves off PATH.
    cp.execFile('wsl.exe', ['-e', 'bash', '-lc', 'exec colony "$@"', 'colony', ...args], { timeout: 20000, windowsHide: true, maxBuffer: 8 << 20 },
      (err, out, stderr) => err ? reject(new Error((stderr || err.message).trim())) : resolve(out));
  });
}

function setup(p) {
  panel = p;
  let day = null, last = null, timer, disposed = false, request = 0, hadError = false;
  const post = text => {
    const view = JSON.parse(text);
    if (!Array.isArray(view.agents)) throw new Error('Invalid Colony view');
    if (hadError) { p.webview.postMessage({ type: 'error', text: '' }); hadError = false; }
    if (text !== last) {
      last = text;
      p.webview.postMessage({ type: 'view', view });
    }
  };
  async function read() {
    if (disposed || !p.visible) return;
    const own = ++request;
    try {
      let text;
      if (day) text = await wsl(['data', day]);
      else {
        try { text = await fs.promises.readFile(VIEW, 'utf8'); }
        catch (err) { if (err.code !== 'ENOENT') throw err; text = JSON.stringify(empty()); }
      }
      if (!disposed && p.visible && own === request) post(text);
    } catch (err) {
      if (disposed || !p.visible || own !== request) return;
      if (day) {
        // Failed navigation keeps the displayed day and its polling mode intact.
        const previous = last && JSON.parse(last);
        day = previous && !previous.today ? previous.day : null;
        hadError = true;
        p.webview.postMessage({ type: 'error', text: err.message });
        clearInterval(timer);
        if (!day) timer = setInterval(read, 2000);
      } else if (last === null) post(JSON.stringify(empty()));
    }
  }
  function visibility(force = false) {
    clearInterval(timer);
    timer = undefined;
    ++request;
    if (!disposed && p.visible) {
      if (!day || last === null || force === true) read();
      if (!day) timer = setInterval(read, 2000);
    }
  }
  p.iconPath = new vscode.ThemeIcon('organization');
  p.webview.options = { enableScripts: true, localResourceRoots: [] };
  const nonce = crypto.randomBytes(16).toString('hex');
  p.webview.html = fs.readFileSync(path.join(__dirname, 'colony.html'), 'utf8')
    .replace('<meta charset="utf-8">', `<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-${nonce}'; img-src data:">`)
    .replace('<script>', `<script nonce="${nonce}">`);
  p.webview.onDidReceiveMessage(async msg => {
    if (!msg || disposed) return;
    if (msg.type === 'ready') { last = null; visibility(); }
    else if (msg.type === 'day' && /^\d{4}-\d{2}-\d{2}$/.test(msg.day || '')) {
      day = msg.day === localDay() ? null : msg.day;
      visibility(true);
    } else if (msg.type === 'cmd' && ['run', 'pause', 'resume', 'open'].includes(msg.cmd) && /^[a-z0-9-]+$/.test(msg.id || '')) {
      try {
        if (msg.cmd === 'open' && maximized) {
          maximized = false;
          await vscode.commands.executeCommand('workbench.action.toggleMaximizeEditorGroup');
        }
        await wsl([msg.cmd, msg.id]);
        await read();
      } catch (err) {
        if (!disposed) { hadError = true; p.webview.postMessage({ type: 'error', text: err.message }); }
      }
    }
  });
  p.onDidChangeViewState(visibility);
  p.onDidDispose(() => {
    disposed = true;
    ++request;
    clearInterval(timer);
    if (panel === p) { panel = undefined; maximized = false; }
    setTimeout(maximizePages, 50);
  });
  visibility();
}

async function toggle() {
  if (panel && panel.visible) { panel.dispose(); return; }
  if (panel) panel.reveal();
  else {
    const pages = vscode.window.tabGroups.all.find(g => g.activeTab && g.activeTab.input instanceof vscode.TabInputWebview && /(?:voiceLibrary|agentRoster|dictations)$/.test(g.activeTab.input.viewType));
    const focus = ['First', 'Second', 'Third', 'Fourth', 'Fifth', 'Sixth', 'Seventh', 'Eighth'];
    if (pages && focus[pages.viewColumn - 1]) await vscode.commands.executeCommand(`workbench.action.focus${focus[pages.viewColumn - 1]}EditorGroup`);
    setup(vscode.window.createWebviewPanel('colony', 'Colony', pages ? vscode.ViewColumn.Beside : vscode.ViewColumn.Active,
      { enableScripts: true, retainContextWhenHidden: true }));
  }
  await maximizePages();
  maximized = vscode.window.tabGroups.all.length > 1;
}

function open() {
  if (!opening) opening = toggle().finally(() => { opening = undefined; });
  return opening;
}

// The activity bar icon: its (empty) side view becoming visible opens the tab, then the side bar goes back
// to Agent Sessions, so the icon works as a button.
function launcher() {
  const view = vscode.window.createTreeView('colony.launcher', { treeDataProvider: { getChildren: () => [], getTreeItem: x => x } });
  view.onDidChangeVisibility(e => {
    if (!e.visible) return;
    if (!(panel && panel.visible)) open();
    Promise.resolve(vscode.commands.executeCommand('workbench.view.extension.agentFilesSessions')).catch(() => {});
  });
  return view;
}

function activate(context) {
  context.subscriptions.push(
    launcher(),
    vscode.commands.registerCommand('colony.open', open),
    vscode.window.registerWebviewPanelSerializer('colony', { deserializeWebviewPanel: async p => setup(p) }));
}

module.exports = { activate, deactivate() { if (panel) panel.dispose(); } };

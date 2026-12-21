// Voice Library: an editor tab that lists the agents' ElevenLabs voices (agent-voice's
// voices.json) as cards. vl.py (WSL) reads and changes the data through the `agent-voice` CLI;
// it runs only when the page asks, never while the tab is closed or idle.
const vscode = require('vscode');
const cp = require('child_process');
const fs = require('fs');
const path = require('path');

const SCRIPT = wslPath(path.join(__dirname, 'vl.py'));
const TIMEOUT_MS = 45000;

let panel;
// The button toggles the page. Open, it fills the window, beside the other pages (Agents, Dictations)
// when they are open; closed, the layout comes back. Agent Editor's agentEditor.maximizePages does the layout: it
// maximizes every group whose active tab is a page, and restores the layout when none is left.
const maximizePages = () => Promise.resolve(vscode.commands.executeCommand('agentEditor.maximizePages')).catch(() => {});
const FOCUS = ['First', 'Second', 'Third', 'Fourth', 'Fifth', 'Sixth', 'Seventh', 'Eighth'];
// Changes run one at a time, in the order clicked.
let chain = Promise.resolve();

function wslPath(p) {
  const m = /^([A-Za-z]):[\\/](.*)$/.exec(p);
  return m ? `/mnt/${m[1].toLowerCase()}/${m[2].replace(/\\/g, '/')}` : p;
}

function wsl(args) {
  return new Promise(resolve => {
    cp.execFile('wsl.exe', ['-e', 'python3', '-I', SCRIPT, ...args], { timeout: TIMEOUT_MS, windowsHide: true, maxBuffer: 8 << 20 },
      (err, out, stderr) => {
        try {
          resolve({ data: JSON.parse(out) });
        } catch {
          resolve({ error: (stderr || (err && err.message) || 'vl.py printed no data').trim() });
        }
      });
  });
}

const ACTIONS = { assign: [3], add: [2], volume: [2], drop: [1] };
// The last voice list, shown at once when the page reloads (it does each time its tab is shown again).
let lastList;
function post(m) { if (panel) panel.webview.postMessage(m); }

// The catalog list for the find screen (a few MB), kept while the editor runs: the page reloads each time its tab shows.
let popularAll;
function run(msg) {
  if (msg.type === 'popular' && popularAll) return post({ type: 'popular', data: popularAll });
  if (msg.type === 'list' && lastList) post({ type: 'data', data: lastList });
  chain = chain.then(async () => {
    let args = ['list'];
    if (msg.type === 'popular') args = ['popular', 'all'];
    else if ((ACTIONS[msg.type] || []).includes((msg.args || []).length) || (msg.type === 'order' && msg.args && msg.args.length)) args = [msg.type, ...msg.args.map(String)];
    const r = await wsl(args);
    if (r.error && !panel) vscode.window.showErrorMessage(`Voice Library: ${r.error}`);
    if (!panel) return;
    if (!r.error && msg.type !== 'popular') lastList = r.data;
    if (!r.error && msg.type === 'popular') popularAll = r.data;
    if (r.error) post({ type: 'error', text: r.error });
    else post({ type: msg.type === 'popular' ? 'popular' : 'data', data: r.data });
  });
}

// Give an agent a voice, from a drop on the Agent Sessions panel, then refresh that panel's cards.
function assign(agent, id, name) {
  if (!agent || !id) return;
  run({ type: 'assign', args: [agent, id, name || ''] });
  post({ type: 'toast', text: `${agent} now speaks as ${name}.` });
  chain = chain.then(() => vscode.commands.executeCommand('agentFilesSessions.refresh')).catch(() => {});
}

// A card dropped outside this tab: the Sessions panel says which agent's row is at that screen point.
async function dropOut(msg) {
  const agent = await Promise.resolve(vscode.commands.executeCommand('agentFilesSessions.agentAt', msg.sx, msg.sy)).catch(() => '');
  assign(agent, msg.id, msg.name);
}

async function open() {
  if (panel && panel.visible) return panel.dispose();
  if (panel) panel.reveal();
  else {
    // A tab on top of another page (Agents, Dictations) when one shows, in its column.
    const agents = vscode.window.tabGroups.all.filter(g => g.activeTab && g.activeTab.input instanceof vscode.TabInputWebview && /(agentRoster|dictations)$/.test(g.activeTab.input.viewType)).pop();
    if (agents && FOCUS[agents.viewColumn - 1]) await vscode.commands.executeCommand(`workbench.action.focus${FOCUS[agents.viewColumn - 1]}EditorGroup`);
    setup(vscode.window.createWebviewPanel('voiceLibrary', 'Voice Library', vscode.ViewColumn.Active, {}));
  }
  maximizePages();
}

// The page in a window of its own, from a double-click on the empty tab strip beside its tab (Agent
// Editor's agent-pop.js sends this command's key chord). The editor moves the tab as it is: same
// page, same tab strip, nothing reloaded; the columns it filled get their layout back.
// Any page tab moves (Dictations and Agents too, 2026-11-27): the active one, else this one.
const PAGE_TYPES = /(voiceLibrary|agentRoster|dictations)$/;
const activePage = () => { const t = vscode.window.tabGroups.activeTabGroup.activeTab; return t && t.input instanceof vscode.TabInputWebview && PAGE_TYPES.test(t.input.viewType); };
async function popOut() {
  if (!activePage()) { if (!panel) return; panel.reveal(); }
  await vscode.commands.executeCommand('workbench.action.moveEditorToNewWindow');
  setTimeout(maximizePages, 50);
}

// Back into the main window as a tab, when its own window is moved onto the main window's corner
// (agent-pop.js sends this command's key chord). The page fills the editor area again.
async function dock() {
  await vscode.commands.executeCommand('workbench.action.restoreEditorsToMainWindow');
  maximizePages();
}

function setup(p) {
  panel = p;
  p.iconPath = new vscode.ThemeIcon('unmute');
  p.webview.options = { enableScripts: true };
  const nonce = require('crypto').randomBytes(16).toString('base64');
  p.webview.html = fs.readFileSync(path.join(__dirname, 'vl.html'), 'utf8').replace(/\{\{nonce\}\}/g, nonce);
  // The add screen names the tab while it shows.
  p.webview.onDidReceiveMessage(msg => msg.type === 'title' ? (p.title = msg.sheet ? 'Find Voices' : 'Voice Library')
    : msg.type === 'dropOut' ? dropOut(msg) : run(msg));
  p.onDidDispose(() => {
    panel = undefined;
    setTimeout(maximizePages, 50);   // once its tab, and maybe its group, is gone
  });
}

function activate(context) {
  context.subscriptions.push(
    vscode.commands.registerCommand('voiceLibrary.open', open),
    vscode.commands.registerCommand('voiceLibrary.popOut', popOut),
    vscode.commands.registerCommand('voiceLibrary.dock', dock),
    vscode.commands.registerCommand('voiceLibrary.assign', assign),
    vscode.window.registerWebviewPanelSerializer('voiceLibrary', { deserializeWebviewPanel: async p => setup(p) }));
}

module.exports = { activate, deactivate() {} };

// Agents (Agent Roster): a tab that fills the editor area with every pinned agent as a mascot card, in
// columns by project, laid out like a game's hero grid. roster.py (WSL) lists the agents; it
// runs when the tab opens or is shown again, never while the tab is idle. Columns and which
// agent sits in which one are kept in %USERPROFILE%\.claude\agent-roster.json; dragging a card
// to another column saves it there. Dragging a card out onto an editor group opens that agent there.
const vscode = require('vscode');
const cp = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const CONFIG = path.join(os.homedir(), '.claude', 'agent-roster.json');
// The Agent Files sidebar shows the agent named here (pinned-buddy's agent-files extension).
const FILES_FILTER = path.join(os.homedir(), '.claude', 'agent-files', 'filter.json');
const SCRIPT = wslPath(path.join(__dirname, 'roster.py'));
const TIMEOUT_MS = 20000;

let panel, state;
// Agent Editor's agentEditor.maximizePages fills the window with the page tabs (Agents, Voice
// Library) side by side, and gives the layout back when none is left. `maximized`: the pages are
// maximized, so a terminal shown from here needs the layout back first (only a toggle does that).
let maximized = false;
const maximizePages = () => Promise.resolve(vscode.commands.executeCommand('agentEditor.maximizePages')).catch(() => {});

function wslPath(p) {
  const m = /^([A-Za-z]):[\\/](.*)$/.exec(p);
  return m ? `/mnt/${m[1].toLowerCase()}/${m[2].replace(/\\/g, '/')}` : p;
}

function wsl(args, cb) {
  try {
    cp.execFile('wsl.exe', ['-e', 'python3', '-I', SCRIPT, ...args], { timeout: TIMEOUT_MS, windowsHide: true, maxBuffer: 8 << 20 }, cb);
  } catch (err) {
    cb(err, '', ''); // wsl.exe could not start at all (EPERM, not installed)
  }
}

// agent-tabs' request folder, as agent-tabs reads it.
function queueDir() {
  const configured = vscode.workspace.getConfiguration('agentTabs').get('queueDir');
  return configured && configured.trim() ? configured.trim() : path.join(os.homedir(), '.claude', 'agent-tabs');
}

function readConfig() {
  try {
    const c = JSON.parse(fs.readFileSync(CONFIG, 'utf8'));
    return { columns: Array.isArray(c.columns) ? c.columns : [], agents: c.agents && typeof c.agents === 'object' ? c.agents : {} };
  } catch {
    return { columns: [], agents: {} };
  }
}

function writeConfig(c) {
  fs.mkdirSync(path.dirname(CONFIG), { recursive: true });
  const tmp = CONFIG + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(c, null, 2) + '\n');
  fs.renameSync(tmp, CONFIG);
}

function send() {
  if (!panel) return;
  wsl([], (err, out) => {
    if (!panel) return;
    let data;
    try {
      data = JSON.parse(out);
    } catch {
      panel.webview.postMessage({ type: 'error', text: err ? err.message : 'roster.py printed no data' });
      return;
    }
    panel.webview.postMessage({ type: 'data', agents: data.agents, config: readConfig() });
  });
}

async function go(msg) {
  if (msg.tab) {
    const matches = vscode.window.terminals.filter(t => t.name === msg.tab);
    const terminal = matches[matches.length - 1];
    if (terminal) {
      await reveal(terminal);
      return;
    }
    // Running, but its tab is not in this window: ask agent-tabs for one attached to its session
    // (agent-tabs takes only these characters in a session name).
    if (/^[A-Za-z0-9._-]+$/.test(msg.tab)) {
      request({ session: msg.tab });
    } else {
      vscode.window.showInformationMessage(`Agents: ${msg.name} runs in tmux session "${msg.tab}", which has no tab here and cannot get one by name.`);
    }
    return;
  }
  if (!msg.kind || !/^[A-Za-z0-9-]+$/.test(msg.id || '')) {
    vscode.window.showInformationMessage(`Agents: ${msg.name}'s chat files are gone, so it cannot be reopened.`);
    return;
  }
  vscode.window.setStatusBarMessage(`Agents: reopening ${msg.name}…`, 5000);
  wsl(['resume', msg.id], (err, _out, stderr) => {
    if (err) vscode.window.showErrorMessage(`Agents: could not reopen ${msg.name}: ${(stderr || err.message).trim()}`);
  });
}

// The people icon and the command toggle: a roster on screen closes, which gives back the
// layout from before it opened; otherwise it opens (or comes to the front), as a tab on top of
// another page when one shows, and the page tabs fill the window.
async function open() {
  if (panel && panel.visible) {
    panel.dispose();
    return;
  }
  if (panel) {
    panel.reveal();
  } else {
    const library = vscode.window.tabGroups.all.find(g => g.activeTab && g.activeTab.input instanceof vscode.TabInputWebview && /(voiceLibrary|dictations)$/.test(g.activeTab.input.viewType));
    if (library && FOCUS[library.viewColumn - 1]) await vscode.commands.executeCommand(`workbench.action.focus${FOCUS[library.viewColumn - 1]}EditorGroup`);
    setup(vscode.window.createWebviewPanel('agentRoster', 'Agents', vscode.ViewColumn.Active, { enableScripts: true, retainContextWhenHidden: false }));
  }
  await maximizePages();
  maximized = vscode.window.tabGroups.all.length > 1;
}

function request(req) {
  const dir = queueDir();
  const file = path.join(dir, `roster-${Date.now()}.json`);
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(file + '.tmp', JSON.stringify(req));
  fs.renameSync(file + '.tmp', file);
}

const FOCUS = ['First', 'Second', 'Third', 'Fourth', 'Fifth', 'Sixth', 'Seventh', 'Eighth'];

// Show a terminal tab and wait until it is the active tab of the active group (at most 1 s). A
// tab in a group that a maximized group hides never gets there: then the layout is restored
// and it is shown again, whatever the roster thinks about maximizing.
async function reveal(terminal) {
  const shown = () => { const t = vscode.window.tabGroups.activeTabGroup.activeTab; return t && t.input instanceof vscode.TabInputTerminal && t.label === terminal.name; };
  const wait = async () => { for (let i = 0; i < 20 && !shown(); i++) await new Promise(r => setTimeout(r, 50)); return shown(); };
  terminal.show(false);
  if (await wait() || vscode.window.tabGroups.all.length < 2) return shown();
  if (panel) panel.reveal(panel.viewColumn, false);
  await vscode.commands.executeCommand('workbench.action.toggleMaximizeEditorGroup');
  maximized = false;
  terminal.show(false);
  return wait();
}

// Show one agent's files in the Agent Files sidebar.
function files(agent) {
  if (typeof agent !== 'string' || !agent) return;
  fs.writeFileSync(FILES_FILTER + '.tmp', JSON.stringify({ agent }));
  fs.renameSync(FILES_FILTER + '.tmp', FILES_FILTER);
  vscode.commands.executeCommand('workbench.view.extension.agentFiles');
}

// A card dragged out of the tab: agent-drop.js (workbench) has made the group under the drop
// point active; read it 250 ms later. A drop on the roster's own group opens the agent beside it.
function drop(msg) {
  setTimeout(() => {
    const column = vscode.window.tabGroups.activeTabGroup.viewColumn;
    place({ ...msg, column: panel && column === panel.viewColumn ? 0 : column });
  }, 250);
}

// Open that agent in editor column `column` (0: a new column right of the Agents tab), with the
// layout restored (the editor does not show a tab that sits in a group a maximized group hides).
async function place(msg) {
  if (maximized) {
    maximized = false;
    await vscode.commands.executeCommand('workbench.action.toggleMaximizeEditorGroup');
  }
  let column = msg.column;
  if (!(column > 0)) {
    // A new, empty group beside the roster's; the agent's tab then opens or moves into it.
    if (panel) panel.reveal(panel.viewColumn, false);
    await vscode.commands.executeCommand('workbench.action.newGroupRight');
    column = vscode.window.tabGroups.activeTabGroup.viewColumn;
  }
  const terminal = msg.tab && vscode.window.terminals.filter(t => t.name === msg.tab).pop();
  if (terminal) {
    const from = (await reveal(terminal)) && vscode.window.tabGroups.activeTabGroup;
    if (from && from.viewColumn !== column) {
      await vscode.commands.executeCommand('moveActiveEditor', { to: 'position', by: 'group', value: column });
    }
    return;
  }
  if (msg.tab && /^[A-Za-z0-9._-]+$/.test(msg.tab)) return request({ session: msg.tab, column });
  // A closed chat reopens in the column that has focus: focus the target first.
  if (FOCUS[column - 1]) await vscode.commands.executeCommand(`workbench.action.focus${FOCUS[column - 1]}EditorGroup`);
  go(msg);
}

function setup(p) {
  panel = p;
  p.iconPath = new vscode.ThemeIcon('organization');
  p.webview.options = { enableScripts: true, localResourceRoots: [vscode.Uri.file(path.join(__dirname, 'media'))] };
  p.webview.html = html(p.webview);
  p.webview.onDidReceiveMessage(msg => {
    if (msg.type === 'ready' || msg.type === 'refresh') send();
    else if (msg.type === 'go') go(msg);
    else if (msg.type === 'drop') drop(msg);
    else if (msg.type === 'files') files(msg.agent);
    else if (msg.type === 'view') state.update('view', msg.view === 'space' ? 'space' : 'grid');
    else if (msg.type === 'save') writeConfig({ columns: msg.config.columns, agents: msg.config.agents });
  });
  // Closed by its tab's × or by the icon: the remaining pages fill the window, or the layout comes back.
  p.onDidDispose(() => {
    panel = undefined;
    maximized = false;
    setTimeout(maximizePages, 50);   // once its tab, and maybe its group, is gone
  });
}

function activate(context) {
  state = context.globalState;
  context.subscriptions.push(
    vscode.commands.registerCommand('agentRoster.open', open),
    vscode.window.registerWebviewPanelSerializer('agentRoster', { deserializeWebviewPanel: async p => setup(p) }));
}

// The page opens in the view used last (Grid or Space), with the hover sounds it may play.
function html(webview) {
  const sounds = [1, 2, 3, 4, 5, 6].map(n => webview.asWebviewUri(vscode.Uri.file(path.join(__dirname, 'media', `hover_${n}.mp3`))).toString());
  return fs.readFileSync(path.join(__dirname, 'roster.html'), 'utf8')
    .replace('__VIEW__', state.get('view') === 'space' ? 'space' : 'grid')
    .replace('__CSP__', webview.cspSource)
    .replace('__SOUNDS__', JSON.stringify(sounds));
}

module.exports = { activate, deactivate() {}, files }; // files: for test-extension.js

// Starts dictd.exe with the app (it exits when no process of this exact Agent Editor install is left) and shows the
// Dictations page: the day files the server writes under %LOCALAPPDATA%\agent-dictation\dictations.
const vscode = require('vscode');
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

const DATA = path.join(process.env.LOCALAPPDATA || '', 'agent-dictation');
const STORE = path.join(DATA, 'dictations');
const DAYS_SHOWN = 30;
// Settings the page changes: dictd reads mic.txt and shortcut.txt (virtual-key codes) and writes mics.json, the speech
// server reads language.txt (a Whisper code or "auto"). Each takes effect without a restart.
const MIC_PICK = path.join(DATA, 'mic.txt'), MICS = path.join(DATA, 'mics.json');
const SHORTCUT = path.join(DATA, 'shortcut.txt'), LANGUAGE = path.join(DATA, 'language.txt');
let panel, watcher, micWatcher, timer;

function read() {
  let files = [];
  try { files = fs.readdirSync(STORE).filter(f => /^\d{4}-\d{2}-\d{2}\.jsonl$/.test(f)).sort().reverse().slice(0, DAYS_SHOWN); } catch { }
  const items = [];
  for (const f of files) {
    for (const line of fs.readFileSync(path.join(STORE, f), 'utf8').split('\n')) {
      try { const d = JSON.parse(line); items.push({ id: d.id, t: d.t, text: d.text, audio: fs.existsSync(path.join(STORE, 'audio', d.id + '.wav')) }); } catch { }
    }
  }
  return items.sort((a, b) => (a.t < b.t ? 1 : -1));
}

function readMics() {
  try { return JSON.parse(fs.readFileSync(MICS, 'utf8')); } catch { return { mics: [], pick: null, state: 'starting' }; }
}

function settings() {
  const text = (file, fallback) => { try { return fs.readFileSync(file, 'utf8').trim() || fallback; } catch { return fallback; } };
  return { shortcut: text(SHORTCUT, '161,191').split(',').map(Number), language: text(LANGUAGE, 'en') };
}

function send() {
  if (panel) panel.webview.postMessage({ type: 'data', items: read(), mic: readMics(), settings: settings(), audioBase: panel.webview.asWebviewUri(vscode.Uri.file(path.join(STORE, 'audio'))).toString() });
}

function setup(p) {
  panel = p;
  p.iconPath = new vscode.ThemeIcon('mic');
  p.webview.options = { enableScripts: true, localResourceRoots: [vscode.Uri.file(STORE)] };
  const nonce = require('crypto').randomBytes(16).toString('base64');
  p.webview.html = fs.readFileSync(path.join(__dirname, 'dictations.html'), 'utf8').replace(/\{\{nonce\}\}/g, nonce).replace(/\{\{csp\}\}/g, p.webview.cspSource);
  p.webview.onDidReceiveMessage(msg => {
    if (msg.type === 'ready') send();
    else if (msg.type === 'copy') { vscode.env.clipboard.writeText(msg.text); vscode.window.setStatusBarMessage('$(copy) Dictation copied', 2000); }
    else if (msg.type === 'paste') {
      const term = vscode.window.activeTerminal;
      if (term) { term.sendText(msg.text, false); term.show(); } else vscode.env.clipboard.writeText(msg.text);
    }
    else if (msg.type === 'pickMic') {  // a name, or null for Windows' default mic; dictd reopens the mic at once
      try { if (msg.name) fs.writeFileSync(MIC_PICK, msg.name, 'utf8'); else fs.rmSync(MIC_PICK, { force: true }); } catch { }
    }
    else if (msg.type === 'findMic') { try { fs.writeFileSync(path.join(DATA, 'rescan'), ''); } catch { } }
    else if (msg.type === 'setShortcut' && Array.isArray(msg.keys) && msg.keys.length && msg.keys.every(Number.isInteger)) {
      try { fs.writeFileSync(SHORTCUT, msg.keys.join(',')); } catch { }
      send();
    }
    else if (msg.type === 'setLanguage' && /^(auto|[a-z]{2,3})$/.test(msg.code)) {
      try { fs.writeFileSync(LANGUAGE, msg.code); } catch { }
      send();
    }
  });
  try {  // new dictations appear while the page is open; coalesce bursts of change events
    watcher = fs.watch(STORE, () => { clearTimeout(timer); timer = setTimeout(send, 150); });
    micWatcher = fs.watch(DATA, (e, f) => { if (f === 'mics.json') { clearTimeout(timer); timer = setTimeout(send, 150); } });
  } catch { }
  p.onDidDispose(() => {
    panel = undefined;
    for (const w of [watcher, micWatcher]) if (w) w.close();
    watcher = micWatcher = undefined;
    setTimeout(maximizePages, 50);
  });
}

// Agent Editor's agentEditor.maximizePages fills the window with the page tabs (Voice Library, Agents,
// this one); with another page open, this one opens as a tab on top of it, in the same column.
const maximizePages = () => Promise.resolve(vscode.commands.executeCommand('agentEditor.maximizePages')).catch(() => {});
const FOCUS = ['First', 'Second', 'Third', 'Fourth', 'Fifth', 'Sixth', 'Seventh', 'Eighth'];

async function open() {
  if (panel && panel.visible) return panel.dispose();
  if (panel) return panel.reveal();
  const page = vscode.window.tabGroups.all.filter(g => g.activeTab && g.activeTab.input instanceof vscode.TabInputWebview && /(voiceLibrary|agentRoster)$/.test(g.activeTab.input.viewType)).pop();
  if (page && FOCUS[page.viewColumn - 1]) await vscode.commands.executeCommand(`workbench.action.focus${FOCUS[page.viewColumn - 1]}EditorGroup`);
  setup(vscode.window.createWebviewPanel('dictations', 'Dictations', vscode.ViewColumn.Active, {}));
  maximizePages();
}

// The dictation pill takes its colors from the active theme: the accent (button, else focus border, else link color)
// for the dots and the editor background for the tint. dictd reads theme.json each time the pill opens. The terminal's
// font goes with it, for the words drawn in the text box while the user speaks (renderer/agent-dictation.js).
function readThemeFile(file) {
  const text = fs.readFileSync(file, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '').replace(/^\s*\/\/.*$/gm, '').replace(/,(\s*[}\]])/g, '$1');
  return JSON.parse(text);
}

function themeColors() {
  const cfg = vscode.workspace.getConfiguration('workbench'), name = cfg.get('colorTheme');
  let colors = {};
  for (const ext of vscode.extensions.all) {
    for (const t of (ext.packageJSON.contributes && ext.packageJSON.contributes.themes) || []) {
      if (t.id !== name && t.label !== name) continue;
      try {
        const chain = [];
        for (let file = path.join(ext.extensionPath, t.path), i = 0; file && i < 4; i++) {  // follow "include"
          const d = readThemeFile(file);
          chain.unshift(d.colors || {});
          file = d.include ? path.join(path.dirname(file), d.include) : null;
        }
        colors = Object.assign({}, ...chain);
      } catch { }
    }
  }
  const custom = cfg.get('colorCustomizations') || {};
  Object.assign(colors, custom, custom[`[${name}]`] || {});
  const kind = vscode.window.activeColorTheme.kind;
  const dark = kind !== vscode.ColorThemeKind.Light && kind !== vscode.ColorThemeKind.HighContrastLight;
  const terminal = vscode.workspace.getConfiguration('terminal.integrated');
  const hex = v => (typeof v === 'string' && /^#[0-9a-f]{6}/i.test(v) ? v.slice(0, 7) : null);
  return {
    accent: hex(colors['button.background']) || hex(colors['focusBorder']) || hex(colors['textLink.foreground']) || (dark ? '#4daafc' : '#005fb8'),
    bg: hex(colors['editor.background']) || (dark ? '#1f1f1f' : '#ffffff'),
    font: terminal.get('fontFamily') || vscode.workspace.getConfiguration('editor').get('fontFamily'),
    size: terminal.get('fontSize'),
  };
}

function writeTheme() {
  try { fs.mkdirSync(DATA, { recursive: true }); fs.writeFileSync(path.join(DATA, 'theme.json'), JSON.stringify(themeColors())); } catch { }
}

function activate(context) {
  writeTheme();
  if (process.platform === 'win32') {
    spawn(path.join(__dirname, 'dictd.exe'), ['--while', process.execPath], { detached: true, stdio: 'ignore' }).unref();
  }
  context.subscriptions.push(
    vscode.commands.registerCommand('dictations.open', open),
    vscode.window.onDidChangeActiveColorTheme(writeTheme),
    vscode.workspace.onDidChangeConfiguration(e => { if (['workbench.colorCustomizations', 'terminal.integrated.fontFamily', 'terminal.integrated.fontSize', 'editor.fontFamily'].some(k => e.affectsConfiguration(k))) writeTheme(); }),
    vscode.window.registerWebviewPanelSerializer('dictations', { deserializeWebviewPanel: async p => setup(p) }));
}

module.exports = { activate, deactivate() { for (const w of [watcher, micWatcher]) if (w) w.close(); } };

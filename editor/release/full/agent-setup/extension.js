// Agent Editor Setup: the first-run screen, Repair, and the Linux side kept in step with the app after an update.
const vscode = require('vscode');
const fs = require('fs');
const path = require('path');
const { STEPS, runSetup, run } = require('./setup');

const PAYLOAD = path.join(vscode.env.appRoot, 'agent-payload');
const BOX = JSON.parse(fs.readFileSync(path.join(PAYLOAD, 'box.json'), 'utf8'));   // distro, user, state, version, test
const LOCAL = process.env.LOCALAPPDATA;
const DATA = path.join(LOCAL, BOX.test ? 'AgentEditorTest2' : 'AgentEditor');
const SETTINGS = path.join(process.env.APPDATA, vscode.env.appName, 'User');
const DONE = path.join(DATA, 'setup.json');   // { version, desktop } of the last setup that finished
const done = () => { try { return JSON.parse(fs.readFileSync(DONE, 'utf8')); } catch { return null; } };

const SIGN_IN = [
  ['claude', 'Claude Code', 'Your agents answer only after this one.', 'claude'],
  ['codex', 'Codex', 'Only if you use Codex agents.', 'codex login --device-auth'],
  ['gh', 'GitHub', 'Lets agents read and push your repositories.', 'gh auth login -h github.com -p https -w'],
];
const CHECK = 'claude auth status >/dev/null 2>&1 && echo claude; codex login status >/dev/null 2>&1 && echo codex; gh auth status >/dev/null 2>&1 && echo gh; true';
const box = (script, timeout = 40000) => run('wsl.exe', ['-d', BOX.distro, '--', 'bash', '-lc', script], { timeout });

let panel, running = false, last = null;
const post = (m) => { if (panel) panel.webview.postMessage(m); };

function html() {
  const rows = STEPS.map((s) => `<div class="row" id="s-${s.id}"><span>${s.title}</span><span class="st"></span><span class="tx"></span></div>`).join('');
  const signs = SIGN_IN.map(([id, t, d]) => `<div class="row" id="l-${id}"><span>${t}</span><span class="st"></span><span class="tx">${d}</span><button data-login="${id}">Sign in</button></div>`).join('');
  return `<!doctype html><html><head><meta charset="utf-8"><style>
    body { font: 13px/1.6 var(--vscode-font-family); color: var(--vscode-foreground); padding: 32px 36px; max-width: 820px; }
    h1 { font-size: 20px; font-weight: 600; margin: 0 0 4px; } h2 { font-size: 14px; font-weight: 600; margin: 32px 0 8px; } p { margin: 0 0 20px; color: var(--vscode-descriptionForeground); }
    .list { border: 1px solid var(--vscode-panel-border); } .row { display: grid; grid-template-columns: 240px 72px 1fr auto; gap: 12px; padding: 9px 14px; align-items: center; min-height: 26px; }
    .row + .row { border-top: 1px solid var(--vscode-panel-border); } .tx { color: var(--vscode-descriptionForeground); overflow-wrap: anywhere; }
    .ok .st { color: var(--vscode-testing-iconPassed, #3fb950); } .failed .st, .restart .st { color: var(--vscode-errorForeground); } .running .st { color: var(--vscode-foreground); }
    button { padding: 5px 14px; font: inherit; color: var(--vscode-button-foreground); background: var(--vscode-button-background); border: none; cursor: pointer; } button[disabled] { opacity: .45; cursor: default; }
    .row button { padding: 2px 12px; } .ok button { visibility: hidden; } #go, #open { margin: 20px 10px 0 0; } [hidden] { display: none !important; }
    @media (max-width: 640px) { .row { grid-template-columns: 1fr auto; } .tx { grid-column: 1 / -1; } }
    details { margin-top: 20px; color: var(--vscode-descriptionForeground); } #log { white-space: pre-wrap; font: 11px/1.5 var(--vscode-editor-font-family); max-height: 220px; overflow: auto; }
  </style></head><body>
    <h1>Set up Agent Editor</h1>
    <p>This installs everything your agents need, in their own Linux box on this PC. Nothing already installed is changed. The first run downloads about 4 GB; you can keep working meanwhile.</p>
    <div class="list">${rows}</div><button id="go">Start setup</button>
    <div id="after" hidden><h2>Sign in</h2><div class="list">${signs}</div><button id="open">Open Agent Editor</button></div>
    <details><summary>Details</summary><div id="log"></div></details>
    <script>
      const api = acquireVsCodeApi(), $ = (id) => document.getElementById(id), log = $('log');
      $('go').onclick = () => { $('go').disabled = true; api.postMessage({ type: 'start' }); };
      $('open').onclick = () => api.postMessage({ type: 'open' });
      document.querySelectorAll('[data-login]').forEach((b) => b.onclick = () => api.postMessage({ type: 'login', id: b.dataset.login }));
      const words = { ok: 'Done', failed: 'Failed', running: 'Working', restart: 'Restart' };
      window.addEventListener('message', (e) => { const m = e.data;
        if (m.type === 'step') { const r = $('s-' + m.id); r.className = 'row ' + m.status; r.querySelector('.st').textContent = words[m.status] || ''; r.querySelector('.tx').textContent = m.text || ''; }
        if (m.type === 'log') { log.textContent = (log.textContent + m.line + '\\n').slice(-20000); log.scrollTop = log.scrollHeight; }
        if (m.type === 'busy') { $('go').disabled = true; }
        if (m.type === 'end') { $('go').disabled = false; $('go').textContent = m.ok ? 'Repair' : 'Try again'; $('after').hidden = !m.ok; }
        if (m.type === 'signed') m.ids.forEach((id) => { const r = $('l-' + id); r.className = 'row ok'; r.querySelector('.st').textContent = 'Done'; });
      });
      api.postMessage({ type: 'ready' });
    </script></body></html>`;
}

async function signed() { const r = await box(CHECK); post({ type: 'signed', ids: r.out.split(/\s+/).filter((x) => SIGN_IN.some(([id]) => id === x)) }); }

async function setup(ext) {
  if (running) return;
  running = true; post({ type: 'busy' });
  const logFile = path.join(DATA, 'setup.log'); fs.mkdirSync(DATA, { recursive: true }); fs.writeFileSync(logFile, '');
  const log = (line) => { fs.appendFile(logFile, line + '\n', () => {}); post({ type: 'log', line }); };
  const ctx = { ...BOX, appDir: path.dirname(process.execPath), payloadDir: PAYLOAD, dataDir: DATA, settingsDir: SETTINGS, log,
    progress: (text) => post({ type: 'step', id: 'box', status: 'running', text }) };
  let result = { ok: false };
  try {
    result = await runSetup(ctx, (id, status, text) => { log(`== ${id}: ${status} ${text || ''}`); post({ type: 'step', id, status, text }); });
    if (result.ok) fs.writeFileSync(DONE, JSON.stringify({ version: BOX.version, desktop: ctx.desktop }));
    await ext.globalState.update('restart', !!result.restart);
  } finally { running = false; last = result; post({ type: 'end', ok: result.ok }); }
  if (result.ok) signed();
}

function open(ext, auto) {
  if (panel) return panel.reveal();
  panel = vscode.window.createWebviewPanel('agentEditorSetup', 'Setup', vscode.ViewColumn.Active, { enableScripts: true, retainContextWhenHidden: true });
  panel.onDidDispose(() => { panel = undefined; });
  panel.webview.onDidReceiveMessage((m) => {
    if (m.type === 'start') setup(ext);
    if (m.type === 'ready') { if (auto) setup(ext); else if (done()) { post({ type: 'end', ok: true }); signed(); } }
    if (m.type === 'login') {
      const [, title, , command] = SIGN_IN.find(([id]) => id === m.id);
      const t = vscode.window.createTerminal({ name: `Sign in: ${title}`, location: { viewColumn: vscode.ViewColumn.Active }, isTransient: true, shellPath: 'wsl.exe', shellArgs: ['-d', BOX.distro, '--cd', '~', '-e', 'bash', '-lic', command] });
      t.show();
    }
    // The tabs of a window are remembered per folder, so the window opens on the Desktop folder.
    if (m.type === 'open') { const d = done(); if (!vscode.workspace.workspaceFolders && d && d.desktop) vscode.commands.executeCommand('vscode.openFolder', vscode.Uri.file(d.desktop), { forceReuseWindow: true }); else panel.dispose(); }
  });
  panel.webview.html = html();
}

function activate(ext) {
  ext.subscriptions.push(vscode.commands.registerCommand('agentEditor.setup', () => open(ext, false)),
    vscode.window.onDidCloseTerminal((t) => { if (t.name.startsWith('Sign in: ')) signed(); }));
  const d = done();
  if (!d) open(ext, !!ext.globalState.get('restart'));   // after the Windows restart a first WSL install needs, setup goes on by itself
  else if (d.version !== BOX.version) open(ext, true);   // a newer app was installed over this one: bring the Linux side along
}

module.exports = { activate, deactivate() {} };

// Agent Editor Setup: the first-run screen, Repair, and the Linux side kept in step with the app after an update.
const vscode = require('vscode');
const fs = require('fs');
const os = require('os');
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
// Secrets are not in the installer. A key goes straight into a private file in the Linux box.
const KEYS = [
  ['typesafe', 'Jev', 'TypeSafe key. Without it Jev cannot decide anything.', 'TYPESAFE_API_KEY'],
  ['elevenlabs', 'Agent voices', 'ElevenLabs key. Without it agents stay silent.', 'ELEVENLABS_API_KEY'],
];
const CHECK = KEYS.map(([id, , , name]) => `grep -q "^${name}=." ~/.config/api-keys/${id}.env 2>/dev/null && echo ${id}; `).join('') + 'claude auth status >/dev/null 2>&1 && echo claude; codex login status >/dev/null 2>&1 && echo codex; gh auth status >/dev/null 2>&1 && echo gh; true';
const box = (script, timeout = 40000) => run('wsl.exe', ['-d', BOX.distro, '--', 'bash', '-lc', script], { timeout });

let panel, running = false, last = null;
const post = (m) => { if (panel) panel.webview.postMessage(m); };

function html() {
  const rows = STEPS.map((s) => `<div class="row" id="s-${s.id}"><span>${s.title}</span><span class="st"></span><span class="tx"></span></div>`).join('');
  const signs = SIGN_IN.map(([id, t, d]) => `<div class="row" id="l-${id}"><span>${t}</span><span class="st"></span><span class="tx">${d}</span><button data-login="${id}">Sign in</button></div>`).join('');
  const keys = KEYS.map(([id, t, d]) => `<div class="row" id="l-${id}"><span>${t}</span><span class="st"></span><span class="tx">${d}</span><button data-key="${id}">Add key</button></div>`).join('');
  return `<!doctype html><html><head><meta charset="utf-8"><style>
    body { font: 13px/1.6 var(--vscode-font-family); color: var(--vscode-foreground); padding: 32px 36px; max-width: 820px; }
    h1 { font-size: 20px; font-weight: 600; margin: 0 0 4px; } h2 { font-size: 14px; font-weight: 600; margin: 32px 0 8px; } p { margin: 0 0 20px; color: var(--vscode-descriptionForeground); }
    .list { border: 1px solid var(--vscode-panel-border); } .row { display: grid; grid-template-columns: 240px 72px 1fr auto; gap: 12px; padding: 9px 14px; align-items: center; min-height: 26px; }
    .row + .row { border-top: 1px solid var(--vscode-panel-border); } .tx { color: var(--vscode-descriptionForeground); overflow-wrap: anywhere; }
    .ok .st { color: var(--vscode-testing-iconPassed, #3fb950); } .failed .st, .restart .st { color: var(--vscode-errorForeground); } .running .st { color: var(--vscode-foreground); }
    button { padding: 5px 14px; font: inherit; color: var(--vscode-button-foreground); background: var(--vscode-button-background); border: none; cursor: pointer; } button[disabled] { opacity: .45; cursor: default; }
    .row button { padding: 2px 12px; } .ok button { visibility: hidden; } #go, #open, #restart { margin: 20px 10px 0 0; } [hidden] { display: none !important; }
    @media (max-width: 640px) { .row { grid-template-columns: 1fr auto; } .tx { grid-column: 1 / -1; } }
    details { margin-top: 20px; color: var(--vscode-descriptionForeground); } #log { white-space: pre-wrap; font: 11px/1.5 var(--vscode-editor-font-family); max-height: 220px; overflow: auto; }
  </style></head><body>
    <h1>Set up Agent Editor</h1>
    <p>This installs everything your agents need, in their own Linux box on this PC. Programs you already have stay as they are; if an older Linux setup on this PC ran the browser connection for agents, it moves here. The first run downloads about 4 GB and takes 20 to 60 minutes, longer on a slow connection. You can use the PC meanwhile; leave this window open.</p>
    <div class="list">${rows}</div><button id="go">Start setup</button><button id="restart" hidden>Restart Windows now</button><p id="note" hidden></p>
    <div id="after" hidden><h2>Sign in</h2><p>Press Sign in next to Claude Code and follow the browser page that opens. The other two can wait.</p><div class="list">${signs}</div><h2>Keys</h2><p>Copied by themselves when this PC has an older Linux setup with them.</p><div class="list">${keys}</div><button id="open">Start your first agent</button></div>
    <details><summary>Details</summary><div id="log"></div></details>
    <script>
      const api = acquireVsCodeApi(), $ = (id) => document.getElementById(id), log = $('log');
      $('go').onclick = () => { $('go').disabled = true; api.postMessage({ type: 'start' }); };
      $('restart').onclick = () => api.postMessage({ type: 'restart' });
      const since = {};   // a running row counts its minutes, so a long step does not look frozen
      const show = (id) => { const s = since[id], min = Math.floor((Date.now() - s.at) / 60000); $('s-' + id).querySelector('.tx').textContent = [s.text, min ? min + ' min' : ''].filter(Boolean).join(' · '); };
      setInterval(() => Object.keys(since).forEach(show), 5000);
      $('open').onclick = () => api.postMessage({ type: 'open' });
      document.querySelectorAll('[data-login]').forEach((b) => b.onclick = () => api.postMessage({ type: 'login', id: b.dataset.login }));
      document.querySelectorAll('[data-key]').forEach((b) => b.onclick = () => api.postMessage({ type: 'key', id: b.dataset.key }));
      const words = { ok: 'Done', failed: 'Failed', running: 'Working', restart: 'Restart' };
      window.addEventListener('message', (e) => { const m = e.data;
        if (m.type === 'step') { const r = $('s-' + m.id); r.className = 'row ' + m.status; r.querySelector('.st').textContent = words[m.status] || ''; if (m.status === 'running') { since[m.id] = { at: since[m.id] ? since[m.id].at : Date.now(), text: m.text }; show(m.id); } else { delete since[m.id]; r.querySelector('.tx').textContent = m.text || ''; } }
        if (m.type === 'log') { log.textContent = (log.textContent + m.line + '\\n').slice(-20000); log.scrollTop = log.scrollHeight; }
        if (m.type === 'busy') { $('go').disabled = true; $('restart').hidden = $('note').hidden = true; }
        if (m.type === 'end') { $('go').disabled = false; $('go').textContent = m.ok ? 'Repair' : 'Try again'; $('after').hidden = !m.ok; $('restart').hidden = !m.restart; $('note').hidden = !(m.missing || []).length; $('note').textContent = 'Not installed: ' + (m.missing || []).join(', ') + '. Everything else works. Press Repair to try again.'; }
        if (m.type === 'signed') m.ids.forEach((id) => { const r = $('l-' + id); r.className = 'row ok'; r.querySelector('.st').textContent = 'Done'; });
      });
      api.postMessage({ type: 'ready' });
    </script></body></html>`;
}

async function signed() { const r = await box(CHECK); post({ type: 'signed', ids: r.out.split(/\s+/).filter((x) => [...SIGN_IN, ...KEYS].some(([id]) => id === x)) }); }

async function setup(ext) {
  if (running) return;
  running = true; post({ type: 'busy' });
  const logFile = path.join(DATA, 'setup.log'); fs.mkdirSync(DATA, { recursive: true }); fs.writeFileSync(logFile, '');
  const log = (line) => { fs.appendFile(logFile, line + '\n', () => {}); post({ type: 'log', line }); };
  const asked = ext.globalState.get('restart');   // when setup asked for a restart
  const restarted = !!asked && os.uptime() * 1000 < Date.now() - asked;   // Windows started after that
  await ext.globalState.update('unfinished', true);   // closing the window midway: the next start goes on
  const ctx = { ...BOX, restarted, appDir: path.dirname(process.execPath), payloadDir: PAYLOAD, dataDir: DATA, settingsDir: SETTINGS, log,
    progress: (id, text) => post({ type: 'step', id, status: 'running', text }) };
  let result = { ok: false };
  try {
    result = await runSetup(ctx, (id, status, text, detail) => { log(`== ${id}: ${status} ${text || ''}`); if (status === 'failed' && detail) log(detail); post({ type: 'step', id, status, text }); });
    if (result.ok) fs.writeFileSync(DONE, JSON.stringify({ version: BOX.version, desktop: ctx.desktop }));
    await ext.globalState.update('restart', result.restart ? Date.now() : 0); await ext.globalState.update('unfinished', false);
  } finally { running = false; last = result; post({ type: 'end', ok: result.ok, restart: !!result.restart, missing: result.missing }); }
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
    if (m.type === 'key') addKey(m.id);
    if (m.type === 'restart') vscode.window.showWarningMessage('Restart Windows now?', { modal: true, detail: 'Save your work in other programs first. Setup continues when you open Agent Editor again.' }, 'Restart')
      .then((pick) => { if (pick === 'Restart') run('shutdown.exe', ['/r', '/t', '0']); });   // no /f: a program with unsaved work can still stop it
    // The tabs of a window are remembered per folder, so the window opens on the Desktop folder.
    if (m.type === 'open') { const d = done(); if (!vscode.workspace.workspaceFolders && d && d.desktop) ext.globalState.update('firstAgent', true).then(() => vscode.commands.executeCommand('vscode.openFolder', vscode.Uri.file(d.desktop), { forceReuseWindow: true })); else { panel.dispose(); firstAgent(); } }
  });
  panel.webview.html = html();
}

async function addKey(id) {
  const [, title, , name] = KEYS.find(([k]) => k === id);
  const key = ((await vscode.window.showInputBox({ title: `${title}: paste the key`, password: true, ignoreFocusOut: true, validateInput: (v) => (/^[\x21-\x7e]*$/.test(v.trim()) ? null : 'A key has no spaces.') })) || '').trim();
  if (!key) return;
  const r = await new Promise((resolve) => {   // over standard input: a key never shows in a command line
    const c = require('child_process').spawn('wsl.exe', ['-d', BOX.distro, '--cd', '~', '-e', 'python3', '-c',
      `import os,sys;os.umask(0o077);os.makedirs('.config/api-keys',exist_ok=True);import shlex;open('.config/api-keys/${id}.env','w').write('${name}='+shlex.quote(sys.stdin.read().strip())+chr(10))`], { windowsHide: true });
    c.on('error', () => resolve(1)); c.on('close', resolve); c.stdin.end(key);
  });
  if (r) vscode.window.showErrorMessage(`${title}: the key could not be saved.`); else signed();
}

// A new terminal is the agent menu (the editor's default terminal profile).
const firstAgent = () => vscode.commands.executeCommand('workbench.action.createTerminalEditor');

function activate(ext) {
  if (ext.globalState.get('firstAgent')) ext.globalState.update('firstAgent', false).then(firstAgent);
  ext.subscriptions.push(vscode.commands.registerCommand('agentEditor.setup', () => open(ext, false)),
    vscode.window.onDidCloseTerminal((t) => { if (t.name.startsWith('Sign in: ')) signed(); }));
  const d = done();
  if (!d) open(ext, !!(ext.globalState.get('restart') || ext.globalState.get('unfinished')));   // after the Windows restart a first WSL install needs, setup goes on by itself
  else if (d.version !== BOX.version) open(ext, true);   // a newer app was installed over this one: bring the Linux side along
}

module.exports = { activate, deactivate() {} };

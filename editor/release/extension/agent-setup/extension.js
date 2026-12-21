// Agent Editor Setup: first-run setup of the Linux side, a "New agent" button, a plain message
// when something is missing, the package kept in step with the app, and patch notes after an update.
const vscode = require('vscode');
const cp = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { STEPS, runSetup, run, toWsl } = require('./setup');

const APP_DIR = path.dirname(process.execPath);                         // ...\Programs\Agent Editor
const PAYLOAD_DIR = path.join(vscode.env.appRoot, 'agent-payload');     // payload.tgz, install.sh, provision-root.sh, VERSION, PATCH_NOTES.md
const STATE_DIR = path.join(os.homedir(), '.claude');
const APP_ID = vscode.env.appName.replace(/[^A-Za-z0-9]/g, '');         // AgentEditor
const cfg = () => vscode.workspace.getConfiguration('agentEditor');
const distro = () => String(cfg().get('wslDistro') || '');
const distroArgs = () => (distro() ? ['-d', distro()] : []);

// Runs a bash login script in the agents' distro: { code, out }. code -1 = wsl.exe could not run,
// -2 = timed out.
const wsl = (script, args = [], timeout = 30000) => run('wsl.exe', [...distroArgs(), '-e', 'bash', '-lc', script, 'bash', ...args], { timeout });

const CHECK = 'for c in tmux agent-spawn claude codex; do if command -v "$c" >/dev/null 2>&1; then echo "$c=ok"; else echo "$c=missing"; fi; done; ' +
  'if command -v claude >/dev/null 2>&1 && claude auth status >/dev/null 2>&1; then echo "claude-login=ok"; else echo "claude-login=missing"; fi; ' +
  'echo "payload=$(cat "$HOME/.local/share/agent-editor/current/VERSION" 2>/dev/null)"';

async function check() {
  // No distro chosen yet: setup has never finished here. Do not touch wsl.exe (it may be the install stub).
  if (!distro()) return { ready: false, problem: 'Setup has not run yet.', state: {} };
  const r = await wsl(CHECK, [], 20000);
  if (r.code < 0 || !/tmux=/.test(r.out)) {
    return { ready: false, problem: r.code === -2 ? 'The Linux box did not answer in 20 seconds.' : 'The Linux box is missing or WSL is not running.', detail: r.out, state: {} };
  }
  const state = Object.fromEntries(r.out.split(/\r?\n/).filter((l) => l.includes('=')).map((l) => { const i = l.indexOf('='); return [l.slice(0, i).trim(), l.slice(i + 1).trim()]; }));
  const problem = state.tmux !== 'ok' ? 'tmux is missing in the Linux box.'
    : state['agent-spawn'] !== 'ok' ? 'The Agent Editor tools are not installed in the Linux box.'
    : null;
  return { ready: !problem, problem, state };
}

async function newAgent(kind) {
  const c = await check();
  if (!c.ready) {
    const pick = await vscode.window.showWarningMessage(`Cannot start an agent yet: ${c.problem}`, 'Open setup');
    if (pick) openSetup();
    return;
  }
  if (c.state[kind] !== 'ok') {
    const pick = await vscode.window.showWarningMessage(`${kind === 'claude' ? 'Claude Code' : 'Codex'} is not installed in the Linux box.`, 'Open setup');
    if (pick) openSetup();
    return;
  }
  const folder = vscode.workspace.workspaceFolders && vscode.workspace.workspaceFolders[0];
  const dir = folder && folder.uri.scheme === 'file' ? folder.uri.fsPath : '';
  // $1 = agent kind, $2 = Windows folder (may be empty: start in the Linux home).
  const script = 'd="$HOME"; if [ -n "$2" ]; then w=$(wslpath -u "$2" 2>/dev/null) && [ -d "$w" ] && d="$w"; fi; agent-spawn "$1" "$d" --no-wait 2>&1';
  const r = await wsl(script, [kind, dir], 60000);
  if (r.code !== 0) return vscode.window.showErrorMessage(`The agent did not start (exit ${r.code}): ${r.out.trim().split(/\r?\n/).pop() || 'no output'}`);
  if (kind === 'claude' && c.state['claude-login'] !== 'ok') {
    vscode.window.showInformationMessage('Claude Code is not signed in yet. Follow the sign-in steps in the new tab.');
  }
}

// ---- setup screen -------------------------------------------------------------------------
let panel;
let running = false;

function setupHtml() {
  const rows = STEPS.map((s, i) => `<div class="row" id="s-${s.id}"><span class="n">${String(i + 1).padStart(2, '0')}</span><span class="t">${s.title}</span><span class="st"></span><span class="tx"></span></div>`).join('');
  return `<!doctype html><html><head><meta charset="utf-8"><style>
    body { font: 13px/1.6 var(--vscode-editor-font-family, monospace); color: var(--vscode-foreground); padding: 28px 34px; max-width: 760px; }
    h1 { font-size: 18px; font-weight: 600; margin: 0 0 4px; } p { margin: 0 0 18px; opacity: .75; }
    .row { display: grid; grid-template-columns: 30px 260px 90px 1fr; gap: 10px; padding: 9px 12px; border: 1px solid var(--vscode-panel-border); border-bottom: none; align-items: baseline; }
    .row:last-of-type { border-bottom: 1px solid var(--vscode-panel-border); }
    .n { opacity: .5; } .st { font-size: 10px; letter-spacing: .8px; text-transform: uppercase; } .tx { opacity: .8; overflow-wrap: anywhere; }
    .ok .st { color: var(--vscode-testing-iconPassed, #3fb950); } .failed .st, .restart .st { color: var(--vscode-errorForeground); } .running .st { color: var(--vscode-progressBar-background); }
    button { margin: 18px 10px 0 0; padding: 6px 16px; font: inherit; color: var(--vscode-button-foreground); background: var(--vscode-button-background); border: none; cursor: pointer; }
    button[disabled] { opacity: .4; cursor: default; } #log { margin-top: 18px; white-space: pre-wrap; font-size: 11px; opacity: .6; max-height: 180px; overflow: auto; }
  </style></head><body>
    <h1>Set up Agent Editor</h1>
    <p>Your agents run in a small Linux box on this PC. This installs it once. Nothing outside that box is changed, and you can run this again any time to repair it.</p>
    ${rows}
    <button id="go">Start setup</button><button id="agent" disabled>Start your first agent</button>
    <div id="log"></div>
    <script>
      const api = acquireVsCodeApi(); const go = document.getElementById('go'); const agent = document.getElementById('agent'); const log = document.getElementById('log');
      go.onclick = () => { go.disabled = true; api.postMessage({ type: 'start' }); };
      agent.onclick = () => api.postMessage({ type: 'agent' });
      window.addEventListener('message', (e) => { const m = e.data;
        if (m.type === 'step') { const r = document.getElementById('s-' + m.id); r.className = 'row ' + m.status; r.querySelector('.st').textContent = { ok: 'done', failed: 'failed', running: 'working', restart: 'restart' }[m.status] || ''; r.querySelector('.tx').textContent = m.text || ''; }
        if (m.type === 'log') { log.textContent = (log.textContent + m.line + '\\n').slice(-4000); log.scrollTop = log.scrollHeight; }
        if (m.type === 'end') { go.disabled = false; go.textContent = m.ok ? 'Run again (repair)' : 'Retry'; agent.disabled = !m.ok; }
      });
      api.postMessage({ type: 'ready' });
    </script></body></html>`;
}

function context0() {
  const user = (os.userInfo().username || '').toLowerCase().replace(/[^a-z0-9]/g, '').replace(/^[0-9]+/, '').slice(0, 24) || 'agent';
  return {
    distro: distro() || APP_ID, linuxUser: user, appDir: APP_DIR, payloadDir: PAYLOAD_DIR, stateDir: STATE_DIR,
    dataDir: path.join(process.env.LOCALAPPDATA || path.join(os.homedir(), 'AppData', 'Local'), APP_ID),
  };
}

async function startSetup(ext) {
  if (running) return;
  running = true;
  const post = (m) => panel && panel.webview.postMessage(m);
  const ctx = { ...context0(), log: (line) => post({ type: 'log', line }), progress: (text) => post({ type: 'step', id: 'box', status: 'running', text }) };
  let result;
  try {
    result = await runSetup(ctx, (id, status, text) => post({ type: 'step', id, status, text }));
    if (result.ok) await cfg().update('wslDistro', ctx.distro, vscode.ConfigurationTarget.Global);
    await ext.globalState.update('setup', { ok: result.ok, step: result.step || null, restart: !!result.restart, at: Date.now() });
  } finally { running = false; }
  post({ type: 'end', ok: result.ok });
}

function openSetup(ext, autostart) {
  if (panel) { panel.reveal(); return; }
  panel = vscode.window.createWebviewPanel('agentEditorSetup', 'Agent Editor Setup', vscode.ViewColumn.Active, { enableScripts: true, retainContextWhenHidden: true });
  panel.webview.html = setupHtml();
  panel.onDidDispose(() => { panel = undefined; });
  panel.webview.onDidReceiveMessage((m) => {
    if (m.type === 'start' || (m.type === 'ready' && autostart)) startSetup(ext);
    if (m.type === 'agent') newAgent('claude');
  });
}

// ---- keep the Linux package in step with the app, and show patch notes after an update ------
async function syncPayload(c) {
  let shipped = '';
  try { shipped = fs.readFileSync(path.join(PAYLOAD_DIR, 'VERSION'), 'utf8').trim(); } catch { return; }
  if (!shipped || c.state.payload === shipped) return;
  const r = await run('wsl.exe', [...distroArgs(), '--', 'env', `AGENT_EDITOR_STATE_DIR=${toWsl(STATE_DIR)}`, 'bash',
    toWsl(path.join(PAYLOAD_DIR, 'install.sh')), toWsl(path.join(PAYLOAD_DIR, 'payload.tgz')), APP_DIR], { timeout: 300000 });
  if (r.code !== 0) vscode.window.showWarningMessage('Agent Editor could not update its tools in the Linux box. Run "Agent Editor: Setup" to repair.');
}

function patchNotes(ext, force) {
  const file = path.join(PAYLOAD_DIR, 'PATCH_NOTES.md');
  const last = ext.globalState.get('version');
  ext.globalState.update('version', vscode.version);
  if (!fs.existsSync(file) || (!force && (!last || last === vscode.version))) return;
  vscode.commands.executeCommand('markdown.showPreview', vscode.Uri.file(file));
}

async function activate(ext) {
  const open = (auto) => openSetup(ext, auto);
  ext.subscriptions.push(
    vscode.commands.registerCommand('agentEditor.newClaudeAgent', () => newAgent('claude')),
    vscode.commands.registerCommand('agentEditor.newCodexAgent', () => newAgent('codex')),
    vscode.commands.registerCommand('agentEditor.setup', () => open(false)),
    vscode.commands.registerCommand('agentEditor.patchNotes', () => patchNotes(ext, true)),
    vscode.commands.registerCommand('agentEditor.checkSetup', async () => {
      const c = await check();
      const rows = Object.entries(c.state).map(([k, v]) => `${k}: ${v || 'missing'}`).join(' · ');
      (c.ready ? vscode.window.showInformationMessage : vscode.window.showWarningMessage)(c.ready ? `Agent Editor setup is ready. ${rows}` : `Agent Editor setup: ${c.problem}`);
      return c;
    }),
  );
  const item = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 100);
  item.text = '$(add) New agent';
  item.tooltip = 'Start a new Claude agent in its own tab';
  item.command = 'agentEditor.newClaudeAgent';
  item.show();
  ext.subscriptions.push(item);

  const c = await check();
  if (!c.ready) {
    // After the Windows restart that a first WSL install needs, setup carries on by itself.
    const saved = ext.globalState.get('setup');
    open(!!(saved && saved.restart));
  } else {
    syncPayload(c);
    patchNotes(ext, false);
  }
}

module.exports = { activate, deactivate() {} };

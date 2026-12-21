// Loader. The tab logic lives in core.js. When core.js changes on disk, every open VS Code
// window reloads it in place within a few seconds, so an update never needs
// "Developer: Reload Window" (The user, 2026-10-25: a window on old code kept taking new-tab
// requests and opening tabs where the user could not see them).
// Only a change to this loader itself needs one reload.
const fs = require('fs');
const path = require('path');

const CORE = path.join(__dirname, 'core.js');
const CHECK_MS = 2000;
let core = null, subs = [], stamp = 0;

function load() {
  const hot = !!core;
  if (core) {
    try { core.deactivate && core.deactivate({ hot: true }); } catch {}
    for (const s of subs.splice(0)) { try { s.dispose(); } catch {} }
  }
  delete require.cache[require.resolve(CORE)];
  core = require(CORE);
  core.activate({ subscriptions: subs, hot });
}

function activate(context) {
  stamp = fs.statSync(CORE).mtimeMs;
  load();
  const timer = setInterval(() => {
    let m;
    try { m = fs.statSync(CORE).mtimeMs; } catch { return; }
    if (m === stamp) return;
    stamp = m;
    try { load(); } catch (err) {
      require('vscode').window.showErrorMessage(`Agent Tabs: core.js reload failed: ${err.message}`);
    }
  }, CHECK_MS);
  context.subscriptions.push({ dispose: () => clearInterval(timer) });
  context.subscriptions.push({ dispose: () => { for (const s of subs.splice(0)) { try { s.dispose(); } catch {} } } });
}

function deactivate() {
  try { core && core.deactivate && core.deactivate(); } catch {}
}

module.exports = { activate, deactivate };

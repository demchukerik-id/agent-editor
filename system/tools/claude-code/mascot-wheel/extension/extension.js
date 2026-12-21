// Mascot Wheel: the workbench's wheel (99-mascot-wheel.patch, mascotWheel.contribution.ts) calls these commands to
// read and change the agent in a terminal tab. get and apply run wheel.py once each in WSL, only once a drag has
// opened the wheel; nothing runs while it is closed.
//   mascotWheel.get(tab)             the agent's pin fields, free names, sublines from its work
//   mascotWheel.voices()             the voice pool (voices.json beside this file: 700 English library voices)
//   mascotWheel.apply(tab, change)   { name, version, subline, color, mascot, voice: { id, name } }, any of them
const vscode = require('vscode');
const cp = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const wslPath = p => {
  const m = /^([A-Za-z]):[\\/](.*)$/.exec(p);
  return m ? `/mnt/${m[1].toLowerCase()}/${m[2].replace(/\\/g, '/')}` : p;
};
const SCRIPT = wslPath(path.join(__dirname, 'wheel.py'));
const INDEX = wslPath(path.join(os.homedir(), '.claude', 'agent-files', 'index.json'));

// One wheel.py run in the distro Agent Editor is set to (agentEditor.wslDistro, else WSL's default); resolves to its
// JSON, or { ok: false, error } when it could not run or printed none.
function wheel(...args) {
  const distro = vscode.workspace.getConfiguration('agentEditor').get('wslDistro');
  return new Promise(resolve => {
    try {
      cp.execFile('wsl.exe', [...(distro ? ['-d', String(distro)] : []), '-e', 'python3', '-I', SCRIPT, ...args], { timeout: 45000, windowsHide: true }, (err, out) => {
        try { resolve(JSON.parse(out)); } catch { resolve({ ok: false, error: err ? err.message : 'wheel.py printed nothing' }); }
      });
    } catch (err) {
      resolve({ ok: false, error: err.message });   // wsl.exe could not start
    }
  });
}

let voices;
function activate(context) {
  const reg = (id, fn) => context.subscriptions.push(vscode.commands.registerCommand(id, fn));
  reg('mascotWheel.get', tab => wheel('get', String(tab), INDEX));
  reg('mascotWheel.voices', () => (voices ||= JSON.parse(fs.readFileSync(path.join(__dirname, 'voices.json'), 'utf8'))));
  reg('mascotWheel.apply', (tab, change) => wheel('apply', String(tab), JSON.stringify(change || {}), INDEX));
}

module.exports = { activate, deactivate() {} };

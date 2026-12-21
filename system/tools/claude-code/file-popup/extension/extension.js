// File Popup: Ctrl+click a file name an agent shows in its terminal (Read(src/x.ts), notes.md,
// ~/a/b.json, /mnt/c/...) and the file opens in the editor's floating window.
// The editor's own link detection already handles Windows paths (C:\...); this adds the names it
// cannot resolve, because inside tmux it knows only the terminal's start folder, not the agent's.
// A click runs resolve.py in WSL, which looks the name up in the agent's folder and transcript.
const vscode = require('vscode');
const fs = require('fs');
const path = require('path');
const { execFile } = require('child_process');

const PATHISH = /[\w.~@+\/-]+(?::\d+(?::\d+)?)?/g;      // runs of path characters, with an optional :line:col
const EXT = /\.[A-Za-z][A-Za-z0-9]{0,9}$/;
// A bare name (no "/") is a file only with a known extension, so console.log, os.path and claude.ai stay plain text.
const KNOWN = new Set(('md txt json jsonl js mjs cjs ts tsx jsx py sh bash zsh ps1 bat cmd css scss html htm xml svg png jpg jpeg ' +
  'gif webp ico bmp pdf mp4 mov webm mp3 wav yml yaml toml ini cfg conf env lock csv tsv log sql rs go java kt swift c h cc cpp hpp ' +
  'cs rb php lua r vue svelte ipynb patch diff gitignore dockerfile makefile').split(' '));
const REF = /\[(?:Image #?|Recording )\d+\]/g;          // [Image #3] pasted pictures, [Image 2] / [Recording 1] from the screen tools
const MODAL_GROUP = -4;                                   // the editor's floating (modal) editor group

// The name candidates in one terminal line, as [start, text] pairs.
function candidates(line) {
  const out = [];
  for (const m of line.matchAll(REF)) out.push([m.index, m[0]]);
  for (const m of line.matchAll(PATHISH)) {
    let text = m[0].replace(/[.,:;]+$/, '');
    const start = m.index;
    const before = line[start - 1];
    if (before === '\\' || before === ':') continue;      // part of C:\... or a URL: the editor's own links
    const bare = text.replace(/:\d+(?::\d+)?$/, '');
    if (bare.length < 4 || bare.includes('//')) continue;
    if (bare.includes('@') && !bare.includes('/')) continue;  // e-mail addresses
    if (!EXT.test(bare) && !/^(~|\/)/.test(bare)) continue;  // needs an extension, or is an absolute path
    if (!EXT.test(bare) && bare.split('/').filter(Boolean).length < 2) continue;  // a lone "/x" is not a path
    if (!bare.includes('/') && !KNOWN.has(bare.slice(bare.lastIndexOf('.') + 1).toLowerCase())) continue;
    out.push([start, text]);
  }
  return out;
}

// The script's Windows path is turned into its WSL path inside WSL ($0); session and name are plain arguments, no shell
// parsing of them. A cold WSL start can take several seconds.
function resolve(script, session, name) {
  return new Promise(done => {
    execFile('wsl.exe', ['-e', 'sh', '-c', 'exec python3 -I "$(wslpath -u "$0")" "$@"', script, session, name],
      { timeout: 20000, windowsHide: true }, (err, stdout) => done(err ? '' : String(stdout).trim()));
  });
}

// [Image #3] pasted in this window: the editor knows its file, also before the message is sent.
async function pastedPicture(session, name) {
  const n = /^\[Image #(\d+)\]$/.exec(name);
  try {
    const file = n && await vscode.commands.executeCommand('agentEditor.pastedPicture', session, +n[1]);
    return file && fs.existsSync(file) ? file : '';
  } catch { return ''; }   // an editor without the command
}

async function open(file, suffix, session) {
  const uri = vscode.Uri.file(file);
  const [, row, col] = /^:?(\d+)?(?::(\d+))?$/.exec(suffix || '') || [];
  // Agent Editor's file panel first: a card over the editor, docked under this agent's pin note (a picture next to
  // the click); code scrolls to the line. Without it, the floating window as before.
  try {
    if (await vscode.commands.executeCommand('agentEditor.filePanel.open', file, session, row ? +row : undefined)) return;
  } catch {}
  const options = { pinned: true, modal: { floating: true } };
  if (row) options.selection = { startLineNumber: +row, startColumn: +(col || 1) };
  try {
    await vscode.commands.executeCommand('_workbench.open', uri, [MODAL_GROUP, options]);
  } catch {
    await vscode.commands.executeCommand('vscode.open', uri);  // an editor without the floating window
  }
}

function activate(context) {
  const script = path.join(context.extensionPath, 'resolve.py');
  let latest = 0;   // only the newest click opens a file, however the lookups finish
  context.subscriptions.push(vscode.window.registerTerminalLinkProvider({
    provideTerminalLinks(ctx) {
      return candidates(ctx.line).map(([startIndex, text]) => ({
        startIndex, length: text.length, tooltip: 'Open in the file panel', text, terminal: ctx.terminal,
      }));
    },
    async handleTerminalLink(link) {
      const suffix = link.text.startsWith('[') ? '' : (/:\d+(?::\d+)?$/.exec(link.text) || [''])[0];
      const name = link.text.slice(0, link.text.length - suffix.length);
      const click = ++latest;
      // agent-tabs names each tab's terminal after its tmux session; the shown title can change later
      const session = (link.terminal.creationOptions && link.terminal.creationOptions.name) || link.terminal.name;
      const file = await pastedPicture(session, name) || await resolve(script, session, name);
      if (click !== latest) return;
      if (file) await open(file, suffix, session);
      else vscode.window.setStatusBarMessage(`File Popup: no file found for ${name}`, 4000);
    },
  }));
}

module.exports = { activate, deactivate() {}, candidates };

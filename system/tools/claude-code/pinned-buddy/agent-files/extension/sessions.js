// Agent Sessions: a sidebar view of each named chat's day: minutes worked, tokens used and
// how full its context is. The WSL `agent-files` index run writes one file per day to
// %USERPROFILE%\.claude\agent-files\sessions\<YYYY-MM-DD>.json after every reply; this view
// reads only the day picked and redraws when that file changes. Nothing runs while idle.
const fs = require('fs');
const path = require('path');
// agent-voice's player folder: %TEMP%\agent-voice, the same TEMP for this Windows process and the player.
const VOICE_PAUSED = path.join(process.env.TEMP || require('os').tmpdir(), 'agent-voice', 'paused');

function localDay(date = new Date()) {
  const p = n => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${p(date.getMonth() + 1)}-${p(date.getDate())}`;
}

// Open an agent's chat as a tab in editor group `column`, which is the active group. A running
// agent's tab moves there, or opens there; an ended chat is resumed there (WSL agent-drop decides
// which and prints it). ids: the agent's chats; the one whose transcript changed last is its
// current one.
function openChat(ids, name, column, landed) {
  const vscode = require('vscode');
  ids = ids.filter(id => /^[0-9a-f-]{8,}$/i.test(id));
  if (!ids.length || !/^[\w .-]*$/.test(name)) return;
  const pick = 'n="$1"; shift; f=$(for i in "$@"; do ls "$HOME"/.claude/projects/*/"$i".jsonl 2>/dev/null; done | xargs -r ls -t 2>/dev/null | head -1); '
    + 'id=$(basename "${f:-$1}" .jsonl); "$HOME/.local/bin/agent-drop" "$id" "$n"';
  const place = landed && typeof landed === 'object' && /^[\w .:-]{1,80}$/.test(landed.target || '') && /^(left|right|top|bottom)$/.test(landed.side || '')
    ? ['env', 'AGENT_TAB_TARGET=' + landed.target, 'AGENT_TAB_SIDE=' + landed.side] : [];
  require('child_process').execFile('wsl.exe', ['-e', ...place, 'sh', '-c', pick, 'sh', name, ...ids],
    { windowsHide: true, timeout: 30000 }, async (err, out) => {
      const line = String(out || '').trim(), what = line.split(' ')[0], session = line.slice(what.length + 1);
      // A running agent's tab ('tab') is moved by the workbench itself (agent-drop.js): beside the window it was
      // dropped on, with the editor's own split, so no window holds two agents (moving it into the group by its
      // column number hid it behind another agent's tab, 2026-11-29). 'opened' and 'resumed' open in the focused
      // window, and agent-drop.js then moves that tab beside it the same way.
      void what; void session; void column;
    });
}

// A row dropped on an editor group (see agent-drop.js in the workbench): that group is active
// 250 ms later.
// landed: where the workbench put it ({ target: the agent tab of the window it was dropped on, side }), so the
// reopened agent's tab opens straight into a new window on that side of it.
function dropAgent(msg, landed) {
  setTimeout(() => openChat([msg.id || ''], msg.name || '', require('vscode').window.tabGroups.activeTabGroup.viewColumn, landed), 250);
}

// Each agent's voice loudness lives in agent-voice's config (WSL): `voice volume [NAME LEVEL]`.
function voiceVolume(args, done = () => {}) {
  require('child_process').execFile('wsl.exe', ['-e', 'sh', '-c', '"$HOME/.local/bin/voice" volume "$@"', 'sh', ...args],
    { windowsHide: true, timeout: 15000 }, (err, out) => done(out));
}

// The card's drag sets one agent's level.
function setVolume(msg) {
  if (/^[\w .-]+$/.test(msg.name || '') && msg.value >= 0 && msg.value <= 100) voiceVolume([msg.name, String(Math.round(msg.value))]);
}

class SessionsView {
  constructor(dir) {
    this.dir = path.join(dir, 'sessions');
    this.day = localDay();
    this.view = undefined;
    this.asks = {};
  }

  // The agent whose row is at a screen point (a voice dropped there from the Voice Library), or ''.
  agentAt(sx, sy) {
    if (!this.view) return Promise.resolve('');
    const req = String(Date.now() + Math.random());
    return new Promise(resolve => {
      const done = agent => { delete this.asks[req]; resolve(agent); };
      this.asks[req] = done;
      this.view.webview.postMessage({ type: 'agentAt', req, sx, sy });
      setTimeout(() => this.asks[req] && done(''), 1500);
    });
  }

  resolveWebviewView(view) {
    this.view = view;
    view.webview.options = { enableScripts: true };
    view.webview.html = html(view.webview, this.day);
    view.webview.onDidReceiveMessage(msg => {
      // The picked day shows beside the view's title, only when it is not today.
      if (msg.type === 'label') return void (view.description = msg.text);
      if (msg.type === 'drop') return void dropAgent(msg);
      // The row's carry (see the webview script): every position goes to the workbench, which draws the mascot and on a
      // drop moves the agent's tab beside the window under it; a drop on a window also opens or resumes it there.
      if (msg.type === 'carry') return void require('vscode').commands.executeCommand('agentEditor.carry', msg)
        .then(landed => { if (msg.phase === 'drop' && landed) dropAgent(msg, landed); }, () => { if (msg.phase === 'drop') dropAgent(msg); });
      if (msg.type === 'volume') return void setVolume(msg);
      if (msg.type === 'agentAt') return void (this.asks[msg.req] && this.asks[msg.req](msg.agent || ''));
      if (msg.type === 'voice') return void require('vscode').commands.executeCommand('voiceLibrary.assign', msg.agent, msg.id, msg.name);
      if (msg.type === 'voicePause') return void this.pauseVoices(!!msg.on);
      if (msg.type === 'day' && /^\d{4}-\d{2}-\d{2}$/.test(msg.day)) this.day = msg.day;
      this.send();
    });
    view.onDidChangeVisibility(() => view.visible && this.send());
  }

  // The title bar's calendar button opens or closes the calendar.
  toggleCalendar() {
    if (this.view) this.view.webview.postMessage({ type: 'cal' });
  }

  // The picked day's rows, and the days that have a file, for the calendar's dots.
  send() {
    if (!this.view) return;
    fs.readdir(this.dir, (_, names = []) => {
      const days = names.filter(n => /^\d{4}-\d{2}-\d{2}\.json$/.test(n)).map(n => n.slice(0, 10));
      let mascots = {};
      try {
        mascots = JSON.parse(fs.readFileSync(path.join(this.dir, 'mascots.json'), 'utf8'));
      } catch {}
      // Each agent's latest audit (agent-audit): complete and clean percentages, keyed by
      // the agent's name and version as the rows show it.
      let audits = {};
      try {
        audits = JSON.parse(fs.readFileSync(path.join(path.dirname(this.dir), 'audits.json'), 'utf8')).agents || {};
      } catch {}
      fs.readFile(path.join(this.dir, `${this.day}.json`), 'utf8', (err, text) => {
        let data = { date: this.day, sessions: [] };
        if (!err) {
          try {
            data = JSON.parse(text);
          } catch {
            return; // a file mid-write; the watcher calls again once it is whole
          }
        }
        this.view && this.view.webview.postMessage({ type: 'data', data, days, mascots, audits });
        this.sendSpeaking();
        this.sendVolumes();
      });
    });
  }

  // The voice volumes, read from WSL at most once a minute (the card's own drags update it locally).
  sendVolumes() {
    if (Date.now() - (this.volumesAt || 0) < 60000) return;
    this.volumesAt = Date.now();
    voiceVolume([], out => {
      let volumes;
      try { volumes = JSON.parse(out); } catch { return; }
      this.view && this.view.webview.postMessage({ type: 'volumes', volumes });
    });
  }

  // Who is speaking now: agent-voice writes {agent, session} to this file while a clip plays and deletes it after.
  // The header shows a pause button while an agent speaks, and a resume button while the voices are paused.
  sendSpeaking() {
    let who = null;
    try {
      who = JSON.parse(fs.readFileSync(path.join(path.dirname(this.dir), 'agent-voice-speaking.json'), 'utf8'));
      // The Windows player's clock: sound coming out now, and when the clip's start played (2026-11-20).
      const clock = JSON.parse(fs.readFileSync(path.join(path.dirname(this.dir), 'agent-voice-clock.json'), 'utf8'));
      who.playing = !!clock.playing;
      if (clock.playing) who.t = clock.t0;
    } catch {}
    this.view && this.view.webview.postMessage({ type: 'speaking', who });
    this.sendPaused();
  }

  // The user's pause for every agent's voice (2026-11-19): a click on the speaking agent's voice bars. agent-voice's
  // Windows player holds each clip, mid-word, while this file exists, as it does for dictation; the bars stay, still,
  // until the next click. `agent-voice pause|resume` writes the same file.
  sendPaused() {
    this.view && this.view.webview.postMessage({ type: 'paused', paused: fs.existsSync(VOICE_PAUSED) });
  }

  pauseVoices(on) {
    try {
      if (on) { fs.mkdirSync(path.dirname(VOICE_PAUSED), { recursive: true }); fs.writeFileSync(VOICE_PAUSED, ''); }
      else fs.rmSync(VOICE_PAUSED, { force: true });
    } catch {}
    this.sendPaused();
  }

  // Redraws when the shown day's file changes or a new day's file appears.
  watch() {
    fs.mkdirSync(this.dir, { recursive: true });
    let timer;
    const watcher = fs.watch(this.dir, (event, file) => {
      if (file && file !== `${this.day}.json` && file !== 'mascots.json' && event !== 'rename') return;
      clearTimeout(timer);
      timer = setTimeout(() => this.send(), 150);
    });
    // A new audit redraws the cards; agent-voice's speaking file only moves the voice animation.
    const audits = fs.watch(path.dirname(this.dir), (_, file) => {
      if (file === 'agent-voice-speaking.json' || file === 'agent-voice-clock.json') return this.sendSpeaking();
      if (file !== 'audits.json') return;
      clearTimeout(timer);
      timer = setTimeout(() => this.send(), 150);
    });
    // A pause set or cleared from a terminal updates the header too.
    let voice = { close() {} };
    try {
      fs.mkdirSync(path.dirname(VOICE_PAUSED), { recursive: true });
      voice = fs.watch(path.dirname(VOICE_PAUSED), (_, file) => file === 'paused' && this.sendPaused());
      voice.on('error', () => {});
    } catch {}
    return { dispose: () => { watcher.close(); audits.close(); voice.close(); } };
  }
}

// Deletions of the agents' Windows files, which the index cannot afford to check itself
// (~0.7 ms a path from WSL). Windows reports changes in the folders holding them, so this costs
// nothing until one happens. When a listed file, or anything in a listed folder, is gone, it
// names the agents in sessions/files-changed.json and starts one index run, 2 s after the last
// such event, so the view counts the deletion within seconds even while every chat is idle.
// New and changed files are left alone: an agent's own writes come with its reply's run.
class FilesWatch {
  constructor(dir, runIndex) {
    this.dir = dir;
    this.runIndex = runIndex;
    this.watchers = [];
    this.pending = new Set();
    this.timer = undefined;
  }

  // Watch again from index.json: the folders that hold each agent's Windows paths.
  load() {
    let agents = {};
    try {
      agents = JSON.parse(fs.readFileSync(path.join(this.dir, 'index.json'), 'utf8')).agents || {};
    } catch {
      return;
    }
    const claude = path.dirname(this.dir).toLowerCase(); // C:\Users\<you>\.claude never counts
    const folders = new Map(); // watched folder -> [[agent, listed path, is a folder]]
    for (const [name, agent] of Object.entries(agents)) {
      for (const e of agent.paths || []) {
        const p = e.path;
        if (!/^[A-Za-z]:\\/.test(p) || p.toLowerCase().startsWith(claude)) continue;
        const where = e.isDir ? p : path.dirname(p);
        if (!folders.has(where)) folders.set(where, []);
        folders.get(where).push([name, p, !!e.isDir]);
      }
    }
    const key = JSON.stringify([...folders.keys()].sort());
    if (key === this.key) {
      this.folders = folders;
      return;
    }
    this.key = key;
    this.folders = folders;
    this.close();
    for (const where of folders.keys()) {
      try {
        // A listed folder: everything below it; a file's folder: that folder only.
        const recursive = folders.get(where).some(([, p, isDir]) => isDir && p === where);
        const w = fs.watch(where, { recursive }, (event, file) => this.changed(where, event, file));
        w.on('error', () => w.close());
        this.watchers.push(w);
      } catch {} // a folder that is gone: the next index run drops it
    }
  }

  changed(where, event, file) {
    if (event !== 'rename') return; // created, deleted or moved; edits come with a reply
    const full = file ? path.join(where, file.toString()) : where;
    fs.access(full, err => {
      if (!err) return; // still there: created or moved in, not deleted
      for (const [name, p, isDir] of this.folders.get(where) || []) {
        const lp = p.toLowerCase(), lf = full.toLowerCase();
        if (lf === lp || (isDir && lf.startsWith(lp + '\\'))) this.pending.add(name);
      }
      if (!this.pending.size) return;
      clearTimeout(this.timer);
      this.timer = setTimeout(() => this.flush(), 2000);
    });
  }

  flush() {
    const agents = [...this.pending];
    this.pending.clear();
    const file = path.join(this.dir, 'sessions', 'files-changed.json');
    fs.writeFile(file, JSON.stringify({ agents, at: Date.now() / 1000 }), () => this.runIndex());
  }

  close() {
    this.watchers.forEach(w => w.close());
    this.watchers = [];
  }

  dispose() {
    clearTimeout(this.timer);
    this.close();
  }
}

function html(webview, day) {
  const nonce = Math.random().toString(36).slice(2);
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; media-src https:; style-src 'unsafe-inline'; script-src 'nonce-${nonce}';">
<style>${CSS}</style>
</head>
<body>
<div class="picker">
  <div id="cal" class="cal" role="dialog" hidden>
    <div class="cal-head">
      <button id="prev" class="nav" data-tip="Previous month">&#8249;</button>
      <span id="month"></span>
      <button id="next" class="nav" data-tip="Next month">&#8250;</button>
    </div>
    <div id="grid" class="grid"></div>
  </div>
</div>
<div class="totals">
  <div><b id="t-sessions">0</b><small>sessions</small></div>
  <div><b id="t-min">0m</b><small>worked</small></div>
  <div><b id="t-tok">0</b><small>tokens</small></div>
</div>
<div id="list"></div>
<div id="tip" role="tooltip" hidden></div>
<script nonce="${nonce}">${SCRIPT}</script>
</body>
</html>`;
}

const CSS = `
  /* Bracket look, Overcast palette (Death Stranding's sky grey, white type, one cyan; the user, 2026-11-27).
     Every color is a variable here, so a lighter palette is one block to swap. */
  :root { --bg: #2c3338; --bg2: #343c42; --ink: #eef2f4; --ink2: #cdd5d9; --muted: #9aa6ac; --faint: #6b777e;
    --line: rgba(230, 240, 245, .1); --line2: rgba(230, 240, 245, .18); --line3: rgba(230, 240, 245, .3);
    --accent: #7cc8ea; --accent-fill: #3f9fca; --accent-f: rgba(124, 200, 234, .09); --warn: #e6c77f; --high: #ec9a83;
    --accent2: var(--accent); --mono: var(--vscode-editor-font-family, Consolas, monospace);
    --ease: cubic-bezier(.2, .8, .2, 1); --ease-in: cubic-bezier(.5, 0, .8, .4); --ease-lock: cubic-bezier(.3, 1.5, .5, 1);
    /* four 7px corner marks drawn as backgrounds, so any box can wear them without extra elements */
    --corners: linear-gradient(var(--cc), var(--cc)) 0 0 / 7px 1px no-repeat, linear-gradient(var(--cc), var(--cc)) 0 0 / 1px 7px no-repeat,
      linear-gradient(var(--cc), var(--cc)) 100% 0 / 7px 1px no-repeat, linear-gradient(var(--cc), var(--cc)) 100% 0 / 1px 7px no-repeat,
      linear-gradient(var(--cc), var(--cc)) 0 100% / 7px 1px no-repeat, linear-gradient(var(--cc), var(--cc)) 0 100% / 1px 7px no-repeat,
      linear-gradient(var(--cc), var(--cc)) 100% 100% / 7px 1px no-repeat, linear-gradient(var(--cc), var(--cc)) 100% 100% / 1px 7px no-repeat;
    --cc: var(--line3); }
  html { background: var(--bg); }
  .drag-ghost { position: fixed; top: -200px; left: 0; display: flex; align-items: center; gap: 7px; padding: 4px 10px;
    border-radius: 6px; white-space: nowrap; font-family: var(--mono); font-size: 13px;
    color: var(--vscode-editorHoverWidget-foreground, var(--vscode-foreground));
    background: var(--vscode-editorHoverWidget-background, var(--vscode-sideBar-background));
    border: 1px solid var(--vscode-editorHoverWidget-border, var(--vscode-widget-border, transparent));
    box-shadow: 0 2px 8px var(--vscode-widget-shadow, rgba(0, 0, 0, 0.25)); }
  .drag-ghost .dot { width: 8px; height: 8px; border-radius: 50%; flex: none; }
  .drag-ghost .mascot { flex: none; image-rendering: pixelated; }
  .row.carried .pic canvas { visibility: hidden; }
  .row.carried { cursor: grabbing; }
  body { padding: 0; margin: 0; color: var(--ink); background: var(--bg); font-family: var(--vscode-font-family); font-size: 13px; }
  button { font: inherit; color: inherit; }
  .picker { position: relative; height: 4px; }
  .cal button:focus-visible { outline: 1px solid var(--accent); outline-offset: -1px; }
  .cal { position: absolute; z-index: 2; left: 10px; right: 10px; top: 2px; padding: 10px 10px 12px; color: var(--ink);
    background: var(--corners), var(--bg2); --cc: var(--accent); box-shadow: 0 0 0 1px var(--line), 0 14px 40px #0006; }
  .cal:not([hidden]) { animation: unfold 150ms steps(3, jump-none) backwards; }
  @keyframes unfold { 0%, 33% { clip-path: inset(0 0 calc(100% - 1px) 0); } 66% { clip-path: inset(0 0 50% 0); } 100% { clip-path: inset(0); } }
  .cal-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; padding-bottom: 8px;
    font-size: 10.5px; font-weight: 600; letter-spacing: .16em; text-transform: uppercase; border-bottom: 1px solid var(--line); }
  .nav { width: 24px; height: 24px; border: 0; background: none; cursor: pointer; font-size: 16px; line-height: 1; color: var(--muted); }
  .nav:hover { color: var(--accent); box-shadow: inset 0 0 0 1px var(--line2); }
  .grid button:hover { background: var(--accent-f); color: var(--accent); }
  .grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 2px; text-align: center; }
  .grid .wd { font-size: 9.5px; color: var(--faint); padding: 2px 0 4px; text-transform: uppercase; letter-spacing: .1em; }
  .grid button { position: relative; height: 26px; border: 0; background: none; cursor: pointer; color: var(--ink2);
    font-family: var(--mono); font-variant-numeric: tabular-nums; font-size: 12px; }
  .grid button.out { color: var(--muted); opacity: .5; }
  .grid button.today { box-shadow: inset 0 0 0 1px var(--line3); }
  .grid button.has::after { content: ""; position: absolute; left: 50%; bottom: 3px; width: 3px; height: 3px; margin-left: -1.5px; background: var(--accent); }
  .grid button.sel { background: var(--accent-fill); color: #fff; font-weight: 600; }
  .grid button.sel::after { background: #fff; }
  .grid button.future { opacity: .3; cursor: default; }
  .totals { display: grid; grid-template-columns: repeat(3, 1fr); margin: 6px 10px 8px; padding: 11px 0 10px; background: var(--corners); }
  .totals div { text-align: center; }
  .totals div + div { box-shadow: -1px 0 0 var(--line); }
  .totals b { display: block; margin-bottom: 6px; font-family: var(--mono); font-size: 17px; font-weight: 400; color: var(--accent);
    font-variant-numeric: tabular-nums; letter-spacing: -.01em; }
  .totals small, .empty { color: var(--muted); font-size: 9.5px; font-weight: 600; text-transform: uppercase; letter-spacing: .16em; }
  /* changed digits roll in from above (measured in film UIs: ~133 ms) */
  .roll { display: inline-block; animation: roll 133ms var(--ease) backwards; }
  @keyframes roll { from { transform: translateY(-70%); opacity: 0; } }
  .empty { display: block; padding: 18px 10px; text-align: center; }
  .row { position: relative; display: grid; grid-template-columns: 60px 1fr; align-content: center; gap: 0 10px; min-height: 40px; padding: 9px 10px 9px 20px; cursor: pointer; }
  .row + .row { box-shadow: 0 -1px 0 var(--line); }
  .row::before { content: ''; position: absolute; inset: 0; pointer-events: none; background: linear-gradient(90deg, var(--accent-f), transparent 85%);
    transform: scaleX(0); transform-origin: left; transition: transform 130ms var(--ease-in); }
  .row::after { content: ''; position: absolute; inset: 0; pointer-events: none; background: var(--corners); --cc: var(--accent); opacity: 0; transition: opacity 120ms; }
  .row:hover::before { transform: scaleX(1); transition: transform 70ms var(--ease); }
  .row:hover::after { opacity: .75; }
  .row:active::after { opacity: 1; }
  .row.closed { opacity: .5; }
  .row.closed:hover { opacity: .75; }
  .row.voice-over { box-shadow: inset 2px 0 0 var(--accent); }
  .row.voice-over::before { transform: scaleX(1); }
  .row.voice-got .pic { animation: voice-pop 760ms cubic-bezier(.34, 1.56, .64, 1); }
  .voice-fx { position: fixed; inset: 0; overflow: hidden; pointer-events: none; z-index: 40; }
  .voice-fx > * { position: absolute; opacity: 0; will-change: transform, opacity; }
  /* a wave: a soft-edged band near the rim of a circle, with a faint wash inside it */
  .voice-fx span { border-radius: 50%; transform: scale(0);
    background: radial-gradient(closest-side, rgba(70, 160, 255, .05) 0 84%, rgba(90, 175, 255, .35) 90%, rgba(150, 212, 255, .95) 94.5%, rgba(90, 175, 255, .3) 97.5%, rgba(70, 160, 255, 0) 100%);
    animation-name: voice-wave-grow, voice-wave-fade; animation-fill-mode: both;
    animation-timing-function: cubic-bezier(.16, 1, .3, 1), cubic-bezier(.4, 0, .6, 1); }
  .voice-fx i { border-radius: 50%; background: radial-gradient(closest-side, rgba(165, 220, 255, .7) 0%, rgba(80, 165, 255, .32) 45%, rgba(60, 150, 255, 0) 100%);
    animation: voice-bloom 1400ms cubic-bezier(.22, 1, .36, 1) both; }
  .voice-fx b { box-shadow: 0 0 18px 2px rgba(70, 160, 255, .6), inset 0 0 24px 2px rgba(70, 160, 255, .3);
    animation: voice-glow 2600ms cubic-bezier(.4, 0, .2, 1) both; }
  @keyframes voice-wave-grow { from { transform: scale(0); } to { transform: scale(1); } }
  @keyframes voice-wave-fade { 0% { opacity: 0; } 6% { opacity: var(--strength, 1); } 45% { opacity: calc(var(--strength, 1) * .55); } 100% { opacity: 0; } }
  @keyframes voice-bloom { 0% { transform: scale(.25); opacity: 0; } 16% { opacity: 1; } 100% { transform: scale(1.3); opacity: 0; } }
  @keyframes voice-glow { 0% { opacity: 0; } 10% { opacity: 1; } 24% { opacity: .85; } 100% { opacity: 0; } }
  @keyframes voice-pop { 0% { transform: none; } 12% { transform: translateY(1px) scale(.9); } 34% { transform: translateY(-5px) scale(1.14); } 100% { transform: none; } }
  /* Every mascot sits centered in the same 60 x 36 box (the widest is 20 pixels at 3 px, all are 5-6 rows at 6 px),
     so the column has one left edge and each mascot's middle meets the middle of its name and meter. */
  .pic { grid-row: 1 / span 2; align-self: center; width: 60px; height: 36px; display: flex; justify-content: center; align-items: center; position: relative; }
  .pic canvas { image-rendering: pixelated; }
  .pic .dot { width: 18px; height: 18px; border-radius: 3px; }
  .name { display: flex; align-items: center; gap: 6px; min-width: 0; font-family: var(--mono); }
  .name b { font-weight: 600; color: var(--ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .ver { color: var(--faint); font-family: var(--mono); font-size: 11px; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  /* Resizing works as in the Files tree beside it (Erik, 2026-11-15): the view zooms with the panel, zoom = width /
     310 px (his usual width) between 0.8 and 2.5, the same rule as agent-editor's renderer/agent-files.js. Hover
     cards stay unzoomed. Under 248 px nothing wraps: each line stays one line and is cut at the edge with "…". */
  .picker, .totals, #list { zoom: clamp(0.8, calc(100vw / 310px), 2.5); }
  .name b { flex: none; max-width: 100%; }
  .totals b, .totals small { white-space: nowrap; min-width: 0; overflow: hidden; text-overflow: ellipsis; }
  /* A quieter voice's level, after the name. */
  .name .quiet { display: inline-flex; align-items: center; gap: 3px; margin-left: auto; color: var(--muted); font-size: 10px; font-family: var(--vscode-font-family); }
  .name .quiet svg { width: 11px; height: 11px; flex: none; }
  .pct { flex: none; min-width: 30px; margin-left: 8px; text-align: right; font-family: var(--mono); font-size: 10.5px; color: var(--muted); font-variant-numeric: tabular-nums; }
  /* The crown's gold, darker on light themes and brighter on dark ones, so it reads on either. */
  .crown { font-size: 15px; line-height: 1; color: #E0A43C; }
  body.vscode-light .crown { color: #8A5A00; }
  body.vscode-high-contrast .crown, body.vscode-high-contrast-light .crown { color: var(--vscode-foreground); }
  /* Open chat: a green dot at the top-left of the picture area. Speaking now: seven bars in place of the name. */
  /* The open dot stands in its own gutter left of the box, level with the mascot's middle: it never touches a sprite. */
  .live { position: absolute; left: -12px; top: 50%; width: 5px; height: 5px; margin-top: -2.5px; background: var(--accent); animation: breathe 2.4s ease-in-out infinite; }
  @keyframes breathe { 50% { opacity: .35; } }
  body.blurred .live { animation-play-state: paused; }
  /* The bars grow and shrink by transform only (smooth, no relayout), and the group fades and scales in when the
     agent starts speaking and out when it stops. */
  .talk { display: flex; align-items: flex-end; gap: 3px; height: 14px;
    opacity: 0; transform: scale(.6); transform-origin: 100% 100%; transition: opacity .25s ease, transform .25s ease; }
  .talk.on { opacity: 1; transform: scale(1); }
  /* A click on the bars pauses every agent's voice; paused, they stand still and dim until the next click. */
  .talk { cursor: pointer; padding: 4px; margin: -4px; box-sizing: content-box; }
  .talk.paused { opacity: .45; }
  .talk.paused i { animation-play-state: paused; }
  /* Speaking looks as on the chat's header strip (the user, 2026-11-28): characters spray off the mascot on each
     syllable and a light runs along the name. The bars element stays as the speaking marker, unseen. */
  .talk { width: 0 !important; padding: 0 !important; margin: 0 !important; overflow: hidden; }
  .sparks { position: absolute; left: 0; top: -10px; pointer-events: none; z-index: 3; }
  .row.speaking .pic { cursor: pointer; }
  .name.lit b { background: linear-gradient(90deg, var(--ink) 0 38%, #ffffff 50%, var(--ink) 62% 100%) 0 0 / 260% 100%;
    -webkit-background-clip: text; background-clip: text; color: transparent; animation: lit 1.6s linear infinite; }
  @keyframes lit { from { background-position: 100% 0; } to { background-position: -60% 0; } }
  body.blurred .name.lit b { animation-play-state: paused; }
  .talk i { width: 3px; height: 16px; border-radius: 2px; background: currentColor; transform-origin: 50% 100%;
    transform: scaleY(.25); animation: talk 1.1s cubic-bezier(.45, 0, .55, 1) infinite; }
  .talk i:nth-child(2) { animation-delay: -.22s; } .talk i:nth-child(3) { animation-delay: -.44s; }
  .talk i:nth-child(4) { animation-delay: -.66s; } .talk i:nth-child(5) { animation-delay: -.88s; }
  .talk i:nth-child(6) { animation-delay: -1.1s; } .talk i:nth-child(7) { animation-delay: -1.32s; }
  /* With the clip's loudness known, the bars follow the voice (set each frame by script) instead of bouncing. */
  .talk.env i { animation: none; transition: transform 60ms linear; }
  @keyframes talk { 0%, 100% { transform: scaleY(.25); } 50% { transform: scaleY(1); } }
  .ctx { grid-column: 2; display: flex; align-items: center; margin-top: 7px; }
  .pips { display: inline-flex; gap: 3px; margin-right: 6px; }
  .pip { width: 6px; height: 6px; border: 1px solid var(--muted); box-sizing: border-box; transform: rotate(45deg) scale(.8); }
  .bar { flex: 1; display: flex; gap: 3px; height: 7px; }
  .bar i { flex: 1; background: rgba(230, 240, 245, .13); }
  .bar i.on { background: var(--accent); }
  .bar.warn i.on { background: var(--warn); } .bar.high i.on { background: var(--high); }
  .bar.high i.tip-seg { animation: blink 1.2s steps(2) infinite; }
  @keyframes blink { 50% { opacity: .3; } }
  .bar.fresh i.on { animation: seg 140ms var(--ease) backwards; animation-delay: calc(var(--k) * 18ms); }
  @keyframes seg { from { transform: scaleY(.4); background: rgba(230, 240, 245, .13); } }
  /* Hover cards, in the editor's hover colors with the Voice Library's layout: a bold name,
     muted labels, hairline dividers. One card at a time, above what the pointer is on. */
  #tip { position: fixed; z-index: 5; max-width: 250px; padding: 10px 12px; color: var(--ink);
    background: var(--corners), var(--bg2); --cc: var(--accent); box-shadow: 0 0 0 1px var(--line), 0 14px 40px #0006;
    font-size: 12px; line-height: 1.45; }
  #tip.in { animation: card-in 170ms var(--ease) backwards; }
  @keyframes card-in { 0% { clip-path: inset(0 100% 0 0); opacity: .4; } 60% { opacity: 1; } 75% { opacity: .7; } 100% { clip-path: inset(0); opacity: 1; } }
  #tip .th { display: flex; align-items: baseline; gap: 6px; margin-bottom: 6px; }
  #tip .th b { font-family: var(--mono); font-size: 13px; font-weight: 600; }
  #tip .th .ver { flex: 1; }
  #tip .st { font-size: 11px; color: var(--muted); }
  #tip dl { display: grid; grid-template-columns: 116px 1fr; gap: 3px 10px; margin: 0; } /* one label width, so every block lines up */
  #tip dt { color: var(--muted); font-size: 9.5px; font-weight: 600; letter-spacing: .14em; text-transform: uppercase; line-height: 1.9; }
  #tip dd { margin: 0; min-width: 0; overflow-wrap: anywhere; }
  #tip dd small { color: var(--muted); font-size: 11px; font-weight: 400; }
  #tip .play { display: inline-flex; align-items: center; justify-content: center; width: 20px; height: 18px; margin-left: 4px; padding: 0;
    vertical-align: middle; border: 0; border-radius: 3px; background: none; color: var(--muted); cursor: pointer; }
  #tip .play:hover, #tip .play.on { color: var(--accent2); background: var(--vscode-toolbar-hoverBackground, #8882); }
  #tip .play svg { width: 13px; height: 13px; }
  /* The voice name is a loudness slider: hold and move left or right. The line under it is the level. */
  #tip .vol { position: relative; display: inline-block; min-width: 64px; padding-bottom: 3px; cursor: ew-resize; user-select: none; vertical-align: middle; }
  #tip .vol::after { content: ''; position: absolute; left: 0; right: 0; bottom: 0; height: 2px; background: color-mix(in srgb, var(--vscode-foreground) 12%, transparent); }
  #tip .vol i { position: absolute; left: 0; bottom: 0; height: 2px; z-index: 1; background: color-mix(in srgb, var(--accent2) 70%, transparent); }
  #tip .vol small { margin-left: 6px; font-variant-numeric: tabular-nums; }
  #tip .audit { margin-top: 8px; padding-top: 7px; border-top: 1px solid var(--line); }
  #tip .th { padding-bottom: 7px; border-bottom: 1px solid var(--line); }
  #tip dd.num b, #tip .audit dd.tot { font-family: var(--mono); font-weight: 400; color: var(--accent); }
  #tip .audit dd.tot { font-weight: 600; font-variant-numeric: tabular-nums; }
  #tip dd.num b { font-weight: 600; font-variant-numeric: tabular-nums; }
  #tip .audit .prj { font-size: 11.5px; }
  #tip .audit dt.prj { padding-left: 8px; }
  #tip.small { padding: 3px 8px; white-space: nowrap; font-size: 11px; line-height: 1.5; background: var(--bg2); }
  #tip.small b { font-weight: 600; }
  #tip.small span { color: var(--muted); }
  /* MMH scrollbar: slim square bar, no arrows, clear track, a shade darker on hover;
     every state is 65% of the theme slider color, lighter than the default.
     The webview host sets scrollbar-color on html, which overrides every
     ::-webkit-scrollbar rule, so it is cleared here. */
  html { scrollbar-color: auto; }
  ::-webkit-scrollbar { width: 10px; }
  ::-webkit-scrollbar-button { display: none; width: 0; height: 0; }
  ::-webkit-scrollbar-track, ::-webkit-scrollbar-corner { background: transparent; }
  ::-webkit-scrollbar-thumb { background: color-mix(in srgb, var(--vscode-scrollbarSlider-background, #8886) 65%, transparent); border-radius: 0;
    border: 3px solid transparent; background-clip: padding-box; min-height: 40px; }
  ::-webkit-scrollbar-thumb:hover { background: color-mix(in srgb, var(--vscode-scrollbarSlider-hoverBackground, #888a) 65%, transparent); background-clip: padding-box; }
  ::-webkit-scrollbar-thumb:active { background: color-mix(in srgb, var(--vscode-scrollbarSlider-activeBackground, #888c) 65%, transparent); background-clip: padding-box; }
`;

// Runs in the webview.
const SCRIPT = `
const vscode = acquireVsCodeApi();
const cal = document.getElementById('cal');
let days = new Set();
let mascots = {}; // "<mascot> <color>": pixel rows, from sessions/mascots.json
let audits = {};  // "<name> <version>": the agent's latest audit, from audits.json
let volumes = {}; // agent name: voice loudness 0-1 (missing = 1), from agent-voice
let shown = null; // the month the calendar shows: [year, month]

const pad = n => String(n).padStart(2, '0');
const iso = (y, m, d) => y + '-' + pad(m + 1) + '-' + pad(d);
// Today by this computer's clock and time zone, so the day ends at the viewer's midnight.
const localDay = (d = new Date()) => iso(d.getFullYear(), d.getMonth(), d.getDate());
let today = localDay();
// The view follows today (and moves to the new day at midnight) unless a past day was picked.
const saved = vscode.getState();
let follow = !saved || saved.follow !== false;
let day = follow ? today : saved.day;
const parse = s => { const [y, m, d] = s.split('-').map(Number); return new Date(y, m - 1, d); };

// The calendar opens from the view's title bar; a past day's date shows beside the title.
function label() {
  vscode.postMessage({ type: 'label', text: day === today ? '' : parse(day).toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' }) });
}

function pick(next) {
  day = next;
  follow = day === today;
  vscode.setState({ day, follow });
  label();
  close();
  vscode.postMessage({ type: 'day', day });
}

function drawCal() {
  const [y, m] = shown;
  document.getElementById('month').textContent = new Date(y, m, 1).toLocaleDateString(undefined, { month: 'long', year: 'numeric' });
  const grid = document.getElementById('grid');
  grid.textContent = '';
  const first = new Date(y, m, 1);
  const lead = (first.getDay() + 6) % 7; // weeks start on Monday
  for (const w of ['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su']) {
    const e = document.createElement('div'); e.className = 'wd'; e.textContent = w; grid.appendChild(e);
  }
  for (let i = 0; i < 42; i++) {
    const d = new Date(y, m, 1 - lead + i);
    const key = iso(d.getFullYear(), d.getMonth(), d.getDate());
    const b = document.createElement('button');
    b.textContent = d.getDate();
    b.className = [d.getMonth() !== m && 'out', key === today && 'today', key === day && 'sel',
      days.has(key) && 'has', key > today && 'future'].filter(Boolean).join(' ');
    if (key > today) b.disabled = true; else b.onclick = () => pick(key);
    grid.appendChild(b);
    if (i === 34 && new Date(y, m, 1 - lead + 35).getMonth() !== m) break; // 5 weeks are enough
  }
}

function open() {
  const d = parse(day);
  shown = [d.getFullYear(), d.getMonth()];
  drawCal();
  cal.hidden = false;
}
function close() {
  cal.hidden = true;
}
document.getElementById('prev').onclick = () => { shown = shown[1] ? [shown[0], shown[1] - 1] : [shown[0] - 1, 11]; drawCal(); };
document.getElementById('next').onclick = () => { shown = shown[1] < 11 ? [shown[0], shown[1] + 1] : [shown[0] + 1, 0]; drawCal(); };
document.addEventListener('mousedown', e => { if (!cal.hidden && !e.target.closest('.picker')) close(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') close(); });

// At midnight, and when the view wakes after the PC slept through it: a new today, and the
// view moves to it if it was showing today.
function rollover() {
  const now = localDay();
  if (now !== today) {
    today = now;
    if (follow) {
      day = today;
      vscode.setState({ day, follow });
      vscode.postMessage({ type: 'day', day });
    }
    label();
    if (!cal.hidden) drawCal();
  }
  const next = new Date();
  next.setHours(24, 0, 1, 0);
  clearTimeout(rollover.timer);
  rollover.timer = setTimeout(rollover, next - Date.now());
}
document.addEventListener('visibilitychange', () => document.visibilityState === 'visible' && rollover());

label();
rollover();
vscode.postMessage({ type: 'day', day });

const fmtTok = n => n >= 1e9 ? (n / 1e9).toFixed(1) + 'B' : n >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : n >= 1e3 ? Math.round(n / 1e3) + 'k' : String(n);
const fmtMin = m => m >= 60 ? Math.floor(m / 60) + 'h ' + (m % 60) + 'm' : m + 'm';
const fmtBytes = b => b >= 1e6 ? (b / 1e6).toFixed(1) + ' MB' : b >= 1e3 ? Math.round(b / 1e3) + ' KB' : b + ' B';
// A pin pixel is a quarter of a terminal cell, which is twice as tall as it is wide: the
// mascot keeps the shape it has in the chat's pin.
const PX_W = 3, PX_H = 6;

// Mascot colors close to the theme's sidebar color (the tan stem on a tan theme) move
// lighter or darker until they stand out; the others keep the pin's colors.
const MIN_CONTRAST = 2.2;
let bg = null, fixed = new Map();
const rgbOf = s => (s.match(/\\d+(\\.\\d+)?/g) || []).slice(0, 4).map(Number);
const hexRgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const lum = ([r, g, b]) => [r, g, b].map(c => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; })
  .reduce((a, c, i) => a + c * [0.2126, 0.7152, 0.0722][i], 0);
const contrast = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
function background() {
  const probe = getComputedStyle(document.body);
  let c = rgbOf(probe.backgroundColor);
  if (c.length === 4 && c[3] === 0 || c.length < 3) c = rgbOf(getComputedStyle(document.documentElement).getPropertyValue('--vscode-sideBar-background').trim().replace(/^#(..)(..)(..).*/, (_, r, g, b) => [r, g, b].map(h => parseInt(h, 16)).join(',')));
  return c.length >= 3 ? c.slice(0, 3) : [255, 255, 255];
}
function visible(hex) {
  if (!fixed.has(hex)) {
    let c = hexRgb(hex);
    if (contrast(c, bg) < MIN_CONTRAST) {
      // Away from the background: darker on a light theme, lighter on a dark one.
      const toward = lum(bg) > 0.18 ? 0 : 255;
      for (let t = 0.05; t <= 1 && contrast(c, bg) < MIN_CONTRAST; t += 0.05) {
        c = hexRgb(hex).map(v => Math.round(v + (toward - v) * t));
      }
    }
    fixed.set(hex, 'rgb(' + c.join(',') + ')');
  }
  return fixed.get(hex);
}

function sprite(r) {
  const box = document.createElement('div');
  box.className = 'pic';
  const px = mascots[r.mascot + ' ' + r.color];
  if (!px) {
    const dot = document.createElement('div');
    dot.className = 'dot';
    dot.style.background = r.color || 'var(--vscode-descriptionForeground)';
    box.appendChild(dot);
    return box;
  }
  // Cropped to its painted pixels, so the box centers what is drawn: some mascots carry an empty row or
  // column, which pushed them off the middle and lower than the others (the user, 2026-11-28).
  const ys = px.map((row, y) => row && row.some(Boolean) ? y : -1).filter(y => y >= 0);
  const xs = [...Array(px[0].length).keys()].filter(x => px.some(row => row && row[x]));
  if (!ys.length) return box;
  const y0 = ys[0], x0 = xs[0], h = ys[ys.length - 1] - y0 + 1, w = xs[xs.length - 1] - x0 + 1;
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  c.style.width = w * PX_W + 'px'; c.style.height = h * PX_H + 'px';
  const g = c.getContext('2d');
  px.forEach((row, y) => row && row.forEach((px, x) => { if (px) { g.fillStyle = visible(px); g.fillRect(x - x0, y - y0, 1, 1); } }));
  box.appendChild(c);
  return box;
}

const level = p => p < 0.5 ? 'var(--vscode-charts-green, #388a34)' : p < 0.8 ? 'var(--vscode-charts-yellow, #bf8803)' : 'var(--vscode-charts-red, #e51400)';
const hhmm = t => new Date(t * 1000).toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });

// The row's numbers as icons, each naming itself on hover: a clock for time worked, an arrow
// down for output tokens (Claude Code's ↓), a speech bubble for the chat log, a page with a
// pencil for the files it wrote.
const ICONS = { worked: 'M8 2.5a5.5 5.5 0 1 0 0 11a5.5 5.5 0 0 0 0-11zM8 5v3.3l2.2 1.4', tokens: 'M8 2.5v8.5M4.5 7.5l3.5 3.5 3.5-3.5M3.5 13.5h9', log: 'M2.5 3.5h11v7h-6l-3 2.5v-2.5h-2z', files: 'M9.5 14.5h-6v-13h5l3 3v3M8.5 1.5v3h3M8.5 13.5l4.5-4.5 1.5 1.5-4.5 4.5h-1.5z',
  voice: 'M2.5 6h2.5l3.5-3v10l-3.5-3h-2.5zM11 5.5a3.5 3.5 0 0 1 0 5' };
function icon(kind, text, tip, bold) {
  const s = el('span', 'ic');
  s.tip = tip;
  s.innerHTML = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.2"><path d="' + ICONS[kind] + '"/></svg>';
  s.append(bold ? el('b', '', text) : text);
  return s;
}

// 'claude-opus-5-5' as 'Opus 5.5'; other models (Codex's) as they are named.
const modelName = m => (m || '').replace(/^claude-([a-z]+)-(\\d)-(\\d{1,2})(?:-.*)?$/, (_, f, a, b) => f[0].toUpperCase() + f.slice(1) + ' ' + a + '.' + b);

// A small one-line card: a bold name and its value.
function card(title, text) {
  return () => { const d = el('div'); d.append(el('b', '', title), text ? el('span', '', '  ' + text) : ''); d.small = true; return d; };
}

// A voice sample, one at a time; the same button stops it.
const audio = new Audio();
let playing = '';
audio.onended = () => { playing = ''; document.querySelectorAll('#tip .play').forEach(b => { b.innerHTML = PLAY; b.classList.remove('on'); }); };
const PLAY = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">'
  + '<path d="M2.5 6h2.5l3.5-3v10l-3.5-3h-2.5z" fill="currentColor"/><path d="M11 5.8a3 3 0 0 1 0 4.4M12.8 4a5.5 5.5 0 0 1 0 8"/></svg>';
const STOP = '<svg viewBox="0 0 16 16"><rect x="4" y="4" width="8" height="8" rx="1" fill="currentColor"/></svg>';
const volumeOf = name => (name in volumes ? volumes[name] : 1);
function playButton(url, name) {
  const b = el('button', playing === url ? 'play on' : 'play');
  b.innerHTML = playing === url ? STOP : PLAY;
  b.onclick = () => {
    if (playing === url) { audio.pause(); playing = ''; b.innerHTML = PLAY; b.classList.remove('on'); return; }
    audio.src = url; audio.volume = volumeOf(name); playing = url; b.innerHTML = STOP; b.classList.add('on');
    audio.play().catch(() => { playing = ''; b.innerHTML = PLAY; b.classList.remove('on'); });
  };
  return b;
}

// The voice's name, as a slider for how loud this agent talks (Erik, 2026-11-08): hold it and move
// left or right; 120 px is the whole range, in steps of 5%. The level is saved on release.
// A click or a stray drag must not change it (2026-11-14: a voice sat at 40% unnoticed): the level
// moves only once the press is held 300 ms and the pointer is 8 px away, counted from there.
function dragLevel(v0, dx, held) {
  if (held < 300 || Math.abs(dx) < 8) return v0;
  return Math.max(0, Math.min(1, Math.round((v0 + (dx - Math.sign(dx) * 8) / 120) * 20) / 20));
}
// A voice below full shows its level on the row itself, where it is seen without the card.
const quietLabel = v => (v < 1 ? Math.round(v * 100) + '%' : '');
let volDrag = false;
function volumeSlider(voice, name) {
  const s = el('span', 'vol'), fill = el('i'), pct = el('small');
  const paint = v => { fill.style.width = v * 100 + '%'; pct.textContent = v < 1 ? Math.round(v * 100) + '%' : ''; };
  s.append(fill, voice, pct);
  s.title = 'Hold and move left or right to change how loud ' + name + ' talks';
  paint(volumeOf(name));
  s.onpointerdown = e => {
    if (e.button !== 0) return;
    e.preventDefault();
    s.setPointerCapture(e.pointerId);
    const x0 = e.clientX, t0 = Date.now(), v0 = volumeOf(name);
    let v = v0;
    volDrag = true;
    s.onpointermove = m => {
      v = dragLevel(v0, m.clientX - x0, Date.now() - t0);
      volumes[name] = v;
      paint(v);
      pct.textContent = Math.round(v * 100) + '%';
      if (playing) audio.volume = v;
    };
    s.onpointerup = s.onpointercancel = () => {
      s.onpointermove = s.onpointerup = s.onpointercancel = null;
      volDrag = false;
      paint(v);
      if (v === v0) return;
      vscode.postMessage({ type: 'volume', name, value: Math.round(v * 100) });
      if (last) draw(last);   // the row's level follows
    };
  };
  return s;
}

// The agent's card: who it is: its project, its voice (with a sample to play) and model, then its
// numbers, then its audit. Its name is in its mascot's color.
function rowCard(r) {
  const c = r.context, d = el('div');
  const head = el('div', 'th');
  const name = el('b', '', (r.main ? '♛ ' : '') + r.name);
  if (r.color) name.style.color = 'color-mix(in srgb, ' + r.color + ' 75%, var(--vscode-foreground))';
  head.append(name, el('span', 'ver', r.version || ''),
    el('span', 'st', r.ids ? r.ids.length + ' chats' : ''));
  d.appendChild(head);
  const dl = el('dl');
  for (const [k, v] of [['Project', r.project && r.project + (r.main ? ' · main' : '')],
    ['Voice', r.voice], ['Model', c && modelName(c.model)]]) {
    if (!v) continue;
    const dd = el('dd', '', k === 'Voice' ? '' : v);
    if (k === 'Voice') dd.appendChild(volumeSlider(v, r.name));
    if (k === 'Voice' && r.clip) dd.appendChild(playButton(r.clip, r.name));
    dl.append(el('dt', '', k), dd);
  }
  d.appendChild(dl);
  // The numbers, moved here from the row (the user, 2026-11-19): time worked, output tokens, context, chat log, files.
  const nums = el('div', 'audit');
  const grid = el('dl');
  // Plain names, one number each (the user, 2026-11-20: "hard to understand what it is").
  const t = r.tokens || {};
  const mem = c && c.window ? Math.round(100 * c.used / c.window) + '%' : '';
  for (const [k, v, more] of [['Time worked', fmtMin(r.minutes), ''],
    ['Tokens written', fmtTok(t.output || 0), ''],
    ['Memory used', mem, mem && 'of ' + fmtTok(c.window)],
    ['Chat size', fmtBytes(r.bytes), ''],
    ['Files written', r.files ? fmtBytes(r.files) : '', '']]) {
    if (!v) continue;
    const dd = el('dd', 'num');
    dd.append(el('b', '', v));
    if (more) dd.append(el('small', '', '  ' + more));
    grid.append(el('dt', '', k), dd);
  }
  nums.append(grid);
  d.appendChild(nums);
  // Its latest independent audit: how much of its task is verified done, how clean it left
  // things. Checks the auditor wrote itself are less sure.
  const au = audits[r.name + (r.version ? ' ' + r.version : '')];
  if (au) {
    const box = el('div', 'audit');
    // Laid out like the lines above: label left, value right. A score whose work changed after the
    // check keeps its last proven number, marked outdated.
    const pct = v => v == null ? '–' : v + '%';
    const grid = el('dl');
    const score = (o, k, stale) => o[stale] > 0 && o[k + '_proven'] != null ? o[k + '_proven'] + '%' : pct(o[k]);
    const audLine = (k, v, old) => { const dd = el('dd', 'tot', v); if (old) dd.append(el('small', '', '  outdated')); grid.append(el('dt', 'tot', k), dd); };
    audLine('Task done', score(au, 'complete', 'stale'), au.stale > 0 && au.complete_proven != null);
    audLine('Cleaned up', score(au, 'clean', 'clean_stale'), au.clean_stale > 0 && au.clean_proven != null);
    box.append(grid);
    d.appendChild(box);
  }
  return d;
}


function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

let last = null;
const seen = {}; // each row's lit segments at the last draw
// A number that changed rolls in: only its changed characters move.
function setNum(id, text) {
  const e = document.getElementById(id), old = e.textContent;
  if (old === text) return;
  e.textContent = '';
  [...text].forEach((ch, i) => { const s = document.createElement('span'); s.textContent = ch === ' ' ? '\\u00a0' : ch; if (ch !== old[i]) { s.className = 'roll'; s.style.animationDelay = i * 18 + 'ms'; } e.appendChild(s); });
}
addEventListener('blur', () => document.body.classList.add('blurred'));
addEventListener('focus', () => document.body.classList.remove('blurred'));
function draw(data) {
  if (data.date !== day) return;
  // The rows are replaced. A pending card is dropped (it would be built from a gone row). An
  // open agent card stays and follows its agent's new row, so a refresh does not close it.
  const open = !tip.hidden && tipFor && tipFor.dataset && tipFor.dataset.key;
  if (!open) hideTip();
  last = data;
  bg = background();
  const list = document.getElementById('list');
  list.textContent = '';
  const rows = data.sessions || [];
  setNum('t-sessions', String(rows.length));
  setNum('t-min', fmtMin(rows.reduce((a, r) => a + r.minutes, 0)));
  setNum('t-tok', fmtTok(rows.reduce((a, r) => a + r.tokens.output, 0)));
  if (!rows.length) list.appendChild(el('div', 'empty', 'No named sessions this day'));
  for (const r of rows) {
    const t = r.tokens;
    // A closed chat stays listed for the day it worked, greyed.
    const row = el('div', r.open ? 'row' : 'row closed');
    row.tip = () => rowCard(r);
    row.appendChild(sprite(r));
    const name = el('div', 'name');
    // A project's main session: the gold crown its pin strip shows, before the name.
    if (r.main) name.appendChild(el('span', 'crown', '♛')).tip = card('Main session', r.project || '');
    name.appendChild(el('b', '', r.name));
    if (r.version) name.appendChild(el('span', 'ver', r.version));
    if (r.open) row.querySelector('.pic').appendChild(el('span', 'live'));   // top-left of the picture area, one column
    row.dataset.name = r.name;
    row.dataset.version = r.version || '';
    row.dataset.key = r.name + ' ' + r.version;
    row.dataset.ids = (r.ids || [r.id]).filter(Boolean).join(' ');   // every chat of the row, also a one-chat row
    row.dataset.color = r.color || '';
    row.dataset.mk = (r.mascot || '') + ' ' + (r.color || '');
    row.dataset.id = r.id || '';
    row.appendChild(name);
    // A voice below full shows its level beside the name, where it is seen without the card.
    const quiet = quietLabel(volumeOf(r.name));
    if (quiet) name.appendChild(icon('voice', quiet, card('Voice volume', quiet + ' · change it on the card'))).classList.add('quiet');
    // The context now as a bar, with one hollow dot before it per compaction since the chat started.
    const pct = r.context ? Math.min(1, r.context.used / r.context.window) : 0;
    const cuts = r.context ? r.context.compactions : [];
    const ctx = el('div', 'ctx');
    if (cuts.length) {
      const pips = el('span', 'pips');
      for (const [t, pre] of cuts) pips.appendChild(el('span', 'pip')).tip = card('Compacted', hhmm(t) + ' · from ' + fmtTok(pre));
      ctx.appendChild(pips);
    }
    // Ten segments; amber from half full, rose from 80% (the last lit one blinks there). They fill in only on
    // the first draw and when the value moved, not on every refresh.
    const lit = r.context ? Math.max(1, Math.round(pct * 10)) : 0;
    const bar = el('div', 'bar' + (pct >= .8 ? ' high' : pct >= .5 ? ' warn' : '') + (seen[row.dataset.key] !== lit ? ' fresh' : ''));
    seen[row.dataset.key] = lit;
    for (let k = 0; k < 10; k++) { const s = el('i', k < lit ? (k === lit - 1 ? 'on tip-seg' : 'on') : ''); s.style.setProperty('--k', k); bar.appendChild(s); }
    ctx.appendChild(bar);
    ctx.tip = card('Context', r.context ? fmtTok(r.context.used) + ' of ' + fmtTok(r.context.window) : 'no reply yet');
    row.appendChild(ctx);
    ctx.appendChild(el('span', 'pct', r.context ? Math.round(pct * 100) + '%' : '–'));   // after the bar, on its line
    list.appendChild(row);
  }
  if (open) {
    tipFor = [...list.querySelectorAll('.row')].find(e => e.dataset.key === open) || null;
    if (!tipFor) hideTip();
  }
}

// A theme change restyles the body: redraw the mascots against the new background.
new MutationObserver(() => { fixed = new Map(); last && draw(last); })
  .observe(document.body, { attributes: true, attributeFilter: ['class', 'style'] });
document.documentElement && new MutationObserver(() => { fixed = new Map(); last && draw(last); })
  .observe(document.documentElement, { attributes: true, attributeFilter: ['style'] });

// The hover card: the innermost element with a tip (a function that builds it, or text in
// data-tip), shown after a short wait above that element, or below it at the top of the view.
const tip = document.getElementById('tip');
let tipFor = null, next = null, showTimer, hideTimer;
function tipOf(target) {
  for (let e = target; e && e !== document.body; e = e.parentElement) if (e.tip || (e.dataset && e.dataset.tip)) return e;
  return null;
}
function hideTip() { clearTimeout(showTimer); clearTimeout(hideTimer); tipFor = next = null; tip.hidden = true; }
// The pointer can move from what it hovers onto the card (to play a voice): leaving either one
// hides the card only if the pointer is not back on one of them a moment later. Moving within
// the same element (over its name, icons or bar) changes nothing, so a shaking hand still
// gets its card.
document.addEventListener('mouseover', e => {
  if (volDrag) return; // the voice slider is held; the pointer may wander off the card
  const at = tip.contains(e.target) ? tipFor : tipOf(e.target);
  if (at === tipFor) { next = null; return clearTimeout(hideTimer); }
  if (tip.hidden) { clearTimeout(showTimer); return show(at); }
  if (at && at === next) return; // the switch is already on its way
  next = at;
  clearTimeout(hideTimer);
  hideTimer = setTimeout(() => { hideTip(); show(at); }, 200);
});
function show(at) {
  tipFor = at;
  if (!at) return;
  showTimer = setTimeout(() => {
    const body = at.tip ? at.tip() : card(at.dataset.tip, '')();
    tip.textContent = '';
    tip.className = body.small ? 'small' : 'in';
    // A small label leaves out a value the row already shows ("Files written", not "Files written 494.7 MB").
    const value = body.small && body.querySelector('span'), shown = at.textContent.trim();
    if (value && shown && value.textContent.trim().startsWith(shown)) {
      const rest = value.textContent.trim().slice(shown.length).replace(/^\s*·\s*/, '');   // "4.7 MB · +112 KB today"
      if (rest) value.textContent = '  ' + rest; else value.remove();
    }
    tip.appendChild(body);
    // The card grows with the panel as the rows do (see .picker, .totals, #list). It is scaled as a picture
    // (transform, from its top-left corner) rather than zoomed, so left and top stay plain viewport pixels: a zoomed
    // card's own zoom also scaled its position and opened it a row too low in the editor (2026-11-15).
    const z = Math.min(2.5, Math.max(0.8, innerWidth / 310));
    tip.style.transform = 'scale(' + z + ')';
    tip.style.transformOrigin = '0 0';
    tip.hidden = false;
    // An agent card spans the panel right under its row (above it when the row is near the bottom), so it never
    // lands over other rows' middles; a small label centres over what it names.
    tip.style.width = body.small ? '' : (innerWidth - 12) / z + 'px';
    tip.style.maxWidth = body.small ? '' : 'none';
    const r = at.getBoundingClientRect(), box = tip.getBoundingClientRect(), w = box.width, h = box.height;
    const x = body.small ? r.left + r.width / 2 - w / 2 : 6;
    const below = r.bottom + 4 + h <= innerHeight - 6, above = r.top - h - 4 >= 0;
    const y = body.small ? (above ? r.top - h - 4 : r.bottom + 4)
      : below ? r.bottom + 4 : above ? r.top - h - 4 : innerHeight - h - 6;
    tip.style.left = Math.max(6, Math.min(x, innerWidth - w - 6)) + 'px';
    tip.style.top = y + 'px';
  }, 350);
}
document.addEventListener('mouseleave', () => volDrag || hideTip());
addEventListener('scroll', hideTip, true);
document.addEventListener('mousedown', e => tip.contains(e.target) || hideTip()); // a click on the card (play) keeps it
document.addEventListener('dragstart', hideTip);

// Carry a row onto an editor window to open that agent there (Erik, 2026-11-07; carried as its mascot since
// 2026-11-29). A browser drag out of this webview sends the workbench no events at all, so the row is carried with the
// pointer instead: this frame keeps the mouse while the button is down, also outside its box, and sends each position
// (in its own pixels, with its size) to the extension, which passes it to the workbench (agentEditor.carry); the
// workbench draws the mascot and the light, and on release moves the agent beside the window under the pointer.
let carry = null, carryRaf = 0, carryLast = null, carriedAt = 0;
const carryPost = (phase, e, extra) => vscode.postMessage(Object.assign({ type: 'carry', phase, x: e ? e.clientX : null, y: e ? e.clientY : null,
  w: innerWidth, h: innerHeight }, extra || {}));
document.addEventListener('pointerdown', e => {
  const row = e.button === 0 && !e.altKey && e.target.closest && e.target.closest('.row');
  if (!row || volDrag || !mascots[row.dataset.mk]) return;
  carry = { row, x: e.clientX, y: e.clientY, id: e.pointerId, live: false };
});
document.addEventListener('pointermove', e => {
  if (!carry) return;
  if (!carry.live) {
    if (Math.hypot(e.clientX - carry.x, e.clientY - carry.y) < 5) return;
    carry.live = true;
    try { carry.row.setPointerCapture(carry.id); } catch {}
    hideTip();
    carry.row.classList.add('carried');
    carryPost('start', e, { name: carry.row.dataset.name, version: carry.row.dataset.version, id: carry.row.dataset.id, px: mascots[carry.row.dataset.mk] });
  }
  carryLast = e;
  if (!carryRaf) carryRaf = requestAnimationFrame(() => { carryRaf = 0; if (carry && carry.live) carryPost('move', carryLast); });
});
const carryEnd = (e, phase) => {
  const c = carry; carry = null;
  if (!c || !c.live) return;
  cancelAnimationFrame(carryRaf); carryRaf = 0;
  c.row.classList.remove('carried'); carriedAt = Date.now();
  // a release back inside the panel puts it down where it was
  const inside = e && e.clientX >= 0 && e.clientY >= 0 && e.clientX < innerWidth && e.clientY < innerHeight;
  carryPost(phase === 'drop' && !inside ? 'drop' : 'cancel', e, { id: c.row.dataset.id, name: c.row.dataset.name });
};
document.addEventListener('pointerup', e => carryEnd(e, 'drop'));
document.addEventListener('pointercancel', e => carryEnd(e, 'cancel'));
document.addEventListener('keydown', e => { if (e.key === 'Escape' && carry && carry.live) carryEnd(null, 'cancel'); });
// the click that ends a carry is not a click on the row
document.addEventListener('click', e => { if (Date.now() - carriedAt < 300) { e.stopPropagation(); e.preventDefault(); } }, true);

// Drop a voice from the Voice Library onto a row to give that agent the voice (Erik, 2026-11-08).
// Should the drag reach this frame, the row takes it here. If it stays in the library's frame
// (like this panel's own drags), the library reports the drop's screen point and this panel maps
// it to its own: by the last mouse move here, k screen pixels per CSS pixel (the editor's zoom),
// measured from two moves far apart.
const VOICE = 'application/x-agent-voice';
let ref = null, anchor = null, k = 1;
document.addEventListener('mousemove', e => {
  ref = { sx: e.screenX, sy: e.screenY, cx: e.clientX, cy: e.clientY };
  if (!anchor) anchor = ref;
  if (Math.abs(ref.cx - anchor.cx) > 40) {
    const r = (ref.sx - anchor.sx) / (ref.cx - anchor.cx);
    if (r > 0.5 && r < 4) k = r;
    anchor = ref;
  }
});
function rowAtScreen(sx, sy) {
  if (!ref) return null;
  const x = ref.cx + (sx - ref.sx) / k, y = ref.cy + (sy - ref.sy) / k;
  if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) return null;
  const e = document.elementFromPoint(x, y);
  return e && e.closest('.row');
}
// A voice landed on this agent (Erik, 2026-11-13). One beat, 2.9 s, only transforms and
// opacity so it stays smooth:
//   0 ms     the mascot dips, then pops (peak 260 ms) and settles by 760 ms
//   0 ms     a blue bloom swells under it (peak 220 ms), gone by 1400 ms
//   0 ms     the card's blue glow comes up (peak 260 ms), holds, gone by 2600 ms
//   0/240/560 ms  three waves leave the mascot in every direction, over the cards around it
//            too: each starts fast and glides out (1.9 / 2.1 / 2.3 s), each fainter than the last
// It plays even when Windows asks for reduced motion (a test window reported it): Erik asked
// for this animation.
const VOICE_WAVES = [[0, 1900, 1], [240, 2100, .7], [560, 2300, .45]];   // start ms, length ms, strength

// The sound of a voice landing, made here (no sound file): a short falling "bloop" as the mascot
// dips, a glassy tine as it pops, then one soft note per wave, each a fifth above the last and
// fainter, left, right, centre, with a faint echo. Quiet: it sits under an agent's speech.
// ctx: where to build it (an OfflineAudioContext in the test); returns its length in seconds.
function voiceChime(ctx) {
  const t0 = ctx.currentTime + 0.02;
  const out = ctx.createGain();
  out.gain.value = 0.9;
  out.connect(ctx.destination);
  // the echo: one soft repeat, 190 ms later, a quarter as loud, fed back once
  const echo = ctx.createDelay(1), back = ctx.createGain(), wet = ctx.createGain();
  echo.delayTime.value = 0.19; back.gain.value = 0.28; wet.gain.value = 0.25;
  echo.connect(back).connect(echo);
  echo.connect(wet).connect(out);
  const note = (at, freq, peak, attack, decay, pan = 0, to = out) => {
    const osc = ctx.createOscillator(), gain = ctx.createGain(), where = ctx.createStereoPanner();
    osc.frequency.setValueAtTime(freq, t0 + at);
    gain.gain.setValueAtTime(0.0001, t0 + at);
    gain.gain.exponentialRampToValueAtTime(peak, t0 + at + attack);
    gain.gain.exponentialRampToValueAtTime(0.0001, t0 + at + attack + decay);
    where.pan.value = pan;
    osc.connect(gain).connect(where).connect(to);
    osc.start(t0 + at);
    osc.stop(t0 + at + attack + decay + 0.05);
    return osc;
  };
  // the dip: a sine falling an octave in 90 ms
  note(0, 740, 0.22, 0.012, 0.16).frequency.exponentialRampToValueAtTime(370, t0 + 0.09);
  // the pop, 180 ms in: a tine, a sine whose pitch is shaken by a faster one that dies away at once
  const tine = note(0.18, 659.25, 0.2, 0.004, 0.9, 0, out);
  const shake = ctx.createOscillator(), depth = ctx.createGain();
  shake.frequency.value = 659.25 * 3.5;
  depth.gain.setValueAtTime(900, t0 + 0.18);
  depth.gain.exponentialRampToValueAtTime(1, t0 + 0.18 + 0.35);
  shake.connect(depth).connect(tine.frequency);
  shake.start(t0 + 0.18);
  shake.stop(t0 + 1.2);
  // one note per wave: E5, B5, F#6, each with a twin 4 cents sharp so it shimmers
  const dry = ctx.createGain();
  dry.connect(out);
  dry.connect(echo);
  VOICE_WAVES.forEach(([start, length, strength], i) => {
    const freq = 659.25 * Math.pow(1.5, i), pan = [-0.5, 0.5, 0][i] || 0;
    for (const cents of [0, 4]) note(start / 1000, freq * Math.pow(2, cents / 1200), 0.085 * strength, 0.07, length / 1000 * 0.75, pan, dry);
  });
  return 3;
}
let chimeCtx = null;
function playVoiceChime() {
  try {
    chimeCtx = chimeCtx || new AudioContext();
    if (chimeCtx.state === 'suspended') chimeCtx.resume();
    voiceChime(chimeCtx);
  } catch {}   // no sound device: the picture plays alone
}
function voiceGot(row) {
  document.querySelectorAll('.voice-fx').forEach(f => f.remove());   // a second voice mid-play starts over
  row.classList.remove('voice-got');
  void row.offsetWidth;
  row.classList.add('voice-got');
  setTimeout(() => row.classList.remove('voice-got'), 900);
  const r = row.getBoundingClientRect(), p = (row.querySelector('.pic') || row).getBoundingClientRect();
  const x = p.left + p.width / 2, y = p.top + p.height / 2;
  // Over the whole panel, not inside the card: the mascot sits at the card's left edge, so
  // waves clipped to the card only ever travelled right.
  const fx = document.createElement('div');
  fx.className = 'voice-fx';
  const reach = Math.min(2 * Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y)), 820);
  const add = (tag, at) => {
    const el = document.createElement(tag);
    Object.assign(el.style, at);
    fx.appendChild(el);
    return el;
  };
  const round = size => ({ left: x - size / 2 + 'px', top: y - size / 2 + 'px', width: size + 'px', height: size + 'px' });
  add('b', { left: r.left + 'px', top: r.top + 'px', width: r.width + 'px', height: r.height + 'px' });
  add('i', round(170));
  for (const [start, length, strength] of VOICE_WAVES) {
    const wave = add('span', round(reach));
    wave.style.animationDelay = start + 'ms';
    wave.style.animationDuration = length + 'ms';
    wave.style.setProperty('--strength', strength);
  }
  document.body.appendChild(fx);
  setTimeout(() => fx.remove(), 3000);
  playVoiceChime();
}
let voiceOver = null;
document.addEventListener('dragover', e => {
  if (!e.dataTransfer.types.includes(VOICE)) return;
  const row = e.target.closest && e.target.closest('.row');
  if (voiceOver && voiceOver !== row) voiceOver.classList.remove('voice-over');
  voiceOver = row && row.dataset.name ? row : null;
  if (!voiceOver) return;
  voiceOver.classList.add('voice-over');
  e.preventDefault();
  e.dataTransfer.dropEffect = 'copy';
});
document.addEventListener('drop', e => {
  if (!voiceOver) return;
  e.preventDefault();
  const row = voiceOver;
  row.classList.remove('voice-over');
  voiceOver = null;
  try {
    const v = JSON.parse(e.dataTransfer.getData(VOICE));
    vscode.postMessage({ type: 'voice', agent: row.dataset.name, id: v.id, name: v.name });
    voiceGot(row);
  } catch {}
});

// The row of the agent speaking now: the row holding its chat id. Names are not unique (three
// agents can all be "Guts"), so a name picks a row only for a clip with no chat id and only when
// one row has that name; otherwise no row gets the bars rather than the wrong one (2026-11-14).
function speakerRow(rows, who) {
  if (!who) return null;
  if (who.session) return rows.find(r => r.dataset.ids.split(' ').includes(who.session)) || null;
  const named = rows.filter(r => r.dataset.name === who.agent);
  return named.length === 1 ? named[0] : null;
}

// The voice bars on the row of the agent speaking now.
let speaking = null, talking = null;   // talking: the chat whose bars are up, so a redraw of the rows keeps them still
let voicePaused = false;
function pauseBars() { document.querySelectorAll('.talk').forEach(t => t.classList.toggle('paused', voicePaused)); }
// Between two parts of a reply the sound stops for a moment: the bars wait this long before they go.
let quietTimer = 0;
function markSpeaking() {
  clearTimeout(quietTimer);
  if (speaking && speaking.playing === false && !voicePaused && talking) return void (quietTimer = setTimeout(() => markSpeakingNow(true), 400));
  markSpeakingNow(false);
}
function markSpeakingNow(quiet) {
  if (quiet && speaking && speaking.playing === false && !voicePaused) speaking = null;
  const row = speakerRow([...document.querySelectorAll('.row')], speaking);
  const who = speaking && (speaking.session || speaking.agent);
  document.querySelectorAll('.talk').forEach(t => {
    if (row && who === talking && t.closest('.row') === row) { sparks(row); return followVoice(); }   // the same speaker stays
    t.remove();                                                             // the name is back at once
  });
  if (!speaking || (speaking.playing === false && !voicePaused)) { sparks(null); return void (talking = null); }
  if (!row || row.querySelector('.talk')) return;
  const bars = el('span', 'talk');
  bars.append(...Array.from({ length: 7 }, () => el('i')));   // Erik, 2026-11-07: seven bars
  bars.style.color = row.dataset.color || 'var(--vscode-charts-green, #388a34)';
  bars.tip = card(row.dataset.name + ' is speaking', voicePaused ? 'click to resume every voice' : 'click to pause every voice');
  bars.classList.toggle('paused', voicePaused);
  bars.onclick = e => { e.stopPropagation(); vscode.postMessage({ type: 'voicePause', on: !voicePaused }); };
  row.querySelector('.name').appendChild(bars);
  if (who === talking) bars.classList.add('on');                                // rows redrawn: no second entrance
  else { void bars.offsetWidth; bars.classList.add('on'); }                     // fade and scale in from the hidden start
  talking = who;
  followVoice();
  sparks(row);
}

// The bars follow the voice: the clip's loudness every \`step\` seconds from \`t\` (agent-voice measures it). Each bar
// reads the loudness a little earlier or later than the middle one, scaled by its place, so the five move like a
// wave of the real voice. Runs only while someone speaks and the panel is drawn.
let voiceFrame = 0;
function followVoice() {
  cancelAnimationFrame(voiceFrame);
  const bars = document.querySelector('.talk');
  const env = speaking && speaking.env;
  if (!bars || !env || !env.length) return bars && bars.classList.remove('env');
  bars.classList.add('env');
  const shape = [.45, .65, .85, 1, .85, .65, .45], lag = [3, 2, 1, 0, 1, 2, 3];
  const tick = () => {
    if (!document.body.contains(bars) || !speaking) return;
    if (voicePaused || speaking.playing === false) return void (voiceFrame = requestAnimationFrame(tick));   // still while no sound
    const at = (Date.now() / 1000 - speaking.t) / speaking.step;
    [...bars.children].forEach((b, k) => {
      const v = env[Math.max(0, Math.min(env.length - 1, Math.floor(at) - lag[k]))] || 0;
      b.style.transform = 'scaleY(' + (.18 + .82 * v * shape[k]).toFixed(3) + ')';
    });
    voiceFrame = requestAnimationFrame(tick);
  };
  tick();
}

// Speaking sparks (as strip.py, picked by the user 2026-11-25): every 80 ms the characters in flight move and wear
// down; on a syllable (loudness jumping up) two fly off random points of the mascot's edge, each its own way, as
// * + : \u00b7 . ; a loud syllable throws three from one point in a fan, as \u00d7 + \u00b7 . Without the clip's
// loudness a steady pulse stands in. Runs only while someone speaks; a click on the mascot pauses every voice.
const SPRAY = '*+:\u00b7.', FAN = '\u00d7+\u00b7.';
let sparkRow = null, sparkTimer = 0;
function sparks(row) {
  if (row && row === sparkRow && row.querySelector('.sparks')) return;
  clearInterval(sparkTimer);
  document.querySelectorAll('.sparks').forEach(c => c.remove());
  document.querySelectorAll('.name.lit').forEach(n => n.classList.remove('lit'));
  document.querySelectorAll('.row.speaking').forEach(r => { r.classList.remove('speaking'); const pc = r.querySelector('.pic'); if (pc) pc.onclick = null; });
  sparkRow = row;
  if (!row) return;
  row.classList.add('speaking');
  row.querySelector('.name').classList.add('lit');
  const pic = row.querySelector('.pic'), spr = pic && pic.querySelector('canvas');
  if (!pic) return;
  pic.tip = card(row.dataset.name + ' is speaking', voicePaused ? 'click to resume every voice' : 'click to pause every voice');
  pic.onclick = e => { e.stopPropagation(); vscode.postMessage({ type: 'voicePause', on: !voicePaused }); };
  if (!spr) return;
  const W = 170, H = row.offsetHeight + 20, dpr = window.devicePixelRatio || 1;
  const cv = document.createElement('canvas');
  cv.className = 'sparks'; cv.width = W * dpr; cv.height = H * dpr; cv.style.width = W + 'px'; cv.style.height = H + 'px';
  row.appendChild(cv);
  const g = cv.getContext('2d'); g.scale(dpr, dpr);
  // The mascot's edge: drawn pixels with a blank neighbour, in the overlay's coordinates.
  const sw = spr.width, sh = spr.height, px = spr.getContext('2d').getImageData(0, 0, sw, sh).data;
  const on = (x, y) => x >= 0 && y >= 0 && x < sw && y < sh && px[(y * sw + x) * 4 + 3] > 0;
  const ox = pic.offsetLeft + spr.offsetLeft, oy = pic.offsetTop + spr.offsetTop + 10, kx = spr.offsetWidth / sw, ky = spr.offsetHeight / sh;
  const edge = [];
  for (let y = 0; y < sh; y++) for (let x = 0; x < sw; x++) {
    if (on(x, y) && (!on(x + 1, y) || !on(x - 1, y) || !on(x, y + 1) || !on(x, y - 1))) edge.push([ox + (x + .5) * kx, oy + (y + .5) * ky]);
  }
  if (!edge.length) return;
  const cx = edge.reduce((a, e) => a + e[0], 0) / edge.length, cy = edge.reduce((a, e) => a + e[1], 0) / edge.length;
  const color = row.dataset.color || '#7cc8ea';
  let parts = [], prev = 0;
  sparkTimer = setInterval(() => {
    if (!document.body.contains(cv)) return clearInterval(sparkTimer);
    if (document.body.classList.contains('blurred')) return;
    const now = Date.now() / 1000, env = speaking && speaking.env;
    let level = env && env.length ? (env[Math.floor((now - speaking.t) / speaking.step)] || 0) : .3 + .5 * Math.abs(Math.sin(now * 7));
    if (voicePaused || (speaking && speaking.playing === false)) level = 0;
    parts = parts.filter(q => { q.x += q.vx; q.y += q.vy; q.vx *= q.drag; q.vy *= q.drag; return ++q.age < q.life; });
    const onset = level > .35 && level - prev > .15;
    prev = level;
    if (onset) {
      const fan = level > .7, start = edge[Math.floor(Math.random() * edge.length)];
      for (let k = 0; k < (fan ? 3 : 2); k++) {
        const [x, y] = fan ? start : edge[Math.floor(Math.random() * edge.length)];
        const away = Math.atan2(y - cy, (x - cx) * 1.4);
        const ang = fan ? away + (k - 1) * .55 : away + (Math.random() * 2 - 1);
        const v = (fan ? 5.6 : 3.6) * (.6 + Math.random() * .8);
        parts.push({ x, y, vx: Math.cos(ang) * v, vy: Math.sin(ang) * v * 1.3, age: 0, life: (fan ? 7 : 8) + Math.floor(Math.random() * 3), drag: fan ? .9 : 1, chars: fan ? FAN : SPRAY });
      }
    }
    g.clearRect(0, 0, W, H);
    g.font = 'bold 13px ' + getComputedStyle(document.body).getPropertyValue('--mono');
    g.fillStyle = color; g.textAlign = 'center'; g.textBaseline = 'middle';
    for (const q of parts) {
      const u = q.age / q.life;
      g.globalAlpha = u > .5 ? .55 : 1;
      g.fillText(q.chars[Math.min(q.chars.length - 1, Math.floor(u * q.chars.length))], q.x, q.y);
    }
  }, 80);
}

window.addEventListener('message', e => {
  if (e.data.type === 'cal') return cal.hidden ? open() : close();
  if (e.data.type === 'speaking') { speaking = e.data.who; return markSpeaking(); }
  if (e.data.type === 'paused') { voicePaused = e.data.paused; pauseBars(); return markSpeaking(); }
  if (e.data.type === 'agentAt') {
    // a moment for the mouse move that follows the drop, which pins the point exactly
    const { req, sx, sy } = e.data;
    return void setTimeout(() => {
      const row = rowAtScreen(sx, sy), agent = (row && row.dataset.name) || '';
      if (agent) voiceGot(row);
      vscode.postMessage({ type: 'agentAt', req, agent });
    }, 150);
  }
  if (e.data.type === 'volumes') { if (!volDrag) { volumes = e.data.volumes || {}; if (last) draw(last); } return; }
  if (e.data.type !== 'data') return;
  days = new Set(e.data.days || []);
  mascots = e.data.mascots || {};
  audits = e.data.audits || {};
  if (!(e.data.data.sessions || []).length) days.delete(e.data.data.date); // today's file exists from the start
  rollover();
  if (!cal.hidden) drawCal();
  draw(e.data.data);
  markSpeaking();
});
`;

module.exports = { SessionsView, FilesWatch, html, openChat };

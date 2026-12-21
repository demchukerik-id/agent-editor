// Agent Recorder: the editor side of the recording system. It alone runs ffmpeg (core.js), shows the state, and takes
// start/stop requests that agents drop into the queue folder with the WSL `rec` command. After a recording is saved it
// starts the note pipeline (`rec process <id>` in WSL), which transcribes and summarises it.
'use strict';
const vscode = require('vscode');
const fs = require('fs');
const path = require('path');
const { execFile, spawn } = require('child_process');
const core = require('./core');

const POLL_MS = 1000;
let ready = Promise.resolve(), activatedAt = Date.now(), lastPushAt = 0, rec, item, timer, warm, lastShown = '', lastPushed = '', polling = false, lastSweep = 0, lastOrphanCheck = 0, lastVisible;
const owner = `${process.pid}`;

function cfg() { return vscode.workspace.getConfiguration('agentRecorder'); }
function root() {
  const set = cfg().get('folder') || process.env.AGENT_RECORD_DIR || '';
  const dir = set || core.defaultRoot();
  if (core.isSynced(dir)) throw new Error(`recordings folder ${dir} is synced by OneDrive; pick a local folder`);
  return dir;
}
function settings() {
  const c = cfg(), num = (k, lo, hi, d) => { const v = Number(c.get(k)); return Number.isFinite(v) ? Math.min(hi, Math.max(lo, v)) : d; };
  return { capUserMin: num('capUserMinutes', 1, 240, 60), capAgentMin: num('capAgentMinutes', 1, 120, 30), floorStartGB: num('minFreeGBToStart', 2, 1000, 12),
    floorStopGB: num('minFreeGBToContinue', 1, 1000, 10), fps: Math.round(num('fps', 5, 60, 30)), crop: Math.round(num('cropPixels', 0, 40, 0)) };
}

// The window to capture and the agent it is for. The workbench patch answers with this window's own handle and the
// agent whose terminal was used last; without it, the main window of the editor process that runs this extension
// host (one window per install is the common case) and the active terminal's name.
let patched = false;
// a workbench command that may wait on the renderer: answered within 20 s or given up, so the queue never stalls
const withinTime = (p, ms = 20000) => Promise.race([Promise.resolve(p), new Promise(r => setTimeout(() => r({ ok: false, error: 'the editor did not answer in time' }), ms))]);
const flame = o => withinTime(vscode.commands.executeCommand('agentEditor.recording.flame', o).then(r => r, e => ({ ok: false, error: e.message })));
// The editor's own browser (Tern, a window owned by this editor window, debugging port 9412 on this PC):
// where it is (monitor pixels, from the helper), its tabs (from the debugging port: titles and ids only, nothing is
// clicked or activated), which tab is in front (the one whose title the window shows) and how tall its page is
// (the page's own height through one Runtime.evaluate; else the window minus the usual 76 px of tab strip and toolbar).
const TERN_PORT = 9412;
function cdpList() {
  return new Promise(res => {
    const req = require('http').get({ host: '127.0.0.1', port: TERN_PORT, path: '/json/list', timeout: 1500 }, r => {
      let b = ''; r.on('data', d => { b += d; }); r.on('end', () => { try { res(JSON.parse(b).filter(t => t.type === 'page')); } catch { res([]); } });
    });
    req.on('error', () => res([])); req.on('timeout', () => { req.destroy(); res([]); });
  });
}
// One Runtime.evaluate over the page's WebSocket. The extension host's Node may have no WebSocket, so a minimal client
// over an HTTP upgrade does it: one masked text frame out, server frames read until the answer with id 1.
function cdpEvalRaw(wsUrl, expr) {
  return new Promise(res => {
    let done = false; const end = v => { if (!done) { done = true; clearTimeout(t); try { sock && sock.destroy(); } catch { } res(v); } };
    const t = setTimeout(() => end(null), 1500); let sock = null;
    try {
      const u = new URL(wsUrl), key = require('crypto').randomBytes(16).toString('base64');
      const req = require('http').request({ host: u.hostname, port: u.port, path: u.pathname, headers: { Connection: 'Upgrade', Upgrade: 'websocket', 'Sec-WebSocket-Key': key, 'Sec-WebSocket-Version': '13' } });
      req.on('error', () => end(null));
      req.on('upgrade', (_r, s2) => {
        sock = s2;
        const body = Buffer.from(JSON.stringify({ id: 1, method: 'Runtime.evaluate', params: { expression: expr, returnByValue: true } }));
        const mask = require('crypto').randomBytes(4), n = body.length;
        const head = n < 126 ? Buffer.from([0x81, 0x80 | n]) : Buffer.from([0x81, 0x80 | 126, n >> 8, n & 255]);
        const masked = Buffer.alloc(n); for (let i = 0; i < n; i++) masked[i] = body[i] ^ mask[i % 4];
        s2.write(Buffer.concat([head, mask, masked]));
        let buf = Buffer.alloc(0), msg = Buffer.alloc(0);
        s2.on('data', d => {
          buf = Buffer.concat([buf, d]);
          while (buf.length >= 2) {
            let len = buf[1] & 127, off = 2;
            if (len === 126) { if (buf.length < 4) return; len = buf.readUInt16BE(2); off = 4; }
            else if (len === 127) { if (buf.length < 10) return; len = Number(buf.readBigUInt64BE(2)); off = 10; }
            if (buf.length < off + len) return;
            const fin = buf[0] & 0x80, op = buf[0] & 15; msg = Buffer.concat([msg, buf.subarray(off, off + len)]); buf = buf.subarray(off + len);
            if (!fin) continue;
            if (op === 1) { try { const m = JSON.parse(msg.toString()); if (m.id === 1) return end(m.result && m.result.result && m.result.result.value); } catch { } }
            msg = Buffer.alloc(0);
          }
        });
        s2.on('error', () => end(null)); s2.on('close', () => end(null));
      });
      req.end();
    } catch { end(null); }
  });
}
function cdpEval(wsUrl, expr) {
  return new Promise(res => {
    if (!wsUrl) return res(null);
    if (typeof WebSocket !== 'function') return cdpEvalRaw(wsUrl, expr).then(res);
    let ws; const end = v => { try { ws.close(); } catch { } res(v); };
    const t = setTimeout(() => end(null), 1500);
    try { ws = new WebSocket(wsUrl); } catch { clearTimeout(t); return res(null); }
    ws.onopen = () => ws.send(JSON.stringify({ id: 1, method: 'Runtime.evaluate', params: { expression: expr, returnByValue: true } }));
    ws.onmessage = m => { try { const d = JSON.parse(m.data); if (d.id === 1) { clearTimeout(t); end(d.result && d.result.result && d.result.result.value); } } catch { } };
    ws.onerror = () => { clearTimeout(t); end(null); };
  });
}
async function browserInfo() {
  const info = await windowInfo();
  const ans = info.hwnd ? await helper.ask('browser', { hwnd: String(info.hwnd) }) : null;
  const wins = (ans && ans.list) || [], big = w => w.width * w.height;
  const win = wins.find(w => / - Tern$/.test(w.title || '')) || wins.sort((a, b) => big(b) - big(a))[0];   // Tern's main window, not a popup it owns
  if (!win) return { ok: false, error: 'the browser is not open in this editor window' };
  // the tab in front: the one that has a window size (a tab in the background reads outerWidth 0); titles can repeat
  const tabs = (await cdpList()).slice(0, 16), wt = String(win.title || '').replace(/ - Tern$/, '');
  const sizes = await Promise.all(tabs.map(t => cdpEval(t.webSocketDebuggerUrl, '[outerWidth, innerHeight, devicePixelRatio, innerWidth]')));
  const fronts = tabs.map((t, i) => ({ t, v: sizes[i] })).filter(x => Array.isArray(x.v) && x.v[0] > 0);
  const hit = fronts.find(x => x.t.title === wt) || fronts[0] || null, front = hit ? hit.t : null;
  let pageH = null, pageW = null;
  if (hit && hit.v[1] > 0) { pageH = Math.round(hit.v[1] * hit.v[2]); pageW = Math.round(hit.v[3] * hit.v[2]); }
  if (!pageH || pageH > win.height) pageH = Math.max(2, win.height - 76);
  if (!pageW || pageW > win.width) pageW = win.width;
  return { ok: true, window: { left: win.left, top: win.top, width: win.width, height: win.height, output: win.output, title: wt },
    page: { left: win.left, top: win.top + win.height - pageH, width: pageW, height: pageH },
    front: front ? { id: front.id, title: front.title, url: front.url } : null, tabs: tabs.map(t => ({ id: t.id, title: t.title, url: t.url, front: !!front && t.id === front.id })) };
}
// the helper exe's Windows path: rec look / watch run it directly (one-shot verbs), not through this queue
const helperExe = () => require('path').join(__dirname, 'bin', 'recorderd.exe');
async function windowInfo() {
  try {
    const info = await vscode.commands.executeCommand('agentEditor.recording.info');
    if (info && info.hwnd) { patched = true; return info; }
  } catch { }
  const hwnd = await new Promise(res => execFile('powershell.exe', ['-NoProfile', '-Command', `(Get-Process -Id ${process.ppid}).MainWindowHandle`],
    { windowsHide: true, timeout: 8000 }, (err, out) => res(!err && /^\d+/.test(out.trim()) && out.trim() !== '0' ? out.trim() : null)));
  return { hwnd, target: null };
}

// The agent the recording is for: the one whose terminal was used last in this window (tab names are the agents'
// tmux sessions), unless a request names one.
function lastAgent() {
  const t = vscode.window.activeTerminal;
  return t ? t.name : null;
}

async function start(opts = {}) {
  if (!rec) return { ok: false, error: 'recorder not ready' };
  if (opts.capMin) opts.capMin = Math.min(120, Math.max(0.1, Number(opts.capMin) || 0));   // no recording runs past two hours
  const asked = Date.now();
  if (opts.screenArea) core.log(rec.p, `start asked: ${opts.label || ''} by=${opts.by || 'user'}`);
  await ready;   // a start in the first seconds waits for the ffmpeg probe instead of failing
  const info = await windowInfo();
  const other = opts.window && opts.window.hwnd && String(opts.window.hwnd) !== String(info.hwnd) ? opts.window : null;
  // the editor's own red frame is drawn inside its window: cropped out; another app's frame is a separate window
  const crop = other ? 0 : patched ? settings().crop || info.crop || 6 : settings().crop;
  // The microphone opens only when the user has it on: an agent's request can ask for it, never switch it on.
  const micOn = cfg().get('microphoneOn') ? cfg().get('microphone') || null : null;
  const mic = opts.by && opts.by !== 'user' ? (opts.mic ? micOn : null) : micOn;
  const editor = /test/i.test(vscode.env.appRoot) || process.env.AGENT_RECORD_DIR ? 'test' : 'main';
  const target = opts.target || info.target || lastAgent();
  // another app: by default its screen area is recorded, so the live halo and ripples are in the video; the
  // 'window' setting records the window alone (covering windows stay out) and draws the halo in after the stop
  // The editor itself, started by the user: its visible screen area, inside its own red ring. Started by an agent: the
  // window alone (an app over the editor stays out of an agent's recording), with Windows 10's yellow capture border.
  const byUser = !opts.by || opts.by === 'user';
  // The flame recorder (mascot ring): a screen area the workbench measured (physical pixels on the editor's monitor):
  // one or more of the editor's windows, a browser tab's page, or the whole screen. Recorded through Desktop Duplication
  // (no yellow capture border); the workbench draws its own outline in the agent's colour, so no ring and no crop here.
  if (opts.screenArea && info.hwnd) {
    const a = await helper.ask('area', { hwnd: String(info.hwnd), inset: 0 }) || { output: Number(opts.screenArea.output) || 0 };   // no helper: the main screen
    const even = v => Math.max(2, Math.round(v) - (Math.round(v) % 2));
    const sa = opts.screenArea;
    let dda = { output: a.output, x: Math.max(0, Math.round(sa.x)), y: Math.max(0, Math.round(sa.y)), w: even(sa.w), h: even(sa.h) }, crop = 0, canvas = null;
    // Started by an agent: the editor window itself (Windows Graphics Capture) cropped to the area, so an app in front
    // of the editor stays out of the agent's video (Desktop Duplication records whatever is on screen there: a test
    // recording on 2026-12-16 caught the user's Chrome over the editor). The user's own drag keeps the screen area.
    // (the whole screen stays a screen area; crops count from the whole window, even where it runs past its monitor)
    // Off by default since 2026-12-20: Windows 10 draws a yellow frame round a window while it is captured this way and
    // it cannot be turned off (Erik: "the yellow frame should be removed"); the screen area has no frame, but an app in
    // front of the editor is then in the video too. The setting agentRecorder.agentWindowCapture = "window" brings it back.
    let stream = null;
    const mode = cfg().get('windowCapture') || 'stream';
    // Since 2026-12-20 (Erik: "if I ask you to record a window, nothing must be able to cover it", and no yellow frame):
    // a window, a tab or the browser is recorded from the window's own picture (the helper's stream: the window draws
    // itself into the frame, many times a second), so an app in front of it stays out and Windows draws no frame.
    // The editor's own browser is its own window: its picture comes from that window.
    // (the browser together with editor windows: two windows in one picture, so the screen area records them)
    if (mode === 'stream' && !opts.screen && !opts.mixed && sa.client && sa.client.cw > 0) {
      if (opts.browser) {
        const b = await helper.ask('browser', { hwnd: String(info.hwnd) }), wins = (b && b.list) || [];
        const tw = wins.find(w => / - Tern$/.test(w.title || '')) || wins[0];
        // the area cut to the browser's window (only the browser is in its picture), from the window's top-left
        const x0 = tw ? Math.max(sa.x, tw.left) : 0, y0 = tw ? Math.max(sa.y, tw.top) : 0, x1 = tw ? Math.min(sa.x + sa.w, tw.left + tw.width) : 0, y1 = tw ? Math.min(sa.y + sa.h, tw.top + tw.height) : 0;
        if (tw && x1 - x0 > 16 && y1 - y0 > 16) stream = { exe: helperExe(), hwnd: tw.hwnd, crop: { x: x0 - tw.left, y: y0 - tw.top, w: x1 - x0, h: y1 - y0 } };
      } else {
        const c = sa.client, cutW = c.w > sa.w + 1 ? 6 : 0, cutH = c.h > sa.h + 1 ? 6 : 0;
        const x = Math.max(0, c.x), y = Math.max(0, c.y);
        const w = Math.min(c.w, c.cw - x, Math.round(sa.w) - cutW), h = Math.min(c.h, c.ch - y, Math.round(sa.h) - cutH);
        if (w > 16 && h > 16) stream = { exe: helperExe(), hwnd: info.hwnd, crop: { x, y, w, h } };
      }
      if (stream) { dda = null; canvas = stream.crop.w > core.DEFAULTS.maxW || stream.crop.h > core.DEFAULTS.maxH ? core.fitSize(stream.crop.w, stream.crop.h) : null;
        core.log(rec.p, `stream area: hwnd ${stream.hwnd} crop ${JSON.stringify(stream.crop)} (${Date.now() - asked} ms after the ask)`); }
    }
    if (!stream && cfg().get('windowCapture') === 'window' && opts.by && opts.by !== 'user' && !opts.screen && sa.client && sa.client.cw > 0) {
      // (the workbench already keeps the outline and the tab bar out of the area it sends)
      const c = sa.client, l = Math.max(0, c.x), t = Math.max(0, c.y);
      // the part on the monitor (sa is cut to it): where the monitor cut the area, 6 px more stay out, so the window's
      // own edge there (its border in the agent's colour) is not in the video either
      const cutW = c.w > sa.w + 1 ? 6 : 0, cutH = c.h > sa.h + 1 ? 6 : 0;
      let w = Math.min(c.w, c.cw - l, Math.round(sa.w) - cutW), h = Math.min(c.h, c.ch - t, Math.round(sa.h) - cutH);
      w -= w % 2; h -= h % 2;   // even content, the rest goes to the right and bottom crop: the frame is never resampled
      // (window pixels from the client's top-left; ww/wh: the window capture adds a thin frame round it, split evenly)
      crop = { left: l, top: t, right: c.cw - l - w, bottom: c.ch - t - h, ww: c.cw, w, h };
      canvas = w > core.DEFAULTS.maxW || h > core.DEFAULTS.maxH ? core.fitSize(w, h) : null;   // up to 1080p pixels stay 1:1
      dda = null;
      core.log(rec.p, `agent area: client ${JSON.stringify(c)} screen ${JSON.stringify({ x: Math.round(sa.x), y: Math.round(sa.y), w: Math.round(sa.w), h: Math.round(sa.h) })} -> crop ${JSON.stringify(crop)}`);
    }
    // by: the agent that asked (rec start --target / --tab) or the user's own drag
    const res = await rec.start({ by: opts.by || 'user', session: opts.session || null, target, project: opts.project || null, hwnd: info.hwnd, mic, editor,
      reason: opts.reason || null, capMin: opts.capMin, fps: opts.fps, crop, canvas, dda, stream, window: { app: 'Agent Editor', title: String(opts.label || 'flame recording'), area: !stream, stream: !!stream, flame: true } });
    if (!res.ok && !opts.quiet) vscode.window.showWarningMessage(`Recording: ${res.busy ? `already recording for ${res.target || res.by}` : res.error}`);
    show();
    return res;
  }
  const area = other ? (cfg().get('otherAppCapture') !== 'window' ? await helper.ask('area', { hwnd: String(other.hwnd) }) : null)
    : byUser && info.hwnd ? await helper.ask('area', { hwnd: String(info.hwnd), inset: info.ringPx || 0 }) : null;
  const dda = area ? { output: area.output, x: area.left, y: area.top, w: area.width, h: area.height } : null;
  // window capture keeps the window's own size unless told: the fit inside 1080p of its size now
  const size = dda ? null : await helper.ask('area', { hwnd: String(other ? other.hwnd : info.hwnd), inset: 0 });
  const cb = info.cropBox && !other ? info.cropBox : { left: crop, top: crop, right: crop, bottom: crop };
  const cw = size ? size.width - (Number(cb.left) || 0) - (Number(cb.right) || 0) : 0, ch = size ? size.height - (Number(cb.top) || 0) - (Number(cb.bottom) || 0) : 0;
  const canvas = cw > core.DEFAULTS.maxW || ch > core.DEFAULTS.maxH ? core.fitSize(cw, ch) : null;   // up to 1080p pixels stay 1:1
  const res = await rec.start({ by: opts.by || 'user', session: opts.session || null, target, project: opts.project || null, hwnd: other ? other.hwnd : info.hwnd, mic, editor,
    reason: opts.reason || null, capMin: opts.capMin, fps: opts.fps, canvas, crop: info.cropBox && !other ? info.cropBox : crop, dda,
    window: other ? { app: other.app, title: other.title, ...(area ? { area: true } : {}) } : null });
  if (res.ok && other) helper.send({ cmd: 'frame', hwnd: String(other.hwnd), label: String(target || 'no agent').replace(/ v\S+$/, ''), t0: Date.now(),
    color: agentColor(target), halo: !!area, ...(area ? {} : { log: require('path').join(res.dir, 'cursor.csv') }) });
  if (res.busy && !res.id) return res;   // a second click while the first start is still opening
  if (!res.ok && !opts.quiet) vscode.window.showWarningMessage(`Recording: ${res.busy ? `already recording for ${res.target || res.by}` : res.error}`);
  else if (res.micWhy && !opts.quiet) vscode.window.showWarningMessage(`Recording without the microphone: ${res.micWhy}`);
  show();
  return res;
}
// A recording another window owns is stopped by that window: the request goes through the queue.
async function stop(by = 'user', session = null, askedBy = null) {
  if (!rec) return { ok: false };
  const r = rec.stop({ by, session });
  if (r.elsewhere) {
    if (await rec.ownerAlive(rec.state())) { core.enqueue(rec.p, { cmd: 'stop', by, session, askedBy, forwarded: true }); return { ok: true, id: r.id, forwarded: true }; }
    await rec.recover();   // the owner window is gone: end and finish its recording here
  }
  show();
  return r.elsewhere ? { ok: true, id: r.id } : r;
}
async function toggle() {
  if (!rec) return;
  const st = rec.state();
  if (st.state !== 'idle' && st.owner && st.owner !== owner) {
    if (await rec.ownerAlive(st)) return vscode.window.showInformationMessage('Recording: another editor window is recording; stop it there.');
    await rec.recover();   // its window is gone: finish that one, then start here
  }
  return rec.state().state === 'idle' ? start() : stop('user');
}

async function pickMic() {
  const ff = await core.findFfmpeg(cfg().get('ffmpegPath'));
  if (!ff) return vscode.window.showErrorMessage('Recording: ffmpeg 8.1 or newer was not found');
  const items = core.micChoices(await core.listMics(ff)).map(m => ({ label: m.name, description: m.handsFree ? 'hands-free: switches a headset to call mode' : '' }));
  const off = { label: 'No microphone', description: 'record the screen only' };
  const pick = await vscode.window.showQuickPick([off, ...items], { placeHolder: 'Microphone for recordings (only this exact device is ever opened)' });
  if (!pick) return;
  await cfg().update('microphone', pick === off ? '' : pick.label, vscode.ConfigurationTarget.Global);
  await cfg().update('microphoneOn', pick !== off, vscode.ConfigurationTarget.Global);
  show(true);
}

function fmt(ms) { const s = Math.max(0, Math.floor(ms / 1000)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; }
function show(force) {
  if (!rec || !item) return;
  const all = rec.state();
  // Another window's recording is not this window's: here it shows as idle (no frame, no halo), with a note.
  const st = all.state !== 'idle' && all.owner && all.owner !== owner ? { state: 'idle', error: 'recording in another window' } : all;
  const key = JSON.stringify([st.state, st.id, st.target, st.liveAt, st.error, st.mic]);
  // Report on change, every poll in the first 30 s until the button is confirmed visible, and every 10 s after that
  // (the workbench re-attaches the button if its title bar dropped it).
  const now = Date.now(), early = now - activatedAt < 30000 && lastVisible !== true && lastVisible !== 'none';
  if (force || key !== lastPushed || early || now - lastPushAt > 10000) {
    lastPushed = key; lastPushAt = now;
    // the status bar item stays the control until the workbench says its title-bar button is really visible
    vscode.commands.executeCommand('agentEditor.recording.setState', { state: st.state, target: st.target, started: st.started, liveAt: st.liveAt, mic: st.mic, window: st.window || null, color: agentColor(st.target), error: st.error || (st.lastResult && st.lastResult.state === 'failed' ? 'nothing was recorded' : undefined) })
      .then(visible => { if (visible === true) item.hide(); else item.show(); if (visible !== lastVisible) { lastVisible = visible; core.log(rec.p, `title-bar button visible: ${visible}`); } },
        e => { item.show(); if (lastVisible !== 'none') { lastVisible = 'none'; core.log(rec.p, `title-bar button unavailable: ${e && e.message}`); } });
  }
  let text, tip;
  if (st.state === 'recording') { text = `$(record) ${fmt(Date.now() - Date.parse(st.liveAt || st.started))} ${st.target || ''}`.trim(); tip = `Recording for ${st.target || 'no agent'}${st.mic ? ' with the microphone' : ''}. Click to stop.`; }
  else if (st.state === 'starting') { text = '$(loading~spin) REC'; tip = 'Starting the recording'; }
  else if (st.state === 'stopping') { text = '$(loading~spin) Saving'; tip = 'Saving the recording'; }
  else { text = `$(circle-large-outline) REC${cfg().get('microphoneOn') ? ' $(mic)' : ''}`; tip = 'Record this window (and the microphone when on)'; }
  if (!force && text === lastShown) return;
  lastShown = text; item.text = text; item.tooltip = tip;
  item.backgroundColor = st.state === 'recording' ? new vscode.ThemeColor('statusBarItem.errorBackground') : undefined;
}

// Requests from agents. A request naming an agent session is taken by the window that shows that agent's terminal;
// otherwise the focused window takes it after 2 s, and any window after 4 s.
function accept(req) {
  const age = Date.now() - (req.at || 0);
  if (req.cmd !== 'start' && rec.state().owner === owner) return true; // stop/status go to the window that records
  if (req.cmd === 'targets') return true;   // read only: the first window answers at once
  // a window or tab by name: the editor window that has it open (any window after 4 s, which then answers "not open")
  if (req.pick && (req.pick.browser || req.pick.screen || req.pick.all)) return true;
  if (req.pick && req.pick.page && age > 1000) return true;   // a tab of the editor's own browser is no editor tab: no window matches it   // the editor's own browser: the window that has it answers (one window in practice)
  if (req.pick) return vscode.window.tabGroups.all.some(g => g.tabs.some(t => (req.pick.names || []).some(n => t.label.toLowerCase() === String(n).toLowerCase()))) || age > 4000;
  if (vscode.window.terminals.some(t => t.name && (t.name === req.session || t.name === req.label))) return true;
  if (vscode.window.state.focused && age > 2000) return true;
  return age > 4000;
}
async function poll() {
  if (!rec || polling) return;
  polling = true;
  try {
    if (Date.now() - lastSweep > 60000) { lastSweep = Date.now(); core.sweepQueue(rec.p); }
    const now = rec.state();
    if (now.state !== 'idle' && now.owner !== owner && Date.now() - lastOrphanCheck > 10000) {   // its window closed mid-recording?
      lastOrphanCheck = Date.now();
      await rec.recover();
    }
    for (const { req, answer } of core.claimRequests(rec.p, owner, accept)) {
    let res;
    try {
      if (req.cmd === 'start' && req.pick) {   // an editor window or a browser tab by name: the flame recorder records it
        const who = { agent: req.agent || { name: String(req.by || 'agent').replace(/ v\S+$/, ''), version: (String(req.by || '').match(/ (v\S+)$/) || [])[1] },
          by: req.by || 'agent', session: req.session || null, capMin: req.capMin, fps: req.fps, reason: req.reason, project: req.project, mic: !!req.mic };
        if (req.pick.all) res = await flame({ op: 'start', all: true, ...who }) || { ok: false, error: 'no answer from the editor' };
        else if (req.pick.screen) res = await flame({ op: 'start', screen: true, ...who }) || { ok: false, error: 'no answer from the editor' };
        else if (req.pick.browser === 'whole') res = await flame({ op: 'start', browser: 'whole', ...who }) || { ok: false, error: 'no answer from the editor' };
        else {
          res = await flame({ op: 'start', names: req.pick.names, page: !!req.pick.page, ...who }) || { ok: false, error: 'no answer from the editor' };
          // not an editor tab: a tab of the editor's own browser (its tabs are not editor tabs), by title or address
          if (req.pick.page && res && res.ok === false && !res.ambiguous && /no window or tab named/.test(res.error || '')) {
            const b = await browserInfo(), q = String(req.pick.names[0] || '').toLowerCase();
            const hits = b.ok ? b.tabs.filter(t => (t.title || '').toLowerCase().includes(q) || (t.url || '').toLowerCase().includes(q)) : [];
            if (hits.length > 1) res = { ok: false, ambiguous: true, error: `"${req.pick.names[0]}" matches ${hits.length} browser tabs`, candidates: hits.map(t => t.title) };
            else if (hits.length === 1 && !hits[0].front) res = { ok: false, error: `the browser tab "${hits[0].title}" is not in front; ask the user to switch to it (an agent does not switch tabs: it would take the user's keyboard focus)` };
            else if (hits.length === 1) res = await flame({ op: 'start', browser: 'tab', tabId: hits[0].id, ...who });
            else if (b.ok) res = { ...res, candidates: [...(res.candidates || []), ...b.tabs.map(t => 'browser tab: ' + t.title)] };
          }
        }
        if (res.error === 'the editor did not answer in time') flame({ op: 'stop' });   // late start: stopped, so a retry is not refused as busy
      }
      else if (req.cmd === 'targets') {
        const tabs = await withinTime(vscode.commands.executeCommand('agentEditor.recording.targets').then(r => r, () => null), 5000);
        const b = await withinTime(browserInfo(), 4000);
        res = { ok: true, tabs: tabs || [], windows: await helper.windows(), hwnd: String((await windowInfo()).hwnd || ''), helper: helperExe(), browser: b && b.ok ? b : null };
      }
      else if (req.cmd === 'start' && req.window) {
        const w = core.matchWindow(await helper.windows(), req.window);
        res = w ? await start({ by: req.by || 'agent', session: req.session || null, target: req.target || req.by, project: req.project, reason: req.reason, mic: !!req.mic, capMin: req.capMin, fps: req.fps, quiet: true, window: w })
          : { ok: false, error: `no open window matches "${req.window}" (rec windows lists them)` };
        if (res.ok && w) res.window = `${w.app}: ${w.title}`;
      }
      else if (req.cmd === 'start') res = await start({ by: req.by || 'agent', session: req.session || null, target: req.target || req.by, project: req.project, reason: req.reason, mic: !!req.mic, capMin: req.capMin, fps: req.fps, quiet: true });
      else if (req.cmd === 'windows') res = { ok: true, windows: await helper.windows() };
      else if (req.cmd === 'stop' && (await flame({ op: 'live' })).live) {
        // a flame recording (outline, island, pieces) ends through the workbench, so no next piece starts; asked
        // between two pieces too, when the recorder itself is idle for a moment. Its owner stops it, or anyone the
        // user asked (`rec stop --any` comes as the user).
        const own = (await flame({ op: 'live' })).owner || {}, st = rec.state(), by = req.by || 'agent';
        const mine = by === 'user' || own.by === by || (!!req.session && own.session === req.session);
        res = !mine ? { ok: false, error: `recording belongs to ${own.by}; \`rec stop --any\` if the user asked you to stop it` }
          : { ...(await flame({ op: 'stop' }) || {}), ok: true, id: own.id || st.id || st.last, askedBy: req.askedBy || null };
        if (res.ok) core.log(rec.p, `stop ${res.id}: asked by ${req.askedBy || by}`);
      }
      else if (req.cmd === 'stop') {
        res = req.forwarded && rec.state().owner !== owner ? { ok: false, error: 'not recording here' } : await stop(req.by || 'agent', req.session, req.askedBy || null);
        if (res && res.ok && req.askedBy) core.log(rec.p, `stop ${res.id}: asked by ${req.askedBy} (the user asked)`);
      }
      else if (req.cmd === 'open') {
        res = { ok: !!(await vscode.commands.executeCommand('agentEditor.filePanel.open', req.path)) };
        if (res.ok && req.place) res.placed = !!(await vscode.commands.executeCommand('agentEditor.filePanel.place', req.place, req.path));   // e.g. the reference on the left half
      }
      else if (req.cmd === 'browser') {   // the user's "open a browser": the browser window over the agents (one, reused); req.place sets its size/side
        const open = vscode.window.tabGroups.all.some(g => g.tabs.some(t => t.label === 'Browser'));
        if (!open) await vscode.commands.executeCommand('agentEditor.browser.openTile');   // never a second browser window (Knox 2026-12-19)
        const placed = req.place ? !!(await vscode.commands.executeCommand('agentEditor.browser.place', req.place)) : true;
        res = { ok: placed, already: open && !req.place, error: placed ? undefined : 'the browser window could not be placed' };
      }
      else res = { ok: true, state: rec.state() };
    } catch (e) { res = { ok: false, error: e.message }; }
    answer(res);
    }
    show();
  } finally { polling = false; }
}

// After a save, hand the recording to the note pipeline in WSL at low priority. If WSL is down the job file stays
// in jobs/ and `rec process --pending` picks it up later.
function processInWsl(arg) {
  if (!cfg().get('processAutomatically')) return;
  try {
    // The root goes along (a test editor processes its own folder) as an environment variable, never inside the
    // command text, so no folder name can change the command. arg is a generated id or --pending.
    if (!/^(--pending|[\w-]+)$/.test(arg)) return;
    const env = { ...process.env, REC_ROOT_WIN: rec.p.root, WSLENV: [process.env.WSLENV, 'REC_ROOT_WIN'].filter(Boolean).join(':') };
    const ch = spawn('wsl.exe', ['-e', 'bash', '-lc', `command -v rec >/dev/null && nice -n 10 rec --root "$REC_ROOT_WIN" process ${arg}`], { windowsHide: true, detached: true, stdio: 'ignore', env });
    ch.unref();
  } catch { }
}
function onChange(st) {
  if (st.state === 'idle' && st.owner !== owner) helper.send({ cmd: 'clear' });
  if (st.state === 'recording' && st.owner === owner && st.window && st.videoStartMs) helper.send({ cmd: 'live', t0: st.videoStartMs });
  if (st.state === 'idle' && st.lastResult && st.lastResult.state === 'saved') {
    helper.send({ cmd: 'clear' });
    const id = st.lastResult.id, dir = st.lastResult.dir;
    if (dir && require('fs').existsSync(require('path').join(dir, 'cursor.csv')) && rec.ffmpeg)
      core.drawHalo(rec.ffmpeg, dir).then(ok => { core.log(rec.p, `halo ${id}: ${ok ? 'drawn' : 'skipped'}`); processInWsl(id); }, () => processInWsl(id));
    else processInWsl(id);
  }
  setTimeout(show, 0);
}

// The colour of the agent a recording is for: its pin colour, from the agent-files day records (newest first).
const colorCache = new Map();   // label -> [colour, time]: the day files are read at most once a minute per agent
function agentColor(label) {
  const hit = colorCache.get(label); if (hit && Date.now() - hit[1] < 60000) return hit[0];
  const c = agentColorRead(label); colorCache.set(label, [c, Date.now()]); return c;
}
function agentColorRead(label) {
  const name = String(label || '').replace(/ v\S+$/, '');
  const dir = require('path').join(process.env.USERPROFILE || '', '.claude', 'agent-files', 'sessions');
  try {
    for (const f of require('fs').readdirSync(dir).filter(n => /^\d{4}-\d{2}-\d{2}\.json$/.test(n)).sort().reverse().slice(0, 7)) {
      const day = core.readJson(require('path').join(dir, f), {});
      const s = (day.sessions || []).filter(x => x.name === name && /^#[0-9a-f]{6}$/i.test(x.color || '')).pop();
      if (s) return s.color;
    }
  } catch { }
  return '#E0533C';   // no agent known: the recorder's own red
}

// recorderd.exe: the Ctrl+Alt+R picker and the frame and pill around another app's window (helper/recorderd.cs).
// One per editor window; only the first registers the shortcut. A test editor runs it without the shortcut.
const helper = {
  proc: null, buf: '', waiting: new Map(), seq: 0,
  start() {
    const exe = require('path').join(__dirname, 'bin', 'recorderd.exe');
    if (process.platform !== 'win32' || !require('fs').existsSync(exe)) return;
    const args = ['--parent', String(process.pid)];
    const testEditor = !!process.env.AGENT_RECORD_DIR, wanted = cfg().get('globalShortcut') !== false;
    if (testEditor || !wanted) args.push('--no-hotkey');
    core.log(rec.p, `helper: shortcut ${testEditor || !wanted ? 'off' : 'on'} (test editor ${testEditor}, setting ${cfg().get('globalShortcut')})`);
    try { this.proc = spawn(exe, args, { windowsHide: true, stdio: ['pipe', 'pipe', 'ignore'] }); } catch { return; }
    this.proc.on('error', () => { this.proc = null; });
    this.proc.on('exit', () => { this.proc = null; });
    this.proc.stdin.on('error', () => { });
    this.proc.stdout.on('data', d => {
      this.buf += d; let i;
      while ((i = this.buf.indexOf('\n')) >= 0) { const line = this.buf.slice(0, i).trim(); this.buf = this.buf.slice(i + 1); if (line) { try { this.event(JSON.parse(line)); } catch { } } }
    });
  },
  send(m) { try { if (this.proc) this.proc.stdin.write(JSON.stringify(m) + '\n'); } catch { } },
  ask(cmd, extra, key) {   // one request with an answer: {cmd, id} -> {ev: <key>, id}
    if (!this.proc) return Promise.resolve(null);
    const id = ++this.seq;
    return new Promise(res => { this.waiting.set(id, res); this.send({ cmd, id, ...extra }); setTimeout(() => { if (this.waiting.delete(id)) res(null); }, 5000); });
  },
  windows() {
    if (!this.proc) return Promise.resolve([]);
    const id = ++this.seq;
    return new Promise(res => { this.waiting.set(id, res); this.send({ cmd: 'windows', id }); setTimeout(() => { if (this.waiting.delete(id)) res([]); }, 5000); });
  },
  async event(e) {
    if (e.ev === 'ready' && rec) { core.log(rec.p, `helper ready: Ctrl+Alt+R ${e.hotkey ? 'registered' : 'not registered (off, or another program holds it)'}`); return; }
    if (e.ev === 'windows') { const r = this.waiting.get(e.id); if (r) { this.waiting.delete(e.id); r(e.windows || []); } return; }
    if (e.ev === 'area' || e.ev === 'browser') { const r = this.waiting.get(e.id); if (r) { this.waiting.delete(e.id); r(e); } return; }
    if (e.ev === 'hotkey') { const st = rec && rec.state(); return st && st.state !== 'idle' ? stop('user') : this.send({ cmd: 'pick' }); }
    if (e.ev === 'pick') return start({ by: 'user', window: e });
    if (e.ev === 'stop' || e.ev === 'gone') return stop('user');
    if (e.ev === 'minimized' && rec) core.log(rec.p, `window ${e.on ? 'minimized: recording paused' : 'restored'}`);
  },
  stop() { try { if (this.proc) this.proc.kill(); } catch { } this.proc = null; },
};

function activate(context) {
  try {
    const r = root();
    fs.mkdirSync(core.paths(r).queue, { recursive: true });
    rec = new core.Recorder({ root: r, ffmpeg: null, owner, settings: settings(), onChange });
    // where live view finds the helper exe and this editor's window (rec look reads it; written once per start)
    windowInfo().then(i => { try { core.writeJson(require('path').join(rec.p.control, 'helper.json'), { exe: helperExe(), hwnd: String(i.hwnd || ''), at: Date.now() }); } catch { } }).catch(() => { });
  } catch (e) { vscode.window.showErrorMessage(`Recording: ${e.message}`); return; }
  // Probe ffmpeg, the encoder and leftovers off the startup path; a recording left by a crashed window is finished.
  let warmed;
  ready = new Promise(res => { warmed = res; });
  activatedAt = Date.now();
  warm = setTimeout(async () => {
    try {
      rec.ffmpeg = await core.findFfmpeg(cfg().get('ffmpegPath'));
      if (rec.ffmpeg) await core.pickEncoder(rec.ffmpeg);
    } catch (e) { core.log(rec.p, `ffmpeg probe failed: ${e && e.message}`); } finally { warmed(); }   // a start never waits forever
    if (rec.ffmpeg) await rec.recover();
    rewindStart().catch(e => core.log(rec.p, `rewind ring: ${e && e.message}`));
    rewind.timer = setInterval(() => { try { rewindTick(); } catch { } }, 5000);
    // notes left unmade (WSL was down, the editor closed mid-processing) are made now
    try { if (fs.readdirSync(rec.p.jobs).some(n => n.endsWith('.json'))) processInWsl('--pending'); } catch { }
    show(true);
  }, 3000);
  item = vscode.window.createStatusBarItem('agentRecorder.status', vscode.StatusBarAlignment.Left, 1000);
  item.name = 'Recording'; item.command = 'agentRecorder.toggle'; item.show();
  helper.start();
  context.subscriptions.push({ dispose: () => helper.stop() });
  context.subscriptions.push(item,
    vscode.commands.registerCommand('agentRecorder.toggle', toggle),
    vscode.commands.registerCommand('agentRecorder.start', o => start(o || {})),
    vscode.commands.registerCommand('agentRecorder.stop', () => stop('user')),
    vscode.commands.registerCommand('agentRecorder.state', () => rec.state()),
    vscode.commands.registerCommand('agentRecorder.browser', () => browserInfo()),
    // is this browser tab in front? (a tab in the background reads outerWidth 0) true / false / null: unknown
    vscode.commands.registerCommand('agentRecorder.browserTab', async id => {
      const t = (await cdpList()).find(x => x.id === id); if (!t) return { ok: true, front: false, gone: true };
      const v = await cdpEval(t.webSocketDebuggerUrl, 'outerWidth'); return { ok: true, front: typeof v === 'number' ? v > 0 : null };
    }),
    vscode.commands.registerCommand('agentRecorder.pickMicrophone', pickMic),
    vscode.commands.registerCommand('agentRecorder.toggleMicrophone', async () => {
      if (!cfg().get('microphone')) return pickMic();
      await cfg().update('microphoneOn', !cfg().get('microphoneOn'), vscode.ConfigurationTarget.Global); show(true);
    }),
    vscode.commands.registerCommand('agentRecorder.openFolder', () => vscode.env.openExternal(vscode.Uri.file(rec.p.root))),
    vscode.workspace.onDidChangeConfiguration(e => { if (e.affectsConfiguration('agentRecorder')) { Object.assign(rec.s, settings()); show(true); } }));
  timer = setInterval(() => poll().catch(() => { }), POLL_MS);
  show(true);
}

// ---- the rewind ring (2026-12-20, for desktop use: an agent looks back at the last 10 minutes of the screen) ----
// While Agent Editor is open, one editor window keeps a small, always-on recording of the whole screen: 4 frames a
// second, 1280 px wide, 10 s pieces in %LOCALAPPDATA%\AgentEditor\desktop-agent\rewind, the newest 60 kept (10 min),
// with index.json listing them. The screen through Desktop Duplication straight to the GPU encoder: about 0.5% CPU.
// When the PC is locked the capture fails and the ring retries every 15 s (paused while locked). Setting:
// agentRecorder.rewind (default on).
const rewind = { child: null, timer: null, watch: null, dir: null, stopped: false, dur: {}, size: null };
function rewindDir() {
  const base = process.env.LOCALAPPDATA || path.join(require('os').homedir(), 'AppData', 'Local');
  return path.join(base, 'AgentEditor', 'desktop-agent', 'rewind');
}
function rewindIndex() {
  const dir = rewind.dir, SEG = 10000, KEEP = 60;
  let files = [];
  try { files = fs.readdirSync(dir).filter(n => /^seg-\d+\.mp4$/.test(n)).sort(); } catch { return; }
  const done = files;   // a seg- file is renamed only once ffmpeg listed it as finished
  for (const n of done.slice(0, Math.max(0, done.length - KEEP))) { try { fs.unlinkSync(path.join(dir, n)); } catch { } }
  const sz = rewind.size || { w: 1280, h: 720 };
  const keep = done.slice(-KEEP).map(n => { const t = Number(n.slice(4, -4)); return { file: n, start: t, end: t + (rewind.dur[n] || SEG), width: sz.w, height: sz.h, fps: 4 }; });
  // written as a temp file renamed over the old one (core.writeJson), so a reader never sees half of it
  try { core.writeJson(path.join(dir, 'index.json'), { width: sz.w, height: sz.h, fps: 4, segment_ms: SEG, updated: Date.now(), live: !!rewind.child, segments: keep }); } catch { }
}
function rewindLockOk() {
  // one editor window runs it: the owner's pid in rewind.lock; a dead owner's lock is taken over
  const lock = path.join(rewind.dir, 'rewind.lock');
  try {
    const pid = Number(fs.readFileSync(lock, 'utf8'));
    if (pid && pid !== process.pid) { try { process.kill(pid, 0); return false; } catch { } }
  } catch { }
  try { fs.writeFileSync(lock, String(process.pid)); return true; } catch { return false; }
}
async function rewindStart() {
  if (rewind.stopped || rewind.child || !rec) return;
  if (!cfg().get('rewind')) return core.log(rec.p, 'rewind ring: off in the settings');
  if (/[\\/]test[\\/]|fast-app|-test\b/i.test(vscode.env.appRoot) || process.env.AGENT_RECORD_DIR) return;   // test editors keep no ring
  if (!rec.ffmpeg) rec.ffmpeg = await core.findFfmpeg(cfg().get('ffmpegPath')).catch(() => null);
  if (!rec.ffmpeg) return core.log(rec.p, 'rewind ring: no ffmpeg found');
  rewind.dir = rewindDir(); fs.mkdirSync(rewind.dir, { recursive: true });
  if (!rewindLockOk()) return core.log(rec.p, 'rewind ring: another editor window keeps it');
  const enc = await core.pickEncoder(rec.ffmpeg).catch(() => 'libx264');
  const gpu = enc === 'h264_nvenc' || enc === 'h264_amf';
  // ffmpeg writes numbered parts and lists each finished one with its start and end (seconds from its own start);
  // rewindTick renames them seg-<epoch ms of its first frame>.mp4 and writes index.json
  for (const n of fs.readdirSync(rewind.dir)) if (/^part-\d+\.mp4$|^parts\.csv$/.test(n)) { try { fs.unlinkSync(path.join(rewind.dir, n)); } catch { } }
  rewind.startMs = Date.now() + 400; const pattern = path.join(rewind.dir, 'part-%06d.mp4');
  const v = `ddagrab=output_idx=0:framerate=4:draw_mouse=1,hwdownload,format=bgra,scale=1280:-2:flags=bilinear,format=yuv420p`;
  // no frame held back in the encoder (no lookahead, no B-frames), so a piece's file is made when its first frame
  // comes in and its creation time is that frame's time (Kestrel measured ~1 s late with the encoder's default delay)
  const venc = enc === 'h264_nvenc' ? ['-c:v', enc, '-preset', 'p2', '-tune', 'll', '-delay', '0', '-zerolatency', '1', '-bf', '0', '-rc', 'vbr', '-cq', '32', '-b:v', '0', '-maxrate', '1500k', '-bufsize', '3M']
    : gpu ? ['-c:v', enc, '-bf', '0'] : ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '32'];
  const args = ['-hide_banner', '-loglevel', 'error', '-y', '-filter_complex', `${v}[v]`, '-map', '[v]', ...venc, '-r', '4', '-g', '40', '-force_key_frames', 'expr:gte(t,n_forced*10)',
    '-f', 'segment', '-segment_time', '10', '-reset_timestamps', '1', '-segment_format', 'mp4',
    '-segment_list', path.join(rewind.dir, 'parts.csv'), '-segment_list_type', 'csv', '-segment_list_flags', 'live', pattern];
  const child = require('child_process').spawn(rec.ffmpeg, args, { windowsHide: true, stdio: ['pipe', 'ignore', 'pipe'] });
  rewind.child = child; let err = '';
  child.on('error', () => { }); child.stdin.on('error', () => { });
  child.stderr.on('data', d => { err = (err + d).slice(-1000); });
  try { const os = require('os'); child.on('spawn', () => { try { os.setPriority(child.pid, os.constants.priority.PRIORITY_BELOW_NORMAL); } catch { } }); } catch { }
  core.log(rec.p, `rewind ring started (${enc}, pid ${child.pid})`);
  child.once('close', code => {
    if (rewind.child === child) rewind.child = null;
    if (!rewind.stopped) { if (code) core.log(rec.p, `rewind ring stopped (exit ${code}${err ? ': ' + err.trim().slice(0, 160) : ''}); retry in 15 s`); setTimeout(() => rewindStart().catch(() => { }), 15000); }
  });
}
function rewindTick() {
  // ffmpeg numbers pieces; they are renamed to their real start time (epoch ms, from the file's birth) once done, then indexed
  if (!rewind.dir) return;
  let rows = [];
  try { rows = fs.readFileSync(path.join(rewind.dir, 'parts.csv'), 'utf8').split(/\r?\n/).filter(Boolean).map(l => l.split(',')); } catch { }
  for (const [file, start, end] of rows) {
    const src = path.join(rewind.dir, path.basename(file || ''));
    if (!/^part-\d+\.mp4$/.test(path.basename(src)) || !fs.existsSync(src)) continue;
    // its start: when ffmpeg opened the file, which is when its first frame came in (the clock at launch drifts)
    let t; try { t = Math.round(fs.statSync(src).birthtimeMs); } catch { }
    if (!(t > 0)) t = Math.round(rewind.startMs + Number(start) * 1000);
    const dur = Math.max(1, Math.round((Number(end) - Number(start)) * 1000)) || 10000;
    rewind.dur[`seg-${String(t).padStart(13, '0')}.mp4`] = dur;
    try { fs.renameSync(src, path.join(rewind.dir, `seg-${String(t).padStart(13, '0')}.mp4`)); } catch { }
  }
  if (!rewind.size && rec && rec.ffmpeg) {
    const first = fs.readdirSync(rewind.dir).find(n => /^seg-\d{13}\.mp4$/.test(n));
    if (first) require('child_process').execFile(path.join(path.dirname(rec.ffmpeg), 'ffprobe.exe'), ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', path.join(rewind.dir, first)],
      { windowsHide: true, timeout: 5000 }, (e, out) => { const m = String(out || '').match(/(\d+),(\d+)/); if (m) rewind.size = { w: Number(m[1]), h: Number(m[2]) }; });
  }
  rewindIndex();
}
function rewindStop() {
  rewind.stopped = true; clearInterval(rewind.timer);
  if (rewind.child) { try { rewind.child.stdin.write('q'); } catch { } const c = rewind.child; setTimeout(() => { try { if (c.exitCode === null) c.kill(); } catch { } }, 3000); }
  try { if (rewind.dir && Number(fs.readFileSync(path.join(rewind.dir, 'rewind.lock'), 'utf8')) === process.pid) fs.unlinkSync(path.join(rewind.dir, 'rewind.lock')); } catch { }
}

function deactivate() {
  clearInterval(timer); clearTimeout(warm);
  try { rewindStop(); } catch { }
  // A window closing mid-recording stops its own recording cleanly; ffmpeg would otherwise run to its cap.
  try { if (rec && rec.child) rec.stop({ by: 'user' }); } catch { }   // writes "q" at once; ffmpeg finishes the file
}

module.exports = { activate, deactivate };

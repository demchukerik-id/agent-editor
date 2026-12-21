#!/usr/bin/env node
// motion-check: run scripted actions on a web page and record what the screen does, then reduce the recording to
// what an agent can read in seconds: a frame-timing report (hitches), the motion curve (pops and stalls), long
// tasks and layout shifts, and one contact sheet of the frames that matter.
//
// Usage:
//   node record.mjs --url file:///path/page.html --actions steps.mjs --out DIR [--size 1440x900] [--scale 1]
//   node record.mjs --cdp http://127.0.0.1:9399 --actions steps.mjs --out DIR     (attach to a running Chromium/Electron)
// steps.mjs: export default async (p) => { await p.click('#toggle'); await p.wait(1500); p.mark('back'); ... }
//   p.click(sel|[x,y]) p.drag([x,y],[dx,dy],{ms,mods}) p.key(key,{mods}) p.type(text) p.move([x,y]) p.wait(ms)
//   p.eval(js) p.mark(name)   — marks label the timeline so the report says which action a hitch belongs to.
// No npm packages: raw DevTools protocol (Node 22+ WebSocket) and ffmpeg for the sheet.
import { spawn, execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync, rmSync, existsSync, readdirSync, statSync } from 'node:fs';
import { join, resolve, dirname, basename } from 'node:path';
import { homedir } from 'node:os';
import { pathToFileURL } from 'node:url';
// ffmpeg: $FFMPEG, else PATH, else a winget Gyan.FFmpeg install (PATH can point at an old version folder that is gone).
const FFMPEG = process.env.FFMPEG || (() => {
  try { execFileSync(FFMPEG, ['-version'], { stdio: 'ignore' }); return 'ffmpeg'; } catch {}
  const pk = join(process.env.LOCALAPPDATA || '', 'Microsoft', 'WinGet', 'Packages');
  try { for (const d of readdirSync(pk)) if (d.startsWith('Gyan.FFmpeg')) for (const v of readdirSync(join(pk, d))) {
    const exe = join(pk, d, v, 'bin', 'ffmpeg.exe'); if (existsSync(exe)) return exe; } } catch {}
  return 'ffmpeg';
})();
// drawtext needs an explicit font on Windows: winget ffmpeg builds have no fontconfig default config.
const FONT = process.platform === 'win32' ? ":fontfile='C\\:/Windows/Fonts/consola.ttf'" : '';

const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : d; };
const out = resolve(arg('out', 'motion-out')), actions = arg('actions'), [W, H] = arg('size', '1440x900').split('x').map(Number);
if (!actions || (!arg('url') && !arg('cdp'))) { console.error('usage: --url URL | --cdp http://host:port, --actions steps.mjs, --out DIR'); process.exit(2); }
rmSync(out, { recursive: true, force: true }); mkdirSync(join(out, 'frames'), { recursive: true });
// Runs older than 7 days next to this one go: the shared motion-check folder grew to 100 runs, 3.4 GB (2026-11-30).
// Only inside a folder named motion-check, and only folders that hold a run (frames/ or report.txt).
if (basename(dirname(out)).toLowerCase() === 'motion-check') {
  for (const name of readdirSync(dirname(out))) {
    const dir = join(dirname(out), name);
    try {
      if (dir !== out && statSync(dir).isDirectory() && Date.now() - statSync(dir).mtimeMs > 7 * 864e5
          && (existsSync(join(dir, 'frames')) || existsSync(join(dir, 'report.txt')))) rmSync(dir, { recursive: true, force: true });
    } catch {}
  }
}
const sleep = ms => new Promise(r => setTimeout(r, ms));

// ---- browser: our own headless Chromium, or an existing one over --cdp
let chrome, base = arg('cdp');
if (!base) {
  // Windows (where WSL cannot reach a browser's localhost): the installed Chrome; Linux: Playwright's Chromium.
  const exe = process.env.CHROME || (process.platform === 'win32' ? 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe' : (() => {
    const pw = join(homedir(), '.cache/ms-playwright');
    const d = existsSync(pw) && readdirSync(pw).filter(n => /^chromium-\d+$/.test(n)).sort().pop();
    return d ? join(pw, d, 'chrome-linux64/chrome') : 'chromium';
  })());
  const port = 9400 + Math.floor(Math.random() * 500);   // clear of 9222 (svchost) and 9333/9334 (the bridge Chrome)
  chrome = spawn(exe, ['--headless=new', `--remote-debugging-port=${port}`, `--window-size=${W},${H}`, `--force-device-scale-factor=${arg('scale', '1')}`,
    '--autoplay-policy=no-user-gesture-required', '--hide-scrollbars', `--user-data-dir=${join(out, '.profile')}`, 'about:blank'], { stdio: 'ignore' });
  base = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 50; i++) { try { await fetch(base + '/json/version'); break; } catch { await sleep(100); } }
}
const target = (await (await fetch(base + '/json')).json()).find(t => t.type === 'page');
const ws = new WebSocket(target.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let seq = 0; const pending = new Map(), frames = [];
ws.onmessage = m => {
  const d = JSON.parse(m.data);
  if (d.id && pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); }
  if (d.method === 'Page.screencastFrame') {
    const { data, metadata, sessionId } = d.params;
    frames.push({ t: metadata.timestamp, data }); send('Page.screencastFrameAck', { sessionId });
  }
};
function send(method, params = {}) {
  return new Promise((r, j) => { const id = ++seq; pending.set(id, d => d.error ? j(new Error(method + ': ' + d.error.message)) : r(d.result));
    ws.send(JSON.stringify({ id, method, params })); setTimeout(() => pending.has(id) && (pending.delete(id), r({})), 15000); });
}
const evaluate = async js => (await send('Runtime.evaluate', { expression: js, returnByValue: true, awaitPromise: true }))?.result?.value;

// ---- probe: every animation frame's time, long tasks and layout shifts, kept in the page
const PROBE = `(() => { if (window.__mc) return; const mc = window.__mc = { raf: [], long: [], shift: [], marks: [] };
  const tick = t => { mc.raf.push(t); requestAnimationFrame(tick); }; requestAnimationFrame(tick);
  try { new PerformanceObserver(l => l.getEntries().forEach(e => mc.long.push([e.startTime, e.duration]))).observe({ type: 'longtask', buffered: true }); } catch {}
  try { new PerformanceObserver(l => l.getEntries().forEach(e => mc.shift.push([e.startTime, e.value]))).observe({ type: 'layout-shift', buffered: true }); } catch {}
  try { new PerformanceObserver(l => l.getEntries().forEach(e => mc.marks.push([e.startTime, e.name]))).observe({ type: 'mark' }); } catch {} })()`;
await send('Page.enable'); await send('Runtime.enable');
if (!arg('cdp')) await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: Number(arg('scale', '1')), mobile: false });
await send('Page.addScriptToEvaluateOnNewDocument', { source: PROBE });
if (arg('url')) { await send('Page.navigate', { url: arg('url') }); await sleep(1200); }
await evaluate(PROBE);

// ---- the actions, with marks on the page clock
const marks = [], mouseAt = [W / 2, H / 2];
const now = () => evaluate('performance.now()');
const center = async s => Array.isArray(s) ? s : JSON.parse(await evaluate(`(() => { const r = document.querySelector(${JSON.stringify(s)}).getBoundingClientRect(); return JSON.stringify([r.left + r.width / 2, r.top + r.height / 2]); })()`));
const mouse = (type, [x, y], o = {}) => send('Input.dispatchMouseEvent', { type, x, y, button: o.button ?? (type === 'mouseMoved' && !o.held ? 'none' : 'left'), buttons: o.held || type === 'mousePressed' ? ({ left: 1, right: 2, middle: 4 }[o.button ?? 'left'] ?? 1) : 0, clickCount: 1, modifiers: o.mods || 0 });
const p = {
  wait: sleep, eval: evaluate,
  mark: async name => marks.push([await now(), name]),
  move: async xy => { await mouse('mouseMoved', xy); mouseAt.splice(0, 2, ...xy); },
  click: async s => { const xy = await center(s); await mouse('mouseMoved', xy); await mouse('mousePressed', xy); await mouse('mouseReleased', xy); },
  drag: async (s, [dx, dy], o = {}) => { const [x, y] = await center(s), n = Math.max(2, Math.round((o.ms || 400) / 16)); await p.mark(`drag ${dx},${dy}`);
    await mouse('mouseMoved', [x, y], o); await mouse('mousePressed', [x, y], o);
    for (let i = 1; i <= n; i++) { await mouse('mouseMoved', [x + dx * i / n, y + dy * i / n], { ...o, held: true }); await sleep(16); }
    await mouse('mouseReleased', [x + dx, y + dy], o); },
  key: async (key, o = {}) => { await p.mark('key ' + key); for (const type of ['rawKeyDown', 'keyUp']) await send('Input.dispatchKeyEvent', { type, key, code: o.code || key, windowsVirtualKeyCode: o.vk || 0, modifiers: o.mods || 0 }); },
  type: async text => { for (const ch of text) await send('Input.dispatchKeyEvent', { type: 'char', text: ch }); },
};
await send('Page.startScreencast', { format: 'jpeg', quality: 70, maxWidth: W, maxHeight: H, everyNthFrame: 1 });
const t0 = await now(), wall0 = Date.now() / 1000;
await (await import(pathToFileURL(resolve(actions)).href)).default(p);
await sleep(300);
await send('Page.stopScreencast');
const probe = JSON.parse(await evaluate('JSON.stringify(window.__mc)'));
ws.close();
if (chrome) process.platform === 'win32' ? spawn('taskkill', ['/T', '/F', '/PID', String(chrome.pid)], { stdio: 'ignore' }) : chrome.kill();

// ---- frame timing: gaps between animation frames inside the recorded window
const raf = probe.raf.filter(t => t >= t0), gaps = raf.slice(1).map((t, i) => [raf[i] - t0, t - raf[i]]);
const sorted = gaps.map(g => g[1]).sort((a, b) => a - b), pct = q => sorted[Math.floor(q * (sorted.length - 1))] || 0;
const markAt = t => (marks.filter(m => m[0] <= t).pop() || [0, 'start'])[1];
const hitches = gaps.filter(g => g[1] > 34).map(([t, gap]) => ({ at: Math.round(t), gapMs: Math.round(gap), dropped: Math.round(gap / 16.7) - 1, during: markAt(t + t0) }));
const long = probe.long.filter(l => l[0] >= t0).map(([t, d]) => ({ at: Math.round(t - t0), ms: Math.round(d), during: markAt(t) }));
const appMarks = (probe.marks || []).filter(m => m[0] >= t0).map(([t, n]) => ({ at: Math.round(t - t0), n }));
const shifts = probe.shift.filter(s => s[0] >= t0).map(([t, v]) => ({ at: Math.round(t - t0), value: +v.toFixed(3), during: markAt(t) }));

// ---- frames to disk and the motion curve (how much of the picture changed between frames)
frames.forEach((f, i) => writeFileSync(join(out, 'frames', String(i).padStart(4, '0') + '.jpg'), Buffer.from(f.data, 'base64')));
const ft = frames.map(f => Math.round((f.t - wall0) * 1000));
let motion = [];
if (frames.length > 2) {
  const log = execFileSync(FFMPEG, ['-hide_banner', '-loglevel', 'error', '-framerate', '30', '-i', join(out, 'frames/%04d.jpg'),
    '-vf', "select='gte(scene,0)',metadata=print:file=-", '-f', 'null', '-'], { encoding: 'utf8', maxBuffer: 1 << 26 });
  motion = [...log.matchAll(/lavfi\.scene_score=([\d.]+)/g)].map(m => +m[1]);
}
// pops: a frame that changes far more than its neighbours (a jump instead of a glide)
const pops = motion.map((s, i) => ({ i, s, n: Math.max(motion[i - 1] ?? 0, motion[i + 1] ?? 0) }))
  .filter(x => x.s > 0.04 && x.s > 3 * x.n).map(x => ({ frame: x.i, at: ft[x.i] ?? null, score: +x.s.toFixed(3), during: markAt((ft[x.i] ?? 0) + t0) }));

// ---- contact sheet: up to 24 frames, the problem frames first, then evenly spread, in time order, with timestamps
const pick = new Set(pops.map(x => x.frame).concat(hitches.map(h => ft.findIndex(t => t >= h.at)).filter(i => i >= 0)));
for (let k = 0; pick.size < Math.min(24, frames.length) && k < 24; k++) pick.add(Math.round(k * (frames.length - 1) / 23));
const chosen = [...pick].filter(i => i < frames.length).sort((a, b) => a - b).slice(0, 24);
if (chosen.length) {
  // each thumb labelled with its frame number and time, then tiled 6 wide
  mkdirSync(join(out, 'thumbs'), { recursive: true });
  chosen.forEach((i, k) => {
    const flag = pops.some(x => x.frame === i) ? ' POP' : '';
    execFileSync(FFMPEG, ['-hide_banner', '-loglevel', 'error', '-i', join(out, 'frames', String(i).padStart(4, '0') + '.jpg'),
      '-vf', `scale=480:-2,drawtext=text='#${i} ${ft[i]}ms${flag}':x=6:y=6:fontsize=18:fontcolor=${flag ? 'red' : 'yellow'}:box=1:boxcolor=black@0.7${FONT}`,
      '-y', join(out, 'thumbs', String(k).padStart(2, '0') + '.png')]);
  });
  const cols = 6, rows = Math.ceil(chosen.length / cols);
  execFileSync(FFMPEG, ['-hide_banner', '-loglevel', 'error', '-framerate', '1', '-i', join(out, 'thumbs/%02d.png'),
    '-vf', `tile=${cols}x${rows}:padding=4:color=black`, '-frames:v', '1', '-y', join(out, 'sheet.png')]);
}
// video at the real pace, for a human
if (frames.length > 2) {
  const list = frames.map((f, i) => `file '${join(out, 'frames', String(i).padStart(4, '0') + '.jpg')}'\nduration ${Math.max(0.001, ((frames[i + 1]?.t ?? f.t + 0.033) - f.t)).toFixed(4)}`).join('\n');
  writeFileSync(join(out, 'video.txt'), list + '\n');
  try { execFileSync(FFMPEG, ['-hide_banner', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', join(out, 'video.txt'), '-fps_mode', 'vfr', '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2', '-pix_fmt', 'yuv420p', '-y', join(out, 'video.mp4')]); } catch {}
}

// ---- the report: short, numbers first, every problem with its time and the action it belongs to
const spark = motion.length ? (() => { const b = 48, per = Math.ceil(motion.length / b), bars = ' ▁▂▃▄▅▆▇█', max = Math.max(...motion, 0.001);
  return Array.from({ length: Math.ceil(motion.length / per) }, (_, k) => bars[Math.min(8, Math.round(8 * Math.max(...motion.slice(k * per, k * per + per)) / max))]).join(''); })() : '';
const report = {
  durationMs: Math.round(raf.at(-1) - t0), animationFrames: raf.length, fps: +(1000 * (raf.length - 1) / Math.max(1, raf.at(-1) - raf[0])).toFixed(1),
  frameGapMs: { p50: +pct(.5).toFixed(1), p95: +pct(.95).toFixed(1), max: +pct(1).toFixed(1) },
  hitches, longTasks: long, layoutShifts: shifts, pops, appMarks, marks: marks.map(([t, n]) => ({ at: Math.round(t - t0), n })),
  screencastFrames: frames.length, sheet: chosen.length ? 'sheet.png (each thumb: #frame and ms since start; POP in red)' : null,
};
writeFileSync(join(out, 'report.json'), JSON.stringify(report, null, 1));
const lines = [
  `motion-check ${out}`,
  `${report.durationMs} ms · ${report.fps} fps · frame gap p50 ${report.frameGapMs.p50} / p95 ${report.frameGapMs.p95} / max ${report.frameGapMs.max} ms`,
  `hitches (>34 ms): ${hitches.length}${hitches.length ? ' — ' + hitches.slice(0, 8).map(h => `${h.at}ms ${h.gapMs}ms [${h.during}]`).join(', ') : ''}`,
  `long tasks: ${long.length}${long.length ? ' — ' + long.slice(0, 6).map(l => `${l.at}ms ${l.ms}ms [${l.during}]`).join(', ') : ''}`,
  `layout shifts: ${shifts.length}${shifts.length ? ' — ' + shifts.slice(0, 6).map(s => `${s.at}ms ${s.value} [${s.during}]`).join(', ') : ''}`,
  `pops (sudden jumps): ${pops.length}${pops.length ? ' — ' + pops.slice(0, 8).map(x => `frame ${x.frame} @${x.at}ms score ${x.score} [${x.during}]`).join(', ') : ''}`,
  `motion ${spark}`,
  `marks: ${report.marks.map(m => `${m.at}ms ${m.n}`).join(' · ')}`,
  ...(appMarks.length ? [`app marks (performance.mark): ${appMarks.slice(0, 20).map(m => `${m.at}ms ${m.n}`).join(' · ')}`] : []),
  `sheet: ${join(out, 'sheet.png')} · video: ${join(out, 'video.mp4')} · frames: ${frames.length}`,
];
writeFileSync(join(out, 'report.txt'), lines.join('\n') + '\n');
console.log(lines.join('\n'));

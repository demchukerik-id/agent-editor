// Recorder core: everything that does not need the editor API, so it runs and is tested under plain Node on Windows.
// One recording per control folder at a time. ffmpeg (Windows Graphics Capture on the editor's window handle) writes a
// fragmented MP4 while recording, so a crash still leaves a playable file; a clean stop remuxes it with faststart.
'use strict';
const fs = require('fs');
const path = require('path');
const { spawn, execFile } = require('child_process');

const DEFAULTS = {
  capUserMin: 60, capAgentMin: 30,   // every run gets ffmpeg -t, so a forgotten recording stops by itself
  floorStartGB: 12, floorStopGB: 10, // C: free space: refuse to start below one, stop cleanly below the other
  fps: 30, quality: 26,             // cq 26: SSIM 0.998 at 1568 px, 25% smaller than cq 24 (spike 2026-12-16)
  maxW: 1920, maxH: 1080,            // videos fit inside 1080p (aspect kept, never upscaled): enough for agents to read text
};

// ---- paths -------------------------------------------------------------------------------------------------------
function defaultRoot(env = process.env) {
  return path.join(env.LOCALAPPDATA || path.join(env.USERPROFILE || '.', 'AppData', 'Local'), 'AgentEditor', 'recordings');
}
// A folder synced by OneDrive would upload every recording.
function isSynced(dir, env = process.env) {
  const norm = p => path.win32.resolve(p).toLowerCase() + '\\';
  return ['OneDrive', 'OneDriveConsumer', 'OneDriveCommercial'].some(k => env[k] && norm(dir).startsWith(norm(env[k])));
}
function paths(root) {
  const control = path.join(root, 'control');
  return { root, control, queue: path.join(control, 'queue'), state: path.join(control, 'state.json'),
    pidFile: path.join(control, 'ffmpeg.pid'), log: path.join(control, 'recorder.log'), jobs: path.join(root, 'jobs') };
}

// ---- small file helpers --------------------------------------------------------------------------------------------
function readJson(file, fallback = null) { try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch { return fallback; } }
function writeJson(file, data) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const tmp = `${file}.${process.pid}.tmp`;
  fs.writeFileSync(tmp, JSON.stringify(data, null, 1));
  // Windows refuses to replace a file another process (a WSL reader) has open for a moment: retry briefly
  for (let i = 0; ; i++) {
    try { fs.renameSync(tmp, file); return; } catch (e) {
      if (i >= 5 || !['EPERM', 'EBUSY', 'EACCES'].includes(e.code)) { try { fs.unlinkSync(tmp); } catch { } throw e; }
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 20);
    }
  }
}
function log(p, line) {
  try {
    fs.mkdirSync(p.control, { recursive: true });
    const st = fs.statSync(p.log, { throwIfNoEntry: false });
    if (st && st.size > 256 * 1024) { // keep the last half
      const text = fs.readFileSync(p.log, 'utf8'); fs.writeFileSync(p.log, text.slice(text.length / 2));
    }
    fs.appendFileSync(p.log, `${new Date().toISOString()} ${line}\n`);
  } catch { }
}

// ---- running programs -------------------------------------------------------------------------------------------
// Everything runs asynchronously: the extension host is shared with every other UI extension, so a probe must never
// block it. run() resolves (never rejects) with ok, stdout and stderr.
function run(file, args, opts = {}) {
  return new Promise(res => {
    try {
      const { low, ...o } = opts;
      const ch = execFile(file, args, { windowsHide: true, encoding: 'utf8', maxBuffer: 8 << 20, timeout: 15000, ...o },
        (err, stdout, stderr) => res({ ok: !err, stdout: stdout || '', stderr: stderr || '' }));
      if (low && ch.pid) { try { require('os').setPriority(ch.pid, require('os').constants.priority.PRIORITY_LOW); } catch { } }
    } catch { res({ ok: false, stdout: '', stderr: '' }); }
  });
}

// ---- ffmpeg --------------------------------------------------------------------------------------------------------
// Order: the setting, a copy shipped next to the extension, PATH, the winget packages. Each candidate must have the
// gfxcapture source (ffmpeg 8.1+); the answer is cached per process.
let ffmpegCache;
async function findFfmpeg(setting, env = process.env, runner = run) {
  if (ffmpegCache !== undefined && !setting) return ffmpegCache;
  const cands = [];
  if (setting) cands.push(setting);
  cands.push(path.join(__dirname, 'bin', 'ffmpeg.exe'));
  cands.push(...(await runner('where', ['ffmpeg'], { timeout: 5000 })).stdout.split(/\r?\n/).filter(Boolean));
  const wg = path.join(env.LOCALAPPDATA || '', 'Microsoft', 'WinGet', 'Packages');
  try {
    for (const d of fs.readdirSync(wg).filter(d => /ffmpeg/i.test(d)).sort().reverse()) {
      for (const sub of fs.readdirSync(path.join(wg, d))) cands.push(path.join(wg, d, sub, 'bin', 'ffmpeg.exe'));
    }
  } catch { }
  let found = null;
  for (const c of cands) {
    if (!fs.existsSync(c)) continue;
    if (/\bgfxcapture\b/.test((await runner(c, ['-hide_banner', '-filters'])).stdout)) { found = c; break; }
  }
  if (!setting) ffmpegCache = found;
  return found;
}

// Encoders in order of preference, probed once by encoding 0.1 s of a test pattern (an encoder can be listed but have
// no hardware behind it).
let encoderCache;
async function pickEncoder(ffmpeg, runner = run) {
  if (encoderCache) return encoderCache;
  for (const enc of ['h264_nvenc', 'h264_amf', 'h264_qsv', 'h264_mf', 'libx264']) {
    const r = await runner(ffmpeg, ['-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=320x240:d=0.1', '-c:v', enc, '-f', 'null', '-']);
    if (r.ok) return (encoderCache = enc);
  }
  return (encoderCache = null);
}
// nvenc: tune hq and spatial AQ keep small text sharp (agents read frames), cq 24 (2026-12-16 spike, ffmpeg 9.1)
function encoderArgs(enc, q) {
  switch (enc) {
    case 'h264_nvenc': return ['-c:v', enc, '-preset', 'p4', '-tune', 'hq', '-rc', 'vbr', '-cq', String(q), '-b:v', '0', '-spatial-aq', '1', '-maxrate', '8M', '-bufsize', '16M'];
    case 'h264_amf': return ['-c:v', enc, '-quality', 'balanced', '-rc', 'cqp', '-qp_i', String(q), '-qp_p', String(q + 2)];
    case 'h264_qsv': return ['-c:v', enc, '-global_quality', String(q)];
    case 'h264_mf': return ['-c:v', enc, '-rate_control', 'quality', '-quality', String(100 - q)];
    default: return ['-c:v', 'libx264', '-preset', 'ultrafast', '-tune', 'zerolatency', '-crf', String(q)];
  }
}

// ---- microphone ----------------------------------------------------------------------------------------------------
// Parse "ffmpeg -list_devices true -f dshow -i dummy" output into audio device names.
function parseDshowAudio(text) {
  const out = [];
  for (const line of text.split(/\r?\n/)) {
    const m = line.match(/\]\s+"([^"]+)"\s+\(audio\)/);
    if (m) out.push(m[1]);
  }
  return out;
}
// Listing only enumerates devices; it opens none. The list goes to stderr and the exit code varies by build.
async function listMics(ffmpeg, runner = run) {
  const r = await runner(ffmpeg, ['-hide_banner', '-list_devices', 'true', '-f', 'dshow', '-i', 'dummy'], { timeout: 10000 });
  return parseDshowAudio(`${r.stdout}${r.stderr}`);
}
// Only the exact device the user picked, and only if it is plugged in now. Never the Windows default and never another
// device: opening a Bluetooth headset's hands-free mic switches it to call mode and mutes its sound.
function chooseMic(pick, available) {
  if (!pick) return { mic: null, why: 'no microphone picked' };
  if (!available.includes(pick)) return { mic: null, why: `microphone "${pick}" is not connected` };
  return { mic: pick, why: null };
}
// Devices offered in the picker: hands-free endpoints are listed last and marked, so one is only used when picked by name.
function micChoices(available) {
  const hf = n => /hands-?free/i.test(n);
  return [...available.filter(n => !hf(n)), ...available.filter(hf)].map(name => ({ name, handsFree: hf(name) }));
}

// ---- the ffmpeg command --------------------------------------------------------------------------------------------
// Encoders that take the captured frames straight from the graphics card (no copy to memory, no CPU colour
// conversion): measured 0.8% of 12 cores instead of 15% with the copy.
const GPU_INPUT = new Set(['h264_nvenc', 'h264_amf']);
// The video size for a w x h source: inside maxW x maxH, aspect kept, never upscaled, even numbers (encoders need them).
function fitSize(w, h, maxW = DEFAULTS.maxW, maxH = DEFAULTS.maxH) {
  w = Number(w); h = Number(h);
  if (!(w > 0 && h > 0)) return null;
  const k = Math.min(1, maxW / w, maxH / h), even = n => Math.max(2, 2 * Math.floor(n / 2));
  return { w: even(w * k), h: even(h * k) };
}
// canvas: the fit size the caller measured ({w, h}); fitted again here, so a raw source size is safe to pass too.
// gfxcapture scales inside Windows Graphics Capture (free); ddagrab over 1080p is scaled on the CPU, because
// scale_d3d11 (texture E_INVALIDARG) and d3d11->cuda (not implemented) both failed in the 2026-12-16 spike.
function captureArgs({ hwnd, monitor, dda, out, capSec, fps, quality, encoder, mic, crop = 0, canvas = null, stream = null }) {
  const a = ['-hide_banner', '-loglevel', 'warning', '-y'];
  // (no -thread_queue_size on the input: ffmpeg 9 made it a muxer option and refuses it here, which failed every recording
  // with the microphone on, 2026-12-14)
  if (mic) a.push('-f', 'dshow', '-audio_buffer_size', '50', '-i', `audio=${mic}`);
  // stream {w, h}: the window's own picture, drawn by the window itself many times a second (the helper's `stream`:
  // PrintWindow), as raw frames on stdin: an app in front of the window is not in it and Windows draws no frame round it
  if (stream) {
    a.push('-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', `${stream.w}x${stream.h}`, '-r', String(fps), '-i', 'pipe:0');
    const cv = canvas && fitSize(canvas.w, canvas.h), vi = mic ? 1 : 0;
    let v = `[${vi}:v]` + (cv && (cv.w < stream.w || cv.h < stream.h) ? `scale=${cv.w}:${cv.h}:flags=bicubic,` : '') + 'format=yuv420p[v]';
    if (mic) v += ';[0:a]asetpts=N/SR/TB,aresample=async=1[a]';
    a.push('-filter_complex', v, '-map', '[v]');
    if (mic) a.push('-map', '[a]', '-c:a', 'aac', '-b:a', '96k', '-ac', '1');
    // -shortest: when the picture ends (the stream stops), the microphone ends with it and ffmpeg closes the file
    a.push('-fps_mode', 'cfr', '-r', String(fps), ...encoderArgs(encoder, quality), '-g', String(fps * 4), '-t', String(capSec), ...(mic ? ['-shortest'] : []),
      '-movflags', '+frag_keyframe+empty_moov+default_base_moof', '-frag_duration', '1000000', '-flush_packets', '1', out);
    return a;
  }
  // The capture crops (keeps the on-screen frame out) and rounds the size down to even numbers, which the encoders
  // need; a resized window is scaled into the first size. On Windows 10 a frame arrives only when the window changes,
  // so frames are stamped with the wall clock and the output made constant-rate: a still screen keeps its real
  // length and the mic stays in sync. Other encoders get the frames copied to memory and converted to 4:2:0, which
  // Chromium needs to play the file.
  // crop: one number for every edge, or {left, top, right, bottom}; monitor: record that screen area instead of a
  // window (everything shown there is in the video: the live halo, and any window that covers it)
  const cr = typeof crop === 'object' && crop ? crop : { left: crop, top: crop, right: crop, bottom: crop };
  const E = k => Math.max(0, Math.round(Number(cr[k]) || 0)), cropped = ['left', 'top', 'right', 'bottom'].some(k => E(k) > 0);
  // gfxcapture's own crop_* blurs the picture (it crops a scaled texture: measured 2026-12-16, text unreadable in a
  // 366x384 crop), so the window is captured whole and cut on the CPU after an early fps limit (only the frames kept
  // are copied: about 2% of 12 cores at 30 fps against 0.7% for the uncut GPU path). ww/wh: the window's own size the
  // edges count from; Windows Graphics Capture adds a few pixels of frame round it, split evenly.
  const dx = cr.ww ? `+(iw-${Math.round(cr.ww)})/2` : '', dy = cr.wh ? `+(ih-${Math.round(cr.wh)})/2` : dx;   // no height given: the frame is as thick at the top as at the side
  // w/h given: the content's exact size (the capture's frame round the window is not in it); else what the edges leave
  const size = cr.w && cr.h ? `${2 * Math.floor(cr.w / 2)}:${2 * Math.floor(cr.h / 2)}` : `trunc((iw-${E('left') + E('right')})/2)*2:trunc((ih-${E('top') + E('bottom')})/2)*2`;
  const cut = cropped ? `,fps=${fps},hwdownload,format=bgra,crop=${size}:${E('left')}${dx}:${E('top')}${dy}` : '';
  const src = monitor ? `hmonitor=${monitor}` : `hwnd=${hwnd}`;
  // dda: a screen area through Desktop Duplication, which (unlike Windows Graphics Capture on Windows 10) draws no
  // yellow border on the screen; it repeats frames itself, so its own timestamps are kept
  const cv = canvas && fitSize(canvas.w, canvas.h);
  let v;
  if (dda) {
    const area = fitSize(dda.w, dda.h, Infinity, Infinity);   // the area itself, rounded down to even
    const fit = fitSize(area.w, area.h, Math.min(DEFAULTS.maxW, cv ? cv.w : Infinity), Math.min(DEFAULTS.maxH, cv ? cv.h : Infinity));
    const scale = fit.w < area.w || fit.h < area.h ? `,scale=${fit.w}:${fit.h}:flags=bicubic` : '';
    v = `ddagrab=output_idx=${Number(dda.output) || 0}:framerate=${fps}:draw_mouse=1:offset_x=${Math.round(dda.x)}:offset_y=${Math.round(dda.y)}:video_size=${area.w}x${area.h}`;
    if (scale || !GPU_INPUT.has(encoder)) v += `,hwdownload,format=bgra${scale},format=yuv420p`;
  } else {
    // without a canvas the window's own size is kept (rounded down to even); a resized window is scaled into it
    const size = cv && !cropped ? `:width=${cv.w}:height=${cv.h}:scale_mode=bicubic` : ':width=-2:height=-2';
    v = `gfxcapture=${src}:max_framerate=${fps}:capture_cursor=1${size}:resize_mode=scale_aspect,setpts=(RTCTIME-RTCSTART)/(TB*1000000)`;
    if (cropped) v += `${cut}${cv ? `,scale=${cv.w}:${cv.h}:flags=bicubic:force_original_aspect_ratio=decrease,pad=${cv.w}:${cv.h}:-1:-1` : ''},format=yuv420p`;
    else if (!GPU_INPUT.has(encoder)) v += ',hwdownload,format=bgra,format=yuv420p';
  }
  v += '[v]';
  if (mic) v += ';[0:a]asetpts=N/SR/TB,aresample=async=1[a]';
  a.push('-filter_complex', v, '-map', '[v]');
  if (mic) a.push('-map', '[a]', '-c:a', 'aac', '-b:a', '96k', '-ac', '1');
  a.push('-fps_mode', 'cfr', '-r', String(fps), ...encoderArgs(encoder, quality), '-g', String(fps * 4), '-t', String(capSec),
    '-movflags', '+frag_keyframe+empty_moov+default_base_moof', '-frag_duration', '1000000', '-flush_packets', '1', out);
  return a;
}

// ---- ids -----------------------------------------------------------------------------------------------------------
// Safe as one folder name on Windows and Linux: only a-z, 0-9 and single dashes (so no "..", no path characters),
// at most 40 long, never a reserved device name. rec.py's slug() is the same function.
function slug(s) {
  const t = String(s || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40).replace(/-+$/, '');
  return !t ? 'unassigned' : /^(con|prn|aux|nul|com\d|lpt\d)$/.test(t) ? `${t}-agent` : t;
}
// "Dune v1.0" -> { name: 'Dune', version: 'v1.0' }; the folder uses the name only, so a version bump keeps one folder.
function parseAgent(label) {
  const s = String(label || '').trim();
  if (!s) return null;
  const m = /^(.*?)\s+(v\d\S*)$/i.exec(s);
  return m && m[1] ? { name: m[1], version: m[2] } : { name: s, version: null };
}
function agentSlug(label) { const a = parseAgent(label); return slug(a && a.name); }
// The agent a recording belongs to: the agent that started it, else (the user's) its target, else nobody.
function ownerAgent({ agent, by, target } = {}) {
  return agent || (by && by !== 'user' && by !== 'disk' ? by : null) || target || null;
}
function newId(target, now = new Date()) {
  const z = n => String(n).padStart(2, '0');
  return `${now.getFullYear()}${z(now.getMonth() + 1)}${z(now.getDate())}-${z(now.getHours())}${z(now.getMinutes())}${z(now.getSeconds())}-${slug(target)}`;
}
// One id -> folder resolver (rec.py rec_dir() is the same):
//   recordingDir(root, id, agent)  the folder for a NEW recording: <root>/agents/<agent slug>/YYYY-MM/<id>
//                                   (agent null -> unassigned)
//   recordingDir(root, id)         where an existing recording is: saved/<agent>/<id>, agents/<agent>/YYYY-MM/<id>,
//                                   or the old <root>/YYYY-MM/<id>; a recording found nowhere gets the old path.
const MONTH = id => `${id.slice(0, 4)}-${id.slice(4, 6)}`;
function recordingDir(root, id, agent) {
  if (agent !== undefined) return path.join(root, 'agents', agentSlug(agent), MONTH(id), id);
  const subdirs = d => { try { return fs.readdirSync(d, { withFileTypes: true }).filter(e => e.isDirectory()).map(e => e.name); } catch { return []; } };
  // a saved folder is "<date>_<name>__<id>" (rec save) or the bare id
  for (const a of subdirs(path.join(root, 'saved'))) { const n = subdirs(path.join(root, 'saved', a)).find(x => x === id || x.endsWith('__' + id)); if (n) return path.join(root, 'saved', a, n); }
  for (const a of subdirs(path.join(root, 'agents'))) { const d = path.join(root, 'agents', a, MONTH(id), id); if (fs.existsSync(d)) return d; }
  return path.join(root, MONTH(id), id);
}
// The recordings root of a recording folder, from any layout (the halo pass gets only the folder).
function rootOfDir(dir) {
  const up = n => { let d = dir; for (let i = 0; i < n; i++) d = path.dirname(d); return d; };
  if (/^\d{4}-\d{2}$/.test(path.basename(up(1))) && path.basename(up(3)) === 'agents') return up(4);   // agents/<agent>/YYYY-MM/<id>
  if (path.basename(up(2)) === 'saved') return up(3);                                        // saved/<agent>/<id>
  return up(2);                                                                              // YYYY-MM/<id>
}

function freeGB(dir) {
  try { const s = fs.statfsSync(dir); return (s.bavail * s.bsize) / 1e9; } catch { return Infinity; }
}
function alive(pid) { try { return !!pid && (process.kill(pid, 0), true); } catch (e) { return e.code === 'EPERM'; } }
// A pid in state.json may have been reused after a reboot: before trusting or ending one, check that it is still the
// program we started (ffmpeg, or an editor process for a window's extension host).
async function imageOf(pid, runner = run) {
  if (!alive(pid)) return null;
  const r = await runner('tasklist', ['/FI', `PID eq ${pid}`, '/FO', 'CSV', '/NH'], { timeout: 5000 });
  const m = /^"([^"]+)"/.exec(r.stdout.trim());
  // alive but tasklist did not answer (timeout under load): unknown, which callers treat as "still there, do not kill"
  return m ? m[1].toLowerCase() : r.ok && /No tasks/i.test(r.stdout) ? null : 'unknown';
}
const EDITOR_IMAGE = path.basename(process.execPath).toLowerCase();

// ---- recorder ------------------------------------------------------------------------------------------------------
// state.json is the single truth the button, the CLI and other windows read:
// { state: idle|starting|recording|stopping, id, by, target, started, capSec, pid, owner (the extension host pid of the
//   window that records), mic, micWhy, error }. Only the owner window acts on a running recording.
class Recorder {
  constructor({ root, ffmpeg, owner, settings = {}, onChange = () => { }, hooks = {} }) {
    this.p = paths(root); this.ffmpeg = ffmpeg; this.owner = String(owner);
    this.s = { ...DEFAULTS, ...settings }; this.onChange = onChange;
    this.spawn = hooks.spawn || spawn; this.run = hooks.run || run; this.free = hooks.freeGB || freeGB;
    this.child = null; this.diskTimer = null; this.liveTimer = null;
  }
  state() { return readJson(this.p.state, { state: 'idle' }); }
  setState(s) { writeJson(this.p.state, s); this.onChange(s); }
  // 'yes' (our ffmpeg), 'unknown' (alive, unconfirmed) or 'no'; only a confirmed one is ever killed
  async ffmpegAlive(st) {
    if (!st.pid) return 'no';
    const img = await imageOf(st.pid, this.run);
    return img === path.basename(this.ffmpeg || 'ffmpeg.exe').toLowerCase() || img === 'ffmpeg.exe' ? 'yes' : img === 'unknown' ? 'unknown' : 'no';
  }
  async ownerAlive(st) {
    if (!st.owner || st.owner === this.owner) return false;
    const img = await imageOf(Number(st.owner), this.run);
    return img === EDITOR_IMAGE || img === 'unknown';
  }

  // A recording left by a window that is gone (crash, closed mid-recording) is ended and finished here: the
  // fragmented file still plays. A recording owned by a live window is left alone.
  async recover() {
    const st = this.state();
    if (st.state === 'idle') return null;
    if (this.child && this.childId === st.id) return null;   // ours and running
    if (await this.ownerAlive(st)) return null;               // another live window's
    const ff = await this.ffmpegAlive(st);
    if (ff === 'unknown') return null;   // cannot confirm: try again later rather than act on a guess
    if (ff === 'yes') {
      log(this.p, `recover ${st.id}: owner ${st.owner} gone, ending ffmpeg ${st.pid}`);
      await this.run('taskkill', ['/PID', String(st.pid), '/T', '/F'], { timeout: 10000 });
    }
    log(this.p, `recover ${st.id}: finishing`);
    const res = await this.finish(st, 'recovered');
    if (res.state === 'stopping') return res;   // its own window is finishing it right now
    if (this.state().id === st.id) this.setState({ state: 'idle', last: st.id, lastResult: res });
    return res;
  }

  // fps: this recording's rate (15 or 30; default the setting); canvas: {w, h} the video fits inside (optional);
  // agent: the agent the recording belongs to (default: by, else the user's target, see ownerAgent)
  async start({ by = 'user', session = null, target = null, project = null, hwnd, mic = null, editor = 'main', reason = null, capMin, window = null, crop, monitor = null, dda = null, fps, canvas = null, agent = null, stream = null }) {
    if (this.starting) return { ok: false, busy: true };
    this.starting = true;
    try { return await this._start({ by, session, target, project, hwnd, mic, editor, reason, capMin, window, crop, monitor, dda, fps, canvas, agent, stream }); } finally { this.starting = false; }
  }

  async _start({ by, session, target, project, hwnd, mic, editor, reason, capMin, window, crop, monitor, dda, fps, canvas, agent, stream }) {
    const st = this.state();
    if (st.state !== 'idle') {
      if ((this.child && this.childId === st.id) || await this.ownerAlive(st)) return { ok: false, busy: true, id: st.id, by: st.by, target: st.target };
      await this.recover();
    }
    if (!this.ffmpeg) return { ok: false, error: 'ffmpeg 8.1 or newer with Windows Graphics Capture was not found' };
    if (!hwnd) return { ok: false, error: 'no editor window handle' };
    if (!/^\d+$/.test(String(hwnd)) || (monitor && !/^\d+$/.test(String(monitor)))) return { ok: false, error: 'a window or monitor handle is a number' };   // it goes into the filter text
    const free = this.free(this.p.root);
    if (free < this.s.floorStartGB) return { ok: false, error: `only ${free.toFixed(1)} GB free, recording needs ${this.s.floorStartGB} GB` };
    const encoder = await pickEncoder(this.ffmpeg, this.run);
    if (!encoder) return { ok: false, error: 'no working H.264 encoder in ffmpeg' };
    let micWhy = null, micName = null;
    if (mic) { const c = chooseMic(mic, await listMics(this.ffmpeg, this.run)); micName = c.mic; micWhy = c.why; }

    if (dda && !stream && !(dda.w >= 16 && dda.h >= 16)) return { ok: false, error: 'the window is not on the screen' };
    this.live = false;
    const id = newId(target);
    const belongsTo = ownerAgent({ agent, by, target });
    const dir = recordingDir(this.p.root, id, belongsTo);
    fs.mkdirSync(dir, { recursive: true });
    const capSec = Math.round(60 * (capMin || (by === 'user' ? this.s.capUserMin : this.s.capAgentMin)));
    const out = path.join(dir, 'video.part.mp4');
    fps = Math.min(60, Math.max(5, Math.round(Number(fps)) || this.s.fps));
    // stream: { exe, hwnd, crop {x,y,w,h} } - the helper draws the window's picture and hands raw frames straight to
    // ffmpeg's input (an OS pipe between the two processes: no frame passes through this script)
    let source = null, streamSize = null;
    if (stream && stream.exe) {
      const c = stream.crop, w = 2 * Math.floor(c.w / 2), h = 2 * Math.floor(c.h / 2);
      streamSize = { w, h };
      source = this.spawn(stream.exe, ['stream', '--hwnd', String(stream.hwnd), '--crop', `${Math.round(c.x)},${Math.round(c.y)},${w},${h}`, '--fps', String(fps), '--out-size', `${w}x${h}`, '--cursor', '--max-seconds', String(capSec + 30), '--by', String(by || 'user')],
        { windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'] });
      source.on('error', () => { }); source.stdin.on('error', () => { });
      source.stderr.on('data', d => { const t = String(d).trim(); if (t) log(this.p, `stream ${id}: ${t.slice(0, 300)}`); });
    }
    const args = captureArgs({ hwnd, monitor, dda, canvas, out, capSec, fps, quality: this.s.quality, encoder, mic: micName, crop: crop === undefined ? this.s.crop || 0 : crop, stream: streamSize });
    const t0 = Date.now();
    const child = this.spawn(this.ffmpeg, ['-progress', 'pipe:1', '-stats_period', '0.5', ...args], { windowsHide: true, stdio: [source ? source.stdout : 'pipe', 'pipe', 'pipe'] });
    this.source = source;
    if (source) { try { source.stdout.destroy(); } catch { } }   // ffmpeg holds the pipe now; if it dies the helper sees it at once
    let err = '', prog = '';
    child.on('error', e => { err += `\n${e.message}`; });          // a missing exe or a broken pipe must not throw
    if (child.stdin) child.stdin.on('error', () => { });
    child.stderr.on('data', d => { err = (err + d).slice(-4000); });
    // "starting" until ffmpeg has written video time: the window capture and the mic take 1-3 s to open, and the
    // button only says recording once it really is.
    child.stdout.on('data', d => {
      prog = (prog + d).slice(-2000);
      const last = [...prog.matchAll(/out_time_us=(\d+)/g)].pop(); // the newest value, not the first in the buffer
      if (last && Number(last[1]) > 0 && this.live && Date.now() - t0 < 8000) {   // later reports carry less delay: keep the earliest 0:00
        const est = Math.round(Date.now() - Number(last[1]) / 1000);
        if (est < this.videoStartMs) {
          this.videoStartMs = est;
          try { const mf = path.join(dir, 'meta.json'), m = readJson(mf, {}); m.videoStartMs = est; writeJson(mf, m); } catch { }
        }
      }
      if (last && Number(last[1]) > 0 && !this.live) {
        this.live = true;
        const cur = this.state();
        const videoStartMs = this.videoStartMs = Math.round(Date.now() - Number(last[1]) / 1000);
        if (cur.id === id && cur.state === 'starting') this.setState({ ...cur, state: 'recording', liveAt: new Date().toISOString(), videoStartMs });
        try { const mf = path.join(dir, 'meta.json'), m = readJson(mf, {}); m.videoStartMs = videoStartMs; writeJson(mf, m); } catch { }
        log(this.p, `live ${id} after ${Date.now() - t0} ms`);
      }
    });
    const started = new Date().toISOString();
    writeJson(path.join(dir, 'meta.json'), { id, by, agent: parseAgent(belongsTo), target, project, editor, reason, started, capSec, fps, encoder, mic: micName, micWhy, hwnd: String(hwnd), window, state: 'recording' });
    this.child = child; this.childId = id;
    const rec = { state: 'starting', id, by, session, target, agent: belongsTo, window, started, capSec, fps, pid: child.pid, owner: this.owner, mic: micName, micWhy, dir };
    this.setState(rec);
    log(this.p, `start ${id} by=${by} target=${target} enc=${encoder} mic=${micName || 'off'}${micWhy ? ` (${micWhy})` : ''} pid=${child.pid}`);
    child.once('close', async code => {
      if (this.child === child) { this.child = null; clearInterval(this.diskTimer); clearTimeout(this.liveTimer); }
      if (source && source.exitCode === null) { try { source.stdin.write('q'); } catch { } setTimeout(() => { try { if (source.exitCode === null) source.kill(); } catch { } }, 3000); }
      let cur = this.state();
      if (cur.id === id && cur.state !== 'stopping') { cur = { ...cur, state: 'stopping' }; this.setState(cur); }   // ended by itself (cap, error)
      const res = await this.finish({ ...rec, ...(cur.id === id ? cur : {}) }, code === 0 ? 'stopped' : `ffmpeg exit ${code}`, err);
      if (this.state().id === id) this.setState({ state: 'idle', last: id, lastResult: res });   // never over a newer recording
    });
    // A capture that never produces video (seen once: window capture stalled) is stopped with a clear error.
    this.liveTimer = setTimeout(() => {
      if (this.live || this.child !== child) return;
      log(this.p, `no video after 15 s, stopping ${id}`);
      this.setState({ ...this.state(), error: 'the window capture did not start' });
      this.stop({ by: 'user' });
    }, 15000);
    this.diskTimer = setInterval(() => {
      if (this.free(this.p.root) < this.s.floorStopGB) { log(this.p, `disk floor reached, stopping ${id}`); this.stop({ by: 'disk' }); }
    }, 30000);
    return { ok: true, id, dir, mic: micName, micWhy, capSec };
  }

  // Only the user or the agent that started it may stop a recording (an agent cannot stop the user's). Only the owner
  // window stops it; any other window answers `elsewhere` and the caller forwards the request to the owner.
  stop({ by = 'user', session = null } = {}) {
    const st = this.state();
    if (st.state !== 'recording' && st.state !== 'starting') return { ok: false, error: 'not recording' };
    const mine = st.by === by || (!!session && st.session === session);   // the label can change (a version bump); the tmux session not
    if (by !== 'user' && by !== 'disk' && !mine) return { ok: false, error: `recording belongs to ${st.by}` };
    if (!(this.child && this.childId === st.id)) {
      if (st.owner !== this.owner) return { ok: false, elsewhere: true, id: st.id };
      this.recover().catch(() => { });   // ours, but the process is gone
      return { ok: true, id: st.id };
    }
    this.setState({ ...st, state: 'stopping', stoppedBy: by });
    // a streamed recording ends at its source (the helper stops, ffmpeg reads the end of its input and closes the file)
    const src = this.source && this.source.exitCode === null ? this.source : null;
    try { (src ? src.stdin : this.child.stdin).write('q'); } catch { }
    const c = this.child;
    setTimeout(() => { if (c.exitCode === null) { log(this.p, `stop ${st.id}: no exit after 10 s, killing`); try { if (src) src.kill(); c.kill(); } catch { } } }, 10000);
    return { ok: true, id: st.id };
  }

  // Remux the fragmented file to video.mp4 with the index at the front (seconds, no re-encode), write meta and a job.
  // Safe to call twice: a recording already finished is left as it is.
  async finish(st, how, err = '') {
    const dir = st.dir || recordingDir(this.p.root, st.id);
    const part = path.join(dir, 'video.part.mp4'), final = path.join(dir, 'video.mp4');
    const metaFile = path.join(dir, 'meta.json');
    const meta = readJson(metaFile, { id: st.id });
    if (!fs.existsSync(part) && (fs.existsSync(final) || meta.state === 'failed')) return { id: st.id, state: meta.state, dir };
    if (this.finishing === st.id) return { id: st.id, state: 'stopping', dir };
    this.finishing = st.id;
    try {
      meta.ended = new Date().toISOString(); meta.how = how;
      if (st.stoppedBy) meta.stoppedBy = st.stoppedBy;
      if (err && how !== 'stopped') meta.ffmpegError = err.slice(-1500);
      let size = 0;
      try { size = fs.statSync(part).size; } catch { }
      if (size > 4096) { // a header alone is about 1 KB: below this nothing playable was written
        const r = await this.run(this.ffmpeg, ['-hide_banner', '-loglevel', 'error', '-y', '-i', part, '-c', 'copy', '-movflags', '+faststart', final], { timeout: 120000 });
        if (r.ok) { try { fs.unlinkSync(part); } catch { } }
        else { log(this.p, `remux ${st.id} failed; keeping the fragmented file`); try { fs.renameSync(part, final); } catch { } }
        meta.state = 'saved';
        // with a cursor log the halo is drawn first: the job says so, and the pipeline waits for it (rec.py)
        const halo = fs.existsSync(path.join(dir, 'cursor.csv'));
        writeJson(path.join(this.p.jobs, `${st.id}.json`), { id: st.id, dir, queued: meta.ended, ...(halo ? { wait: 'halo' } : {}) });
      } else {
        try { fs.unlinkSync(part); } catch { }
        meta.state = 'failed';
        meta.error = meta.error || 'no video was written';
      }
      writeJson(metaFile, meta);
      log(this.p, `finish ${st.id} ${how} -> ${meta.state}`);
      return { id: st.id, state: meta.state, dir };
    } finally { this.finishing = null; }
  }
}

// ---- picking a window by name (agents: rec start --window chrome) ---------------------------------------------
// A window handle, else the best match on the program name, the app's name or the title (whole word first, then
// any part); an open window beats a minimized one. Null when nothing matches.
function matchWindow(windows, query) {
  const q = String(query || '').trim().toLowerCase();
  if (!q) return null;
  const byHwnd = windows.find(w => String(w.hwnd) === q);
  if (byHwnd) return byHwnd;
  const word = new RegExp(`(^|\\W)${q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(\\W|$)`);
  const score = w => {
    const exe = String(w.exe || '').toLowerCase(), app = String(w.app || '').toLowerCase(), title = String(w.title || '').toLowerCase();
    let s = exe === q ? 60 : word.test(app) ? 50 : word.test(title) ? 40 : app.includes(q) || exe.includes(q) ? 30 : title.includes(q) ? 20 : 0;
    if (s && w.min) s -= 5;
    return s;
  };
  let best = null, bestScore = 0;
  for (const w of windows) { const sc = score(w); if (sc > bestScore) { best = w; bestScore = sc; } }
  return best;
}

// ---- cursor halo for other apps -------------------------------------------------------------------------------
// Another app's window cannot show the editor's halo, so the helper logs the pointer while it is over the recorded
// window (epoch ms, x and y as a fraction of the window, left button) and after the stop the halo and click ripples
// are drawn into the video as subtitle shapes (libass), on the GPU encoder at low priority.
function assTime(s) {
  s = Math.max(0, s); const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, sec = s % 60;
  return `${h}:${String(m).padStart(2, '0')}:${sec.toFixed(2).padStart(5, '0')}`;
}
function circle(r) { const k = (r * 0.5523).toFixed(1); return `m ${-r} 0 b ${-r} ${-k} ${-k} ${-r} 0 ${-r} b ${k} ${-r} ${r} ${-k} ${r} 0 b ${r} ${k} ${k} ${r} 0 ${r} b ${-k} ${r} ${-r} ${k} ${-r} 0`; }
function haloAss(csv, videoStartMs, W, H, durationS = Infinity) {
  const rows = [];
  for (const line of String(csv).split(/\r?\n/).slice(1)) {
    const [ms, x, y, down, w, h] = line.split(',').map(Number);
    if (Number.isFinite(ms) && Number.isFinite(x)) rows.push({ t: (ms - videoStartMs) / 1000, x, y, down: down === 1, w, h });
  }
  // the capture keeps the first window size and scales a resized window into it (aspect kept, centred)
  const first = rows.find(r => r.w > 0 && r.h > 0);
  for (const r of rows) {
    if (!first || !(r.w > 0 && r.h > 0) || (r.w === first.w && r.h === first.h)) continue;
    const k = Math.min(first.w / r.w, first.h / r.h), ox = (first.w - r.w * k) / 2, oy = (first.h - r.h * k) / 2;
    r.x = (ox + r.x * r.w * k) / first.w; r.y = (oy + r.y * r.h * k) / first.h;
  }
  const R = Math.max(10, Math.round(15 * W / 1600));   // the editor's 30 px halo, scaled to the video
  const out = ['[Script Info]', 'ScriptType: v4.00+', `PlayResX: ${W}`, `PlayResY: ${H}`, 'ScaledBorderAndShadow: no', '',
    '[V4+ Styles]', 'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
    'Style: H,Arial,20,&H00FFFFFF,&H00FFFFFF,&H00FFFFFF,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1', '',
    '[Events]', 'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text'];
  const inside = r => r.x >= 0 && r.x <= 1 && r.y >= 0 && r.y <= 1 && r.t >= 0 && r.t < durationS;
  let prevDown = false;
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i], next = rows[i + 1], end = next ? Math.min(next.t, r.t + 0.5) : r.t + 0.1;
    if (inside(r) && end > r.t) {
      const x = Math.round(r.x * W), y = Math.round(r.y * H), sc = r.down ? 75 : 100;   // the halo shrinks while pressed
      out.push(`Dialogue: 0,${assTime(r.t)},${assTime(end)},H,,0,0,0,,{\\an7\\pos(${x},${y})\\fscx${sc}\\fscy${sc}\\bord1\\1c&H5AD6FF&\\1a&HC7&\\3c&H5AD6FF&\\3a&H73&\\p1}${circle(R)}{\\p0}`);
    }
    if (r.down && !prevDown && inside(r)) {   // a click: a ripple that grows and fades in 0.55 s
      const x = Math.round(r.x * W), y = Math.round(r.y * H), r0 = Math.max(4, Math.round(R * 0.4));
      out.push(`Dialogue: 1,${assTime(r.t)},${assTime(r.t + 0.55)},H,,0,0,0,,{\\an7\\pos(${x},${y})\\bord2\\1a&HFF&\\3c&H5AD6FF&\\3a&H1A&\\t(0,550,\\fscx450\\fscy450\\3a&HFF&)\\p1}${circle(r0)}{\\p0}`);
    }
    prevDown = r.down;
  }
  return out.join('\n') + '\n';
}
// Re-encode video.mp4 with the halo drawn in; on any failure the plain video stays. Returns true when drawn.
async function drawHalo(ffmpeg, dir, runner = run) {
  const csvFile = path.join(dir, 'cursor.csv'), meta = readJson(path.join(dir, 'meta.json'), {});
  if (!fs.existsSync(csvFile) || !meta.videoStartMs) return false;
  const video = path.join(dir, 'video.mp4');
  const probe = await runner(ffmpeg, ['-hide_banner', '-i', video], { timeout: 30000 });
  const m = /, (\d{2,5})x(\d{2,5})[, ]/.exec(probe.stderr), d = /Duration: (\d+):(\d+):([\d.]+)/.exec(probe.stderr);
  if (!m) return false;
  const dur = d ? +d[1] * 3600 + +d[2] * 60 + +d[3] : Infinity;
  const ass = haloAss(fs.readFileSync(csvFile, 'utf8'), meta.videoStartMs, +m[1], +m[2], dur);
  if (!ass.includes('\nDialogue:')) return false;   // the pointer never was over the window: nothing to draw
  fs.writeFileSync(path.join(dir, 'cursor.ass'), ass);
  const tmp = path.join(dir, 'video.halo.mp4');
  // the subtitles filter takes a path inside a filter string: run in the recording's folder and use the bare name
  const enc = encoderCache || 'libx264';
  const r = await runner(ffmpeg, ['-hide_banner', '-loglevel', 'error', '-y', '-i', 'video.mp4', '-vf', 'subtitles=cursor.ass', ...encoderArgs(enc, 26), '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-movflags', '+faststart', 'video.halo.mp4'],
    { cwd: dir, timeout: 30 * 60000, low: true });
  const job = path.join(rootOfDir(dir), 'jobs', `${path.basename(dir)}.json`);
  const release = () => { try { const j = readJson(job); if (j) { delete j.wait; writeJson(job, j); } } catch { } };
  if (!r.ok || !fs.existsSync(tmp) || fs.statSync(tmp).size < 4096) { try { fs.unlinkSync(tmp); } catch { } release(); return false; }
  for (let i = 0; ; i++) {   // the file panel or a virus scan may hold the video for a moment
    try { fs.renameSync(tmp, video); break; } catch (e) {
      if (i >= 10) { try { fs.unlinkSync(tmp); } catch { } release(); return false; }
      await new Promise(res => setTimeout(res, 300));
    }
  }
  release();
  for (const f of ['cursor.csv', 'cursor.ass']) { try { fs.unlinkSync(path.join(dir, f)); } catch { } }   // drawn in: no longer needed
  return true;
}

// ---- requests from agents (WSL `rec` CLI) --------------------------------------------------------------------------
// A request is a JSON file in control/queue. A window claims it by renaming it (only one rename wins), then writes the
// answer to <name>.done.json for the CLI to read.
function claimRequests(p, owner, accept = () => true) {
  let names = [];
  try { names = fs.readdirSync(p.queue).filter(n => /^[\w.-]+\.req\.json$/.test(n)); } catch { return []; }
  const out = [];
  for (const n of names) {
    const file = path.join(p.queue, n);
    const req = readJson(file);
    if (!req || !accept(req)) continue;
    const taken = file.replace(/\.req\.json$/, `.taken-${owner}.json`);
    try { fs.renameSync(file, taken); } catch { continue; }
    out.push({ req, answer: res => { writeJson(file.replace(/\.req\.json$/, '.done.json'), res); try { fs.unlinkSync(taken); } catch { } } });
  }
  return out;
}

// Forward a request to the window that owns the recording (same format the CLI writes).
function enqueue(p, req) {
  writeJson(path.join(p.queue, `${Date.now()}-${Math.random().toString(16).slice(2, 8)}.req.json`), { at: Date.now(), ...req });
}
// Answers nobody read and claims left by a crashed window: removed after an hour.
function sweepQueue(p, now = Date.now()) {
  try { fs.mkdirSync(p.queue, { recursive: true }); } catch { }
  try {
    for (const n of fs.readdirSync(p.queue)) {
      const f = path.join(p.queue, n);
      if (/\.(done|taken-\d+)\.json$|\.req\.json$/.test(n) && now - fs.statSync(f).mtimeMs > 3600e3) fs.unlinkSync(f);
    }
  } catch { }
}

module.exports = { DEFAULTS, defaultRoot, isSynced, paths, readJson, writeJson, log, findFfmpeg, pickEncoder, encoderArgs,
  parseDshowAudio, listMics, chooseMic, micChoices, captureArgs, fitSize, slug, parseAgent, agentSlug, ownerAgent, newId, recordingDir, rootOfDir, freeGB, Recorder, claimRequests,
  enqueue, sweepQueue, run, imageOf, haloAss, drawHalo, assTime, matchWindow,
  _reset: () => { ffmpegCache = undefined; encoderCache = undefined; } };

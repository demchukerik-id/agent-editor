// Unit tests for the recorder core (no ffmpeg, no editor): node test-core.js
'use strict';
const assert = require('assert');
const fs = require('fs'), os = require('os'), path = require('path');
const core = require('../extension/core');
let n = 0, failed = 0;
function t(name, fn) { n++; try { fn(); } catch (e) { failed++; console.log(`FAIL ${name}: ${e.message}`); } }

t('mic: only the exact picked device, never a fallback', () => {
  const avail = ['Desktop Microphone (RØDE NT-USB Mini)', 'Headset (Bose QC Headphones Hands-Free AG Audio)'];
  assert.deepStrictEqual(core.chooseMic('Desktop Microphone (RØDE NT-USB Mini)', avail).mic, 'Desktop Microphone (RØDE NT-USB Mini)');
  assert.strictEqual(core.chooseMic('Desktop Microphone (RØDE NT-USB Mini)', avail.slice(1)).mic, null);
  assert.strictEqual(core.chooseMic(null, avail).mic, null);
  assert.strictEqual(core.chooseMic('', avail).mic, null);
});
t('mic: hands-free endpoints listed last and marked', () => {
  const c = core.micChoices(['Headset (Bose Hands-Free AG Audio)', 'Mic A']);
  assert.deepStrictEqual(c.map(x => [x.name, x.handsFree]), [['Mic A', false], ['Headset (Bose Hands-Free AG Audio)', true]]);
});
t('dshow list parsing keeps audio only, unicode intact', () => {
  const text = '[in#0 @ 01] "OBS Virtual Camera" (none)\r\n[in#0 @ 01]   Alternative name "@device_sw_x"\r\n[in#0 @ 01] "Desktop Microphone (RØDE NT-USB Mini)" (audio)\r\n';
  assert.deepStrictEqual(core.parseDshowAudio(text), ['Desktop Microphone (RØDE NT-USB Mini)']);
});
t('capture args: cap, cursor, wall-clock timing, crash-safe file, mic only when given', () => {
  const a = core.captureArgs({ hwnd: '123', out: 'o.mp4', capSec: 1800, fps: 30, quality: 28, encoder: 'h264_nvenc', mic: null });
  const s = a.join(' ');
  assert.ok(s.includes('gfxcapture=hwnd=123') && s.includes('capture_cursor=1'));
  assert.ok(s.includes('RTCTIME') && s.includes('-fps_mode cfr'));
  assert.ok(s.includes('-t 1800') && s.includes('frag_keyframe') && s.includes('-flush_packets 1'));
  assert.ok(!s.includes('dshow') && !s.includes('[a]'));
  const m = core.captureArgs({ hwnd: '1', out: 'o.mp4', capSec: 5, fps: 30, quality: 28, encoder: 'libx264', mic: 'Mic A', crop: 4 });
  assert.ok(m.includes('audio=Mic A') && m.join(' ').includes('crop=trunc((iw-8)/2)*2:trunc((ih-8)/2)*2:4:4') && !m.join(' ').includes('crop_left') && m.includes('[a]'));
  assert.ok(!s.includes('hwdownload'), 'nvenc takes GPU frames');
  assert.ok(m.join(' ').includes('hwdownload,format=bgra,crop=') && m.join(' ').includes(',format=yuv420p'), 'x264 gets frames in memory');
  const u = core.captureArgs({ hwnd: '1', out: 'o.mp4', capSec: 5, fps: 30, quality: 28, encoder: 'libx264' }).join(' ');
  assert.ok(u.includes('hwdownload,format=bgra,format=yuv420p'), 'uncut x264 too');
});
t('OneDrive folders are refused', () => {
  const env = { OneDrive: 'C:\\Users\\u\\OneDrive' };
  assert.ok(core.isSynced('C:\\Users\\u\\OneDrive\\Desktop\\x', env));
  assert.ok(!core.isSynced('C:\\Users\\u\\AppData\\Local\\AgentEditor\\recordings', env));
  assert.ok(!core.isSynced('C:\\Users\\u\\OneDriveBackup', env));
});
t('ids and folders', () => {
  const id = core.newId('Mica v1.0', new Date(2026, 10, 29, 23, 5, 7));
  assert.strictEqual(id, '20261129-230507-mica-v1-0');
  assert.ok(core.recordingDir('R', id).endsWith(path.join('2026-11', id)));
  assert.strictEqual(core.slug(null), 'unassigned');
});
t('requests: one window claims each, answer replaces it', () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'rec-unit-'));
  const p = core.paths(root); fs.mkdirSync(p.queue, { recursive: true });
  core.writeJson(path.join(p.queue, 'r1.req.json'), { cmd: 'status', at: Date.now() });
  const a = core.claimRequests(p, 'A'), b = core.claimRequests(p, 'B');
  assert.strictEqual(a.length, 1); assert.strictEqual(b.length, 0);
  a[0].answer({ ok: true });
  assert.deepStrictEqual(fs.readdirSync(p.queue), ['r1.done.json']);
  core.writeJson(path.join(p.queue, 'r2.req.json'), { cmd: 'status', at: Date.now() });
  assert.strictEqual(core.claimRequests(p, 'A', () => false).length, 0); // not accepted: left for another window
  assert.ok(fs.existsSync(path.join(p.queue, 'r2.req.json')));
  fs.rmSync(root, { recursive: true });
});
const tests = [];
const at = (name, fn) => tests.push([name, fn]);
const tmpRoot = () => fs.mkdtempSync(path.join(os.tmpdir(), 'rec-unit-'));
// a fake run(): tasklist answers from a table, everything else succeeds
const fakeRun = (images = {}) => async (file, args) => {
  if (file === 'tasklist') { const pid = /PID eq (\d+)/.exec(args.join(' '))[1]; return { ok: true, stdout: images[pid] ? `"${images[pid]}","${pid}"` : 'INFO: No tasks', stderr: '' }; }
  if (file === 'taskkill') { fakeRun.killed = (fakeRun.killed || []).concat(args[1]); return { ok: true, stdout: '', stderr: '' }; }
  return { ok: true, stdout: '', stderr: '' };
};
at('recorder refuses below the free-space floor and when no window handle', async () => {
  const root = tmpRoot();
  const r = new core.Recorder({ root, ffmpeg: 'ffmpeg.exe', owner: 'x', hooks: { freeGB: () => 5, run: fakeRun() } });
  assert.ok(/GB free/.test((await r.start({ hwnd: '1' })).error));
  assert.ok(/window handle/.test((await r.start({ hwnd: null })).error));
  const r2 = new core.Recorder({ root, ffmpeg: null, owner: 'x', hooks: { run: fakeRun() } });
  assert.ok(/ffmpeg/.test((await r2.start({ hwnd: '1' })).error));
  fs.rmSync(root, { recursive: true });
});
at("agent cannot stop the user's recording", async () => {
  const root = tmpRoot();
  const r = new core.Recorder({ root, ffmpeg: 'f', owner: 'x', hooks: { run: fakeRun() } });
  core.writeJson(r.p.state, { state: 'recording', id: 'i', by: 'user', pid: process.pid, owner: 'x' });
  assert.ok(/belongs to user/.test(r.stop({ by: 'Mica v1.0' }).error));
  fs.rmSync(root, { recursive: true });
});
at('a second window does not stop or recover a live window\'s recording (review H1)', async () => {
  const root = tmpRoot();
  const editor = path.basename(process.execPath);
  const run = fakeRun({ [process.pid]: editor, 4242: 'ffmpeg.exe' });
  const b = new core.Recorder({ root, ffmpeg: 'f', owner: '999', hooks: { run } });
  core.writeJson(b.p.state, { state: 'recording', id: '20261130-000000-x', by: 'user', pid: 4242, owner: String(process.pid) });
  assert.deepStrictEqual(b.stop({ by: 'user' }), { ok: false, elsewhere: true, id: '20261130-000000-x' });
  assert.strictEqual(await b.recover(), null);
  assert.ok((await b.start({ hwnd: '1' })).busy);
  assert.strictEqual(b.state().state, 'recording');
  fs.rmSync(root, { recursive: true });
});
at('a reused pid is never killed (review H3)', async () => {
  const root = tmpRoot();
  fakeRun.killed = [];
  const run = fakeRun({ 4242: 'explorer.exe' });   // the old ffmpeg pid now belongs to explorer; the owner is dead
  const r = new core.Recorder({ root, ffmpeg: 'f', owner: 'x', hooks: { run } });
  const dir = core.recordingDir(root, '20261130-000000-x'); fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, 'video.part.mp4'), Buffer.alloc(5000));
  core.writeJson(r.p.state, { state: 'stopping', id: '20261130-000000-x', by: 'user', pid: 4242, owner: '1' });
  await r.recover();
  assert.deepStrictEqual(fakeRun.killed, []);
  assert.strictEqual(r.state().state, 'idle');
  fs.rmSync(root, { recursive: true });
});
at('finish twice keeps the first result (review H2)', async () => {
  const root = tmpRoot();
  const r = new core.Recorder({ root, ffmpeg: 'f', owner: 'x', hooks: { run: async () => ({ ok: true, stdout: '', stderr: '' }) } });
  const id = '20261130-000000-x', dir = core.recordingDir(root, id); fs.mkdirSync(dir, { recursive: true });
  core.writeJson(path.join(dir, 'meta.json'), { id, state: 'recording' });
  fs.writeFileSync(path.join(dir, 'video.part.mp4'), Buffer.alloc(5000));
  fs.writeFileSync(path.join(dir, 'video.mp4'), Buffer.alloc(5000));   // what the remux writes
  assert.strictEqual((await r.finish({ id, dir }, 'stopped')).state, 'saved');
  assert.strictEqual((await r.finish({ id, dir }, 'recovered')).state, 'saved');
  assert.strictEqual(core.readJson(path.join(dir, 'meta.json')).state, 'saved');
  fs.rmSync(root, { recursive: true });
});
at('the queue folder comes back after Windows removes it (F12)', async () => {
  const root = tmpRoot(); const p = core.paths(root);
  core.sweepQueue(p); assert.ok(fs.existsSync(p.queue));
  fs.rmSync(p.queue, { recursive: true }); core.sweepQueue(p); assert.ok(fs.existsSync(p.queue));
  fs.rmSync(root, { recursive: true });
});
at('an owner tasklist cannot confirm is treated as alive, nothing killed (round 2 F3)', async () => {
  const root = tmpRoot(); fakeRun.killed = [];
  const slow = async (file, args) => file === 'tasklist' ? { ok: false, stdout: '', stderr: '' } : fakeRun()(file, args);
  const r = new core.Recorder({ root, ffmpeg: 'f', owner: 'x', hooks: { run: slow } });
  core.writeJson(r.p.state, { state: 'recording', id: '20261130-000000-x', by: 'user', pid: process.pid, owner: String(process.pid) });
  assert.strictEqual(await r.recover(), null);
  assert.deepStrictEqual(fakeRun.killed, []);
  assert.strictEqual(r.state().state, 'recording');
  fs.rmSync(root, { recursive: true });
});
at('an agent stops its own recording after its label changed (round 2 F8)', async () => {
  const root = tmpRoot();
  const r = new core.Recorder({ root, ffmpeg: 'f', owner: 'x', hooks: { run: fakeRun() } });
  core.writeJson(r.p.state, { state: 'recording', id: 'i', by: 'Mica v1.0', session: 'claude-pane-1404', owner: 'y' });
  assert.ok(/belongs/.test(r.stop({ by: 'Mica v1.1' }).error));
  assert.ok(r.stop({ by: 'Mica v1.1', session: 'claude-pane-1404' }).elsewhere);   // allowed; owned by another window
  fs.rmSync(root, { recursive: true });
});
at('recover leaves a recording its own window is finishing (round 2 F7)', async () => {
  const root = tmpRoot();
  const r = new core.Recorder({ root, ffmpeg: 'f', owner: 'x', hooks: { run: fakeRun() } });
  const id = '20261130-000000-x', dir = core.recordingDir(root, id); fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, 'video.part.mp4'), Buffer.alloc(5000));
  core.writeJson(r.p.state, { state: 'stopping', id, by: 'user', owner: '1' });
  r.finishing = id;   // the close handler is remuxing it
  const res = await r.recover();
  assert.strictEqual(res.state, 'stopping');
  assert.strictEqual(r.state().state, 'stopping');
  fs.rmSync(root, { recursive: true });
});
at('window by name: program, app, title; open beats minimized', async () => {
  const ws = [{ hwnd: '1', exe: 'chrome', app: 'Google Chrome', title: 'Orders · Shopify', min: true },
    { hwnd: '2', exe: 'chrome', app: 'Google Chrome', title: 'YouTube', min: false },
    { hwnd: '3', exe: 'EXCEL', app: 'Microsoft Excel', title: 'Inventory count.xlsx', min: false },
    { hwnd: '4', exe: 'AgentEditor', app: 'Agent Editor', title: 'Agent Editor', min: false }];
  assert.strictEqual(core.matchWindow(ws, 'chrome').hwnd, '2');
  assert.strictEqual(core.matchWindow(ws, 'Excel').hwnd, '3');
  assert.strictEqual(core.matchWindow(ws, 'shopify').hwnd, '1');
  assert.strictEqual(core.matchWindow(ws, '4').hwnd, '4');
  assert.strictEqual(core.matchWindow(ws, 'slack'), null);
  assert.strictEqual(core.matchWindow(ws, ''), null);
});
at('halo script: positions, pressed halo, one ripple per click, nothing outside the window or before the video', async () => {
  const csv = 'epoch_ms,x,y,down\n900,0.5,0.5,0\n1000,0.5,0.5,0\n1033,0.25,0.75,1\n1066,0.25,0.75,1\n1100,1.4,0.5,0';
  const lines = core.haloAss(csv, 1000, 1600, 900).split('\n').filter(l => l.startsWith('Dialogue'));
  assert.strictEqual(lines.filter(l => l.startsWith('Dialogue: 1')).length, 1, 'one ripple');
  assert.ok(lines[0].includes('\\pos(800,450)') && lines[0].startsWith('Dialogue: 0,0:00:00.00'));
  assert.ok(lines.some(l => l.includes('\\pos(400,675)\\fscx75')), 'pressed halo is smaller');
  assert.ok(!lines.some(l => l.includes('\\pos(2240')), 'outside the window: no halo');
  assert.strictEqual(core.assTime(3725.5), '1:02:05.50');
});
at('screen area: monitor source with a crop per edge', async () => {
  const a = core.captureArgs({ hwnd: '5', monitor: '65537', out: 'o.mp4', capSec: 60, fps: 30, quality: 28, encoder: 'h264_nvenc', crop: { left: 10, top: 0, right: 20, bottom: 40 } }).join(' ');
  assert.ok(a.includes('gfxcapture=hmonitor=65537') && !a.includes('hwnd='));
  assert.ok(a.includes('crop=trunc((iw-30)/2)*2:trunc((ih-40)/2)*2:10:0') && !a.includes('crop_left'));   // cut on the CPU (gfxcapture's crop blurs)
  const w = core.captureArgs({ hwnd: '5', out: 'o.mp4', capSec: 60, fps: 30, quality: 28, encoder: 'h264_nvenc', crop: 6 }).join(' ');
  assert.ok(w.includes('gfxcapture=hwnd=5') && w.includes('crop=trunc((iw-12)/2)*2:trunc((ih-12)/2)*2:6:6') && w.includes(',fps=30,hwdownload'));
});
at('window cut: exact content size, offset past the capture frame', async () => {
  const a = core.captureArgs({ hwnd: '5', out: 'o.mp4', capSec: 60, fps: 30, quality: 26, encoder: 'h264_nvenc', crop: { left: 100, top: 40, right: 400, bottom: 60, ww: 1000, w: 501, h: 300 } }).join(' ');
  assert.ok(a.includes('crop=500:300:100+(iw-1000)/2:40+(iw-1000)/2'), a);
  assert.ok(!a.includes('crop_left'));
});
at('a monitor handle must be a number', async () => {
  const root = tmpRoot();
  const r = new core.Recorder({ root, ffmpeg: 'f', owner: 'x', hooks: { run: fakeRun(), freeGB: () => 100 } });
  assert.ok(/handle is a number/.test((await r.start({ hwnd: '1', monitor: '1,movie=x' })).error));
  fs.rmSync(root, { recursive: true });
});
// ---- round 4: quality (D23) and storage (D24) ----
t('fit inside 1080p: aspect kept, never upscaled, even sizes', () => {
  assert.deepStrictEqual(core.fitSize(2560, 1440), { w: 1920, h: 1080 });
  assert.deepStrictEqual(core.fitSize(1280, 720), { w: 1280, h: 720 });
  assert.deepStrictEqual(core.fitSize(1279, 719), { w: 1278, h: 718 });
  assert.deepStrictEqual(core.fitSize(3840, 1600), { w: 1920, h: 800 });
  assert.deepStrictEqual(core.fitSize(1080, 1920), { w: 606, h: 1080 });
  assert.strictEqual(core.fitSize(0, 100), null);
});
t('capture args: canvas sizes window capture, ddagrab over 1080p is scaled, odd areas even, encoder for agents', () => {
  const base = { hwnd: '5', out: 'o.mp4', capSec: 60, fps: 30, quality: 24, encoder: 'h264_nvenc' };
  const g = core.captureArgs({ ...base, canvas: { w: 2560, h: 1440 } }).join(' ');
  assert.ok(g.includes(':width=1920:height=1080:scale_mode=bicubic:resize_mode=scale_aspect'), g);
  assert.ok(core.captureArgs(base).join(' ').includes(':width=-2:height=-2:resize_mode=scale_aspect'));
  const big = core.captureArgs({ ...base, dda: { x: 0, y: 0, w: 2560, h: 1440 } }).join(' ');
  assert.ok(big.includes('video_size=2560x1440,hwdownload,format=bgra,scale=1920:1080:flags=bicubic,format=yuv420p'), big);
  const small = core.captureArgs({ ...base, dda: { x: 10, y: 20, w: 1281, h: 721 } }).join(' ');
  assert.ok(small.includes('video_size=1280x720') && !small.includes('hwdownload') && !small.includes('scale='), 'GPU frames when no scale');
  const sw = core.captureArgs({ ...base, encoder: 'libx264', dda: { x: 0, y: 0, w: 2560, h: 1440 } }).join(' ');
  assert.ok(sw.includes('hwdownload,format=bgra,scale=1920:1080:flags=bicubic,format=yuv420p') && sw.split('hwdownload').length === 2);
  const s = core.captureArgs(base).join(' ');
  assert.ok(s.includes('-tune hq') && s.includes('-spatial-aq 1') && s.includes('-cq 24') && s.includes('-g 120'));
  const f15 = core.captureArgs({ ...base, fps: 15 }).join(' ');
  assert.ok(f15.includes('max_framerate=15') && f15.includes('-r 15') && f15.includes('-g 60'));
});
t('slugs are one safe folder name; agent folder drops the version', () => {
  assert.strictEqual(core.slug('../..'), 'unassigned');
  assert.strictEqual(core.slug('a/b\\c:d'), 'a-b-c-d');
  assert.strictEqual(core.slug('CON'), 'con-agent');
  assert.strictEqual(core.slug('lpt1'), 'lpt1-agent');
  assert.strictEqual(core.slug('x'.repeat(39) + '-y'), 'x'.repeat(39));
  assert.strictEqual(core.agentSlug('Dune v1.0'), 'dune');
  assert.strictEqual(core.agentSlug(null), 'unassigned');
  assert.deepStrictEqual(core.parseAgent('Dune v1.0'), { name: 'Dune', version: 'v1.0' });
  assert.deepStrictEqual(core.parseAgent('Dune'), { name: 'Dune', version: null });
  assert.strictEqual(core.ownerAgent({ by: 'user', target: 'Dune v1.0' }), 'Dune v1.0');
  assert.strictEqual(core.ownerAgent({ by: 'Mica v1.0', target: 'Dune v1.0' }), 'Mica v1.0');
  assert.strictEqual(core.ownerAgent({ by: 'user' }), null);
});
t('resolver: new layout per agent, saved, and the old YYYY-MM layout all resolve; root found from each', () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'rec-unit-'));
  const id = '20261216-101500-dune-v1-0';
  const fresh = core.recordingDir(root, id, 'Dune v1.0');
  assert.strictEqual(fresh, path.join(root, 'agents', 'dune', '2026-12', id));
  assert.strictEqual(core.recordingDir(root, id, null), path.join(root, 'agents', 'unassigned', '2026-12', id));
  assert.strictEqual(core.recordingDir(root, id), path.join(root, '2026-12', id), 'found nowhere: the old path');
  fs.mkdirSync(fresh, { recursive: true });
  assert.strictEqual(core.recordingDir(root, id), fresh);
  const saved = path.join(root, 'saved', 'dune', id); fs.mkdirSync(saved, { recursive: true }); fs.rmSync(fresh, { recursive: true });
  assert.strictEqual(core.recordingDir(root, id), saved);
  const oldId = '20261101-000000-x', old = path.join(root, '2026-11', oldId); fs.mkdirSync(old, { recursive: true });
  assert.strictEqual(core.recordingDir(root, oldId), old);
  for (const d of [fresh, saved, old]) assert.strictEqual(core.rootOfDir(d), root);
  fs.rmSync(root, { recursive: true });
});
const fakeChild = () => { const { EventEmitter } = require('events'); const c = new EventEmitter(); c.stdin = { write() { }, on() { } }; c.stdout = new EventEmitter(); c.stderr = new EventEmitter(); c.pid = 4321; c.exitCode = null; return c; };
at('start: folder under the owning agent, meta.agent, state.json dir, per-start fps and canvas', async () => {
  const root = tmpRoot(); core._reset();
  let spawned;
  const r = new core.Recorder({ root, ffmpeg: 'ffmpeg.exe', owner: 'x', hooks: { run: fakeRun(), freeGB: () => 100, spawn: (f, args) => { spawned = args; return fakeChild(); } } });
  const res = await r.start({ by: 'user', target: 'Dune v1.0', hwnd: '7', fps: 15, canvas: { w: 2560, h: 1440 } });
  clearTimeout(r.liveTimer); clearInterval(r.diskTimer);
  assert.ok(res.ok, JSON.stringify(res));
  assert.strictEqual(path.dirname(path.dirname(res.dir)), path.join(root, 'agents', 'dune'));
  const meta = core.readJson(path.join(res.dir, 'meta.json'));
  assert.deepStrictEqual(meta.agent, { name: 'Dune', version: 'v1.0' });
  assert.strictEqual(meta.by, 'user'); assert.strictEqual(meta.fps, 15);
  assert.strictEqual(r.state().dir, res.dir);
  const s = spawned.join(' ');
  assert.ok(s.includes('max_framerate=15') && s.includes('-r 15') && s.includes(':width=1920:height=1080'), s);
  const r2 = new core.Recorder({ root: tmpRoot(), ffmpeg: 'ffmpeg.exe', owner: 'x', hooks: { run: fakeRun(), freeGB: () => 100, spawn: () => fakeChild() } });
  const res2 = await r2.start({ by: 'user', hwnd: '7' });
  clearTimeout(r2.liveTimer); clearInterval(r2.diskTimer);
  assert.ok(res2.dir.includes(path.join('agents', 'unassigned')));
  fs.rmSync(root, { recursive: true }); fs.rmSync(r2.p.root, { recursive: true });
});
at('halo pass releases the job of a recording in the per-agent layout', async () => {
  const root = tmpRoot(), id = '20261216-101500-dune-v1-0';
  const dir = core.recordingDir(root, id, 'Dune v1.0'); fs.mkdirSync(dir, { recursive: true });
  core.writeJson(path.join(dir, 'meta.json'), { id, videoStartMs: 1000 });
  fs.writeFileSync(path.join(dir, 'cursor.csv'), 'epoch_ms,x,y,down\n1000,0.5,0.5,0\n1100,0.5,0.5,0\n');
  const job = path.join(root, 'jobs', `${id}.json`); core.writeJson(job, { id, dir, wait: 'halo' });
  const runner = async (f, args) => args.includes('subtitles=cursor.ass') ? { ok: false, stdout: '', stderr: '' }
    : { ok: true, stdout: '', stderr: 'Duration: 00:00:10.00, start\n Stream #0:0: Video: h264, yuv420p, 1920x1080, 30 fps' };
  assert.strictEqual(await core.drawHalo('ffmpeg.exe', dir, runner), false);
  assert.strictEqual(core.readJson(job).wait, undefined, 'job released at <root>/jobs');
  assert.ok(!fs.existsSync(path.join(root, 'agents', 'dune', 'jobs')));
  fs.rmSync(root, { recursive: true });
});
(async () => {
  for (const [name, fn] of tests) { n++; try { await fn(); } catch (e) { failed++; console.log(`FAIL ${name}: ${e.message}`); } }
  console.log(`${n - failed} passed, ${failed} failed`);
  process.exit(failed ? 1 : 0);
})();

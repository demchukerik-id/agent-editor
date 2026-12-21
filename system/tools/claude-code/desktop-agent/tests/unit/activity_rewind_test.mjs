#!/usr/bin/env node
// The activity and rewind tools through the real MCP server against the fake daemon, with a synthetic screen ring made by
// ffmpeg (needs ffmpeg on PATH). No real mouse, keyboard or Windows. Usage: node tests/unit/activity_rewind_test.mjs
import { execFileSync, spawn } from 'node:child_process';
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { decodePNG } from '../../server/pixels.mjs';
const here = new URL('.', import.meta.url).pathname, tmp = mkdtempSync(`${tmpdir()}/rewindtest-`);
const exe = `${tmp}/tools/desktop-agent/DesktopAgent.exe`, data = `${tmp}/desktop-agent`, ring = `${data}/rewind`;
mkdirSync(`${tmp}/tools/desktop-agent`, { recursive: true });
writeFileSync(exe, `#!/bin/sh\nexec node ${here}fake_daemon.mjs "$@"\n`); chmodSync(exe, 0o755);
let fails = 0; const ok = (c, what) => { console.log(`${c ? 'PASS' : 'FAIL'} ${what}`); if (!c) fails++; };
const srv = spawn('node', [`${here}../../server/index.mjs`], { env: { ...process.env, DESKTOP_AGENT_EXE: exe, DESKTOP_AGENT_PICTURES: `${tmp}/pics`, AGENT_NAME: 'Trace Test' }, stdio: ['pipe', 'pipe', 'inherit'] });
let buf = '', id = 0; const wait = new Map();
srv.stdout.on('data', d => { buf += d; let i; while ((i = buf.indexOf('\n')) >= 0) { const m = JSON.parse(buf.slice(0, i)); buf = buf.slice(i + 1); wait.get(m.id)?.(m); } });
const rpc = (method, params) => new Promise(r => { const n = ++id; wait.set(n, r); srv.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: n, method, params }) + '\n'); });
const tool = async (name, args) => { const r = (await rpc('tools/call', { name, arguments: args })).result, t = r.content.find(c => c.type === 'text').text, im = r.content.find(c => c.type === 'image'); return { err: r.isError, text: t, img: im && decodePNG(Buffer.from(im.data, 'base64')) }; };
await rpc('initialize', {});

// 1. No ring yet: both tools still answer.
let r = await tool('rewind', {}); ok(!r.err && /no screen ring yet/.test(r.text), `without a ring: ${r.text}`);

// 2. Calls are traced, typed text is not, a failure is counted.
await tool('list_windows', {});
await tool('computer', { action: 'takeover_start', window_id: '0x1', screenshot: false });
await tool('computer', { action: 'type', text: 'hunter2 secret' });
await tool('computer', { action: 'no_such_action' });
const day = readdirSync(`${data}/trace`)[0], raw = readFileSync(`${data}/trace/${day}/Trace_Test.jsonl`, 'utf8');
ok(raw.trim().split('\n').length === 5, `5 calls in the trace file (${raw.trim().split('\n').length})`);
ok(!raw.includes('hunter2') && raw.includes('14 chars'), 'the typed text is not stored, only its length');
r = await tool('activity', { agent: 'trace test' }); let j = JSON.parse(r.text);
ok(j.efficiency.calls === 5 && j.efficiency.failed === 1 && j.calls.length === 5, `activity: 5 calls, 1 failed (${JSON.stringify(j.efficiency)})`);
ok(!r.img, 'no pictures without a ring');
ok(JSON.parse((await tool('activity', { agent: 'Nobody' })).text).efficiency.calls === 0, 'an unknown agent has 0 calls');

// 3. A ring of three 10 s segments, 4 fps: blue; at +14 s red for good; a 6 s hole; then green, ending 1 s in the future.
mkdirSync(ring, { recursive: true });
const end = Date.now() + 1000, seg = (start, vf) => { const file = `seg-${start}.mp4`; execFileSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', `color=c=blue:s=1280x720:r=4:d=10${vf}`, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', `${ring}/${file}`]); return { file, start, end: start + 10000, width: 1280, height: 720, fps: 4 }; };
const s0 = end - 36000, red = ",drawbox=c=red:t=fill:enable='gte(t,4)'";
const segments = [seg(s0, ''), seg(s0 + 10000, red), seg(s0 + 26000, ',drawbox=c=green:t=fill')];
writeFileSync(`${ring}/index.json`, JSON.stringify({ segments: [...segments, { file: 'seg-1.mp4', start: 1, end: 2, width: 1, height: 1, fps: 4 }] }));
r = await tool('rewind', { from: '1' });
const times = [...r.text.matchAll(/^\d+\. (\S+)/gm)].map(m => m[1]), hms = t => new Date(t).toTimeString().slice(0, 8);
ok(times.length === 3 && times[1] === hms(s0 + 14000) && times[2] === hms(s0 + 26000), `rewind finds the 3 different screens at the right second: ${times}`);
ok(/Not recorded: /.test(r.text), 'the hole is reported');
const px = (img, x, y) => [...img.data.subarray((y * img.width + x) * 4, (y * img.width + x) * 4 + 3)];
ok(r.img.width < 1600 && px(r.img, 200, 100)[2] > 200 && px(r.img, 700, 100)[0] > 200, `sheet ${r.img.width}x${r.img.height}: blue, then red`);
r = await tool('rewind', { from: String((Date.now() - s0 - 15000) / 60000), frames: 1 });
ok(r.img.width === 1288 && px(r.img, 600, 300)[0] > 200, `frames 1: one full-size picture (${r.img.width} px wide), red`);
r = await tool('rewind', { from: '600', to: '590' }); ok(!r.img && /nothing recorded/.test(r.text), 'outside the ring says so');
r = await tool('rewind', { from: 'soon' }); ok(r.err && /not a time/.test(r.text), 'a bad time is refused');
r = await tool('rewind', { from: '1', to: '2' }); ok(r.err && /must be before/.test(r.text), 'from after to is refused');

// 4. activity now shows the screen after the calls (green), failure included.
r = await tool('activity', { frames: 4 }); j = JSON.parse(r.text);
ok(r.img && px(r.img, 100, 100)[1] > 90 && px(r.img, 100, 100)[2] < 60, `activity adds a contact sheet from the ring (${r.img?.width}x${r.img?.height})`);
ok(!(await tool('activity', { frames: 0 })).img, 'frames 0: no pictures');
srv.stdin.end(); rmSync(tmp, { recursive: true, force: true });
console.log(fails ? `${fails} FAILED` : 'all passed'); process.exit(fails ? 1 : 0);

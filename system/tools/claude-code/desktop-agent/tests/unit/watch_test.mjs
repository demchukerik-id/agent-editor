#!/usr/bin/env node
// The live watcher (server/watch.mjs) offline: a fake shot() that serves synthetic screens. Only meaningful changes are
// kept (not identical frames, not a cursor-sized change), small changes add up, keep is honoured, the contact sheet
// decodes at the right size, watch_read resets, the loop keeps its rate, stops by itself and on watch_stop, and the
// pause/resume wrappers call the daemon. Also times decode + diff on a real-size picture. Usage: node tests/unit/watch_test.mjs
import { createHash } from 'node:crypto';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { encodePNG } from './png_encode.mjs';
import { decodePNG } from '../../server/pixels.mjs';
import { createWatcher, frameDiff, downscale, pauseWorker } from '../../server/watch.mjs';
let fails = 0; const ok = (c, what) => { console.log(`${c ? 'PASS' : 'FAIL'} ${what}`); if (!c) fails++; };
const sleep = ms => new Promise(r => setTimeout(r, ms));

// A 400x300 "screen": grey, plus rectangles the test paints.
const W = 400, H = 300; let scene = [];
function render() {
	const d = new Uint8Array(W * H * 4);
	for (let o = 0; o < d.length; o += 4) d.set([90, 90, 90, 255], o);
	for (const [x, y, w, h, c] of scene) for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) d.set([...c, 255], (j * W + i) * 4);
	return d;
}
let shots = 0, released = 0;
const shot = async () => { shots++; const data = encodePNG(W, H, render(), 3, 4); return { r: { size: [W * 2, H * 2], origin: [0, 0], screen_per_picture_px: 2 }, png: '/fake.png', data, hash: createHash('md5').update(data).digest('hex') }; };

// 1. Keeping only meaningful frames.
const w = createWatcher({ shot, release: () => released++ });
w.start({ every_s: 60, scale: 0.3, keep: 12 }); await sleep(30);   // the first tick runs at once
ok(w.status().kept === 1, 'first frame kept at start');
await w.tick(); ok(w.status().kept === 1 && w.status().unchanged === 1, 'identical frame not kept (hash, no decode)');
scene.push([200, 150, 16, 16, [255, 255, 255]]); await w.tick();
ok(w.status().kept === 1 && w.status().cursor_sized === 1, 'cursor-sized change (16x16) not kept');
scene.push([0, 0, 200, 300, [200, 40, 40]]); await w.tick();
ok(w.status().kept === 2, 'large change (left half red) kept');
ok(released === w.status().shots, 'every picture released after use');

// 2. Contact sheet and reset.
let r = w.read();
ok(r.frames.length === 2 && r.frames[0].changed_pct === null && r.frames[1].changed_pct > 30, `read lists 2 frames, second ${r.frames[1].changed_pct}% changed`);
const fw = Math.round(W * 0.3), fh = Math.round(H * 0.3), sheet = decodePNG(r.image);
ok(sheet.width === 2 * fw + 3 * 4 && sheet.height === fh + 14 + 2 * 4 && r.width === sheet.width, `contact sheet decodes, ${sheet.width}x${sheet.height} (2 frames side by side)`);
const at = (x, y) => [...sheet.data.subarray((y * sheet.width + x) * 4, (y * sheet.width + x) * 4 + 3)];
ok(at(4 + fw + 4 + 10, 4 + 14 + 40).join() === '200,40,40', 'newest frame (right) shows the red half');
ok(at(4 + 10, 4 + 14 + 40).join() === '90,90,90', 'first frame (left) shows the grey screen');
ok(Array.from({ length: 60 }, (_, i) => at(6 + i, 8)).some(p => p.every(v => v > 200)), 'time label burned in');
ok(/2 frames since/.test(r.text) && /newest last/.test(r.text), 'text lists the frames');
r = w.read(); ok(r.image === null && r.frames.length === 0 && /no meaningful change/.test(r.text), 'watch_read resets: second read has nothing new');

// 3. Small changes add up against the last kept frame.
for (let k = 0; k < 4; k++) { scene.push([220 + k * 40, 20, 16, 16, [20, 200, 20]]); await w.tick(); }
ok(w.status().kept >= 3, `four separate cursor-sized changes add up to a kept frame (kept ${w.status().kept})`);
w.read();

// 4. keep limit and dropped count.
w.start({ every_s: 60, scale: 0.3, keep: 3 });
for (let k = 0; k < 5; k++) { scene.push([0, 0, W, H, [k * 40, 100, 255 - k * 40]]); await w.tick(); }
ok(w.status().frames_held === 3, 'keep=3 holds only 3 frames');
r = w.read(); ok(r.frames.length === 3 && r.dropped === 2 && /2 older frame/.test(r.text), 'read shows the 3 newest and says 2 were dropped');
const s3 = decodePNG(r.image); ok(s3.width === 2 * fw + 3 * 4 && s3.height === 2 * (fh + 14) + 3 * 4, `3 frames: 2x2 grid ${s3.width}x${s3.height}`);
ok(w.read({ since: 0 }).frames.length === 3, 'since=0 returns every held frame again');
w.stop(); ok(!w.status().running && /watch_stop/.test(w.status().stopped_reason), 'watch_stop stops');
const n0 = shots; await sleep(60); ok(shots === n0, 'no shots after stop');

// 5. Loop rate, auto-stop after idle, idle cost zero.
shots = 0; const w2 = createWatcher({ shot });
w2.start({ every_s: 0.05, idle_ms: 400 }); await sleep(300);
const rate = shots; ok(rate >= 2 && rate <= 8, `loop at 50 ms took ${rate} shots in 300 ms (at most one per every_s)`);   // lower bound loose: a busy PC slows the timers; the upper bound is the rule
w2.read(); await sleep(250); ok(w2.status().running, 'a read keeps it running past idle_ms from start');
await sleep(400); ok(!w2.status().running && /auto-stopped/.test(w2.status().stopped_reason), `auto-stop after idle: "${w2.status().stopped_reason}"`);
const n1 = shots; await sleep(150); ok(shots === n1, 'no shots after auto-stop');

// 6. Errors don't stop the loop; a missing picture is reported.
let bad = 0; const w3 = createWatcher({ shot: async () => { if (bad++ < 2) throw new Error('daemon busy'); return { r: { status: 'stopped' } }; } });
w3.start({ every_s: 0.02 }); await sleep(120); w3.stop();
ok(w3.status().errors === 2 && w3.status().shots >= 1 && /no picture/.test(w3.status().last_error), 'shot errors counted, loop goes on, missing picture reported');

// 7. Pause / resume wrappers.
const calls = []; const call = async (m, p) => { calls.push([m, p]); return { status: 'ok' }; };
const w4 = createWatcher({ shot, call });
await w4.pause_worker('Haiku-1'); await w4.resume_worker('Haiku-1');
ok(JSON.stringify(calls) === '[["pause_agent",{"agent":"Haiku-1"}],["resume_agent",{"agent":"Haiku-1"}]]', 'pause_worker / resume_worker call pause_agent / resume_agent');
let threw = false; try { await pauseWorker(call, ''); } catch { threw = true; } ok(threw, 'pause without an agent name throws');

// 8. Cost on a real-size picture (1568x882): decode + diff, and downscale when kept.
const dir = '/mnt/c/Users/demch/OneDrive/Pictures/Screenshots';
const real = existsSync(dir) ? readdirSync(dir).filter(f => f.endsWith('.png')).sort().reverse()[0] : null;
let big;
if (real) { const src = decodePNG(readFileSync(`${dir}/${real}`)); big = downscale(src, 1568 / src.width); }
else { big = { width: 1568, height: 882, data: new Uint8Array(1568 * 882 * 4).map((_, i) => (i * 7919) % 251) }; }
const png = encodePNG(big.width, big.height, big.data, 3, 4), other = new Uint8Array(big.data); other.fill(255, 0, other.length >> 2);
const b2 = { width: big.width, height: big.height, data: other };
const times = [];
for (let k = 0; k < 5; k++) { const t0 = performance.now(); const img = decodePNG(png); frameDiff(b2, img); times.push(performance.now() - t0); }
const t1 = performance.now(); downscale(big, 0.3); const dms = performance.now() - t1;
times.sort((a, b) => a - b);
ok(times[2] < 150, `decode + diff ${big.width}x${big.height} (${real ? 'real screenshot' : 'synthetic'}, ${Math.round(png.length / 1024)} KB): median ${times[2].toFixed(1)} ms, max ${times[4].toFixed(1)} ms; downscale 0.3: ${dms.toFixed(1)} ms`);

console.log(fails ? `${fails} FAILED` : 'all passed'); process.exit(fails ? 1 : 0);

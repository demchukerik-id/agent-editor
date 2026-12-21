#!/usr/bin/env node
// changeCheck: the brush outline over a just-painted cell must not fail the colour check, and a 1 px marching-ants
// line on a merged selection outline is tolerated while a filled black block is not (Knox, live run 2026-12-19).
import { changeCheck } from '../../server/pixels.mjs';
const W = 120, H = 80, img = c => { const d = new Uint8Array(W * H * 4); for (let i = 0; i < W * H; i++) d.set([...c, 255], i * 4); return { width: W, height: H, data: d }; };
const put = (im, x, y, c) => im.data.set([...c, 255], (y * W + x) * 4);
let fails = 0; const ok = (c, w) => { console.log(`${c ? 'PASS' : 'FAIL'} ${w}`); if (!c) fails++; };
const BG = [80, 96, 128], RED = [200, 40, 40], grid = { x: 0, y: 0, cw: 10, ch: 10 };
// a 3-cell red row at cells (2..4, 2); the outline ring covers the last cell's centre
let before = img(BG), after = img(BG);
for (let y = 20; y < 30; y++) for (let x = 20; x < 50; x++) put(after, x, y, RED);
for (let a = 0; a < 360; a += 10) put(after, 45 + Math.round(5 * Math.cos(a * Math.PI / 180)), 25 + Math.round(5 * Math.sin(a * Math.PI / 180)), [240, 240, 240]);
put(after, 45, 25, [240, 240, 240]);
const exp = { rects: [[20, 20, 30, 10]], color: '#c82828', grid };
let r = changeCheck({ before, after, canvas: [0, 0, W, H], allowed: [[18, 18, 34, 14]], expect: exp });
ok(!r.ok, `without the mask the outline fails the row (${r.reason})`);
r = changeCheck({ before, after, canvas: [0, 0, W, H], allowed: [[18, 18, 34, 14]], expect: { ...exp, mask: [[33, 13, 24, 24]] } });
ok(r.ok && r.colour_match === 1, `with the pointer mask the row passes (match ${r.colour_match})`);
// ants: a 1 px dashed white/black line outside the allowed region but inside the selections' box
before = img(BG); after = img(BG);
for (let x = 60; x < 100; x++) put(after, x, 50, x % 4 < 2 ? [240, 240, 240] : [0, 0, 0]);
const sel = [55, 40, 50, 20];
r = changeCheck({ before, after, canvas: [0, 0, W, H], allowed: [], bands: [], antsBox: sel, step: 1 });
ok(r.ok, `a 1 px ants line inside the selections' box is tolerated (outside ${r.outside_changed})`);
r = changeCheck({ before, after, canvas: [0, 0, W, H], allowed: [], bands: [], antsBox: null, step: 1 });
ok(!r.ok, 'the same line without a selection box fails');
before = img(BG); after = img(BG);
for (let y = 45; y < 55; y++) for (let x = 60; x < 80; x++) put(after, x, y, [0, 0, 0]);
r = changeCheck({ before, after, canvas: [0, 0, W, H], allowed: [], bands: [], antsBox: sel, step: 1 });
ok(!r.ok, `a filled black block inside the box still fails (${r.reason})`);
console.log(fails ? `${fails} FAILED` : 'all passed'); process.exit(fails ? 1 : 0);

#!/usr/bin/env node
// Offline checks for server/pixels.mjs: PNG decoding, pixel_plan's grid / palette / rectangles, and the change check.
// Usage: node tests/unit/pixel_plan_test.mjs
import { encodePNG } from './png_encode.mjs';
import { decodePNG, pixelPlan, changeCheck, hex } from '../../server/pixels.mjs';

let fails = 0; const ok = (cond, what) => { console.log(`${cond ? 'PASS' : 'FAIL'} ${what}`); if (!cond) fails++; };

// The reference: 16x12 cells of 4 px. Background sky blue, a red helmet shape, a dark visor.
const BG = [120, 180, 230], RED = [200, 40, 40], VIS = [30, 30, 40], GW = 16, GH = 12, S = 4;
const grid = Array.from({ length: GH }, (_, y) => Array.from({ length: GW }, (_, x) => {
	if (y >= 5 && y <= 6 && x >= 6 && x <= 11) return VIS;
	if ((y >= 2 && y <= 9 && x >= 4 && x <= 12) || (y === 1 && x >= 6 && x <= 10)) return RED;
	return BG;
}));
function render(noise) {
	const w = GW * S, h = GH * S, d = new Uint8Array(w * h * 4);
	for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
		let c = grid[Math.floor(y / S)][Math.floor(x / S)];
		// anti-aliased edges: the first pixel of a cell whose left neighbour differs is a blend of the two
		if (noise && x % S === 0 && x > 0) { const l = grid[Math.floor(y / S)][x / S - 1]; if (l !== c) c = c.map((v, i) => (v + l[i]) >> 1); }
		d.set([...c, 255], (y * w + x) * 4);
	}
	return { w, h, d };
}

// 1. Decoder round trip (RGBA and RGB, every filter type)
const clean = render(false);
for (const ch of [4, 3]) {
	const img = decodePNG(encodePNG(clean.w, clean.h, clean.d, ch));
	ok(img.width === clean.w && img.height === clean.h && Buffer.compare(Buffer.from(img.data), Buffer.from(clean.d)) === 0, `decoder round trip, ${ch === 4 ? 'RGBA' : 'RGB'}, filters 0-4`);
}

// 2-4. Plan: cell size, palette, rectangles cover every non-background cell exactly once
for (const noise of [false, true]) {
	const r = render(noise), t = performance.now();
	const plan = pixelPlan(decodePNG(encodePNG(r.w, r.h, r.d)));
	const ms = Math.round(performance.now() - t), tag = noise ? ' (anti-aliased edges)' : '';
	ok(plan.cell_px === S && plan.grid[0] === GW && plan.grid[1] === GH, `cell size ${plan.cell_px} px, grid ${plan.grid.join('x')}${tag}`);
	ok(plan.background === hex(...BG) && plan.palette.length === 3 && plan.paint_order.join() === [hex(...RED), hex(...VIS)].join(), `palette ${plan.palette.join(' ')}, background ${plan.background}, order ${plan.paint_order.join(' ')}${tag}`);
	const cover = Array.from({ length: GH }, () => Array(GW).fill(null)); let twice = 0;
	for (const c of plan.colours) for (const [x, y, w, h] of c.rects) for (let yy = y; yy < y + h; yy++) for (let xx = x; xx < x + w; xx++) { if (cover[yy][xx]) twice++; cover[yy][xx] = c.hex; }
	let wrong = 0; for (let y = 0; y < GH; y++) for (let x = 0; x < GW; x++) { const want = grid[y][x] === BG ? null : hex(...grid[y][x]); if (cover[y][x] !== want) wrong++; }
	ok(twice === 0 && wrong === 0, `rectangles cover every non-background cell once: ${plan.counts.rects} rects, ${wrong} wrong cells, ${twice} doubled${tag} (${ms} ms)`);
}
const p0 = pixelPlan(decodePNG(encodePNG(clean.w, clean.h, clean.d)));
console.log('plan reply:', JSON.stringify(p0).length, 'bytes;', p0.summary);
console.log('rects:', JSON.stringify(p0.colours.map(c => [c.hex, c.rects])));

// 5. Change check on synthetic window pictures (200x150; canvas [20,20,160,120]; a selection/fill at [60,40,40,30])
const mk = (w, h, c) => { const d = new Uint8Array(w * h * 4); for (let i = 0; i < w * h; i++) d.set([...c, 255], i * 4); return { width: w, height: h, data: d }; };
const paint = (img, [x, y, w, h], c) => { const o = { width: img.width, height: img.height, data: new Uint8Array(img.data) }; for (let yy = y; yy < y + h; yy++) for (let xx = x; xx < x + w; xx++) o.data.set([...c, 255], (yy * img.width + xx) * 4); return o; };
const before = mk(200, 150, [255, 255, 255]), canvas = [20, 20, 160, 120], R = [60, 40, 40, 30];
const filled = paint(before, R, RED);
let c = changeCheck({ before, after: filled, canvas, allowed: [R], expect: { rects: [R], color: hex(...RED) } });
ok(c.ok && c.colour_match === 1, `fill inside the allowed region passes (colour match ${c.colour_match})`);
c = changeCheck({ before, after: paint(filled, [120, 100, 6, 6], VIS), canvas, allowed: [R], expect: { rects: [R], color: hex(...RED) } });
ok(!c.ok && /outside/.test(c.reason), `a 6x6 blob outside fails: ${c.reason}`);
let ants = filled; for (let x = R[0] - 1; x < R[0] + R[2] + 1; x += 2) { ants = paint(ants, [x, R[1] - 1, 1, 1], [0, 0, 0]); ants = paint(ants, [x, R[1] + R[3], 1, 1], [0, 0, 0]); }
for (let y = R[1]; y < R[1] + R[3]; y += 2) { ants = paint(ants, [R[0] - 1, y, 1, 1], [0, 0, 0]); ants = paint(ants, [R[0] + R[2], y, 1, 1], [0, 0, 0]); }
c = changeCheck({ before, after: ants, canvas, allowed: [R], expect: { rects: [R], color: hex(...RED) } });
ok(c.ok, `marching-ants border noise passes (${c.outside_changed} outside)`);
c = changeCheck({ before: filled, after: paint(filled, [90, 60, 20, 20], VIS), canvas, allowed: [], bands: [R] });
ok(!c.ok, `an earlier selection's inside is not allowed, only its edge (${c.outside_changed} outside)`);
c = changeCheck({ before, after: paint(before, [0, 0, 200, 150], RED), canvas, allowed: [R], expect: { rects: [R], color: hex(...RED) } });
ok(!c.ok, `a fill that covers the whole canvas fails: ${c.reason}`);
c = changeCheck({ before, after: paint(before, R, VIS), canvas, allowed: [R], expect: { rects: [R], color: hex(...RED) } });
ok(!c.ok && /expected region/.test(c.reason), `the wrong colour fails: ${c.reason}`);
c = changeCheck({ before, after: paint(before, [0, 0, 15, 15], VIS), canvas, allowed: [] });
ok(c.ok, 'changes outside the canvas rect are ignored');

console.log(fails ? `${fails} FAILED` : 'all passed'); process.exit(fails ? 1 : 0);

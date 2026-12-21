// Pixel helpers for the desktop server, no dependencies: a PNG decoder, the pixel-art planner behind pixel_plan, and
// the change check that stops a drawing batch at the first unexpected change (Erik, 2026-12-19: notice mistakes at once).
import { inflateSync } from 'node:zlib';

// PNG -> { width, height, data: RGBA Uint8Array }. Non-interlaced; grey/palette at 1-8 bits, RGB/RGBA/grey+alpha at 8.
export function decodePNG(buf, maxRows = Infinity) {
	if (buf.readUInt32BE(0) !== 0x89504e47) throw new Error('not a PNG');
	let p = 8, w = 0, h = 0, depth = 0, ct = 0, plte = null, trns = null; const idat = [];
	while (p < buf.length) {
		const len = buf.readUInt32BE(p), type = buf.toString('latin1', p + 4, p + 8), d = buf.subarray(p + 8, p + 8 + len);
		if (type === 'IHDR') {
			w = d.readUInt32BE(0); h = d.readUInt32BE(4); depth = d[8]; ct = d[9];
			if (d[12]) throw new Error('interlaced PNG is not supported');
			const ok = { 0: [1, 2, 4, 8], 3: [1, 2, 4, 8], 2: [8], 4: [8], 6: [8] }[ct];
			if (!ok || !ok.includes(depth)) throw new Error(`PNG colour type ${ct} at ${depth} bits is not supported`);
		} else if (type === 'PLTE') plte = d; else if (type === 'tRNS') trns = d; else if (type === 'IDAT') idat.push(d); else if (type === 'IEND') break;
		p += 12 + len;
	}
	const ch = { 0: 1, 2: 3, 3: 1, 4: 2, 6: 4 }[ct], bpp = Math.max(1, (ch * depth) >> 3), stride = (w * ch * depth + 7) >> 3;
	const raw = inflateSync(Buffer.concat(idat)), rows = Math.min(h, maxRows);
	const out = new Uint8Array(w * h * 4); let prev = new Uint8Array(stride), cur = new Uint8Array(stride);
	for (let y = 0; y < rows; y++) {
		const f = raw[y * (stride + 1)], src = raw.subarray(y * (stride + 1) + 1, (y + 1) * (stride + 1));
		for (let i = 0; i < stride; i++) {
			const a = i >= bpp ? cur[i - bpp] : 0, b = prev[i], c = i >= bpp ? prev[i - bpp] : 0; let v = src[i];
			if (f === 1) v += a; else if (f === 2) v += b; else if (f === 3) v += (a + b) >> 1;
			else if (f === 4) { const pa = Math.abs(b - c), pb = Math.abs(a - c), pc = Math.abs(a + b - 2 * c); v += pa <= pb && pa <= pc ? a : pb <= pc ? b : c; }
			else if (f !== 0) throw new Error(`bad PNG filter ${f}`);
			cur[i] = v;
		}
		for (let x = 0, o = y * w * 4; x < w; x++, o += 4) {
			if (depth < 8) {
				const v = (cur[(x * depth) >> 3] >> (8 - depth - ((x * depth) & 7))) & ((1 << depth) - 1);
				if (ct === 3) { out[o] = plte[v * 3]; out[o + 1] = plte[v * 3 + 1]; out[o + 2] = plte[v * 3 + 2]; out[o + 3] = trns && v < trns.length ? trns[v] : 255; }
				else { const g = Math.round(v * 255 / ((1 << depth) - 1)); out[o] = out[o + 1] = out[o + 2] = g; out[o + 3] = 255; }
				continue;
			}
			const s = x * ch;
			if (ct === 6) { out[o] = cur[s]; out[o + 1] = cur[s + 1]; out[o + 2] = cur[s + 2]; out[o + 3] = cur[s + 3]; }
			else if (ct === 2) { out[o] = cur[s]; out[o + 1] = cur[s + 1]; out[o + 2] = cur[s + 2]; out[o + 3] = trns && trns.length >= 6 && trns.readUInt16BE(0) === cur[s] && trns.readUInt16BE(2) === cur[s + 1] && trns.readUInt16BE(4) === cur[s + 2] ? 0 : 255; }
			else if (ct === 3) { const v = cur[s]; out[o] = plte[v * 3]; out[o + 1] = plte[v * 3 + 1]; out[o + 2] = plte[v * 3 + 2]; out[o + 3] = trns && v < trns.length ? trns[v] : 255; }
			else if (ct === 4) { out[o] = out[o + 1] = out[o + 2] = cur[s]; out[o + 3] = cur[s + 1]; }
			else { out[o] = out[o + 1] = out[o + 2] = cur[s]; out[o + 3] = trns && trns.length >= 2 && trns.readUInt16BE(0) === cur[s] ? 0 : 255; }
		}
		[prev, cur] = [cur, prev];
	}
	return { width: w, height: h, data: out };
}

export const hex = (r, g, b) => '#' + [r, g, b].map(v => v.toString(16).padStart(2, '0')).join('');
export const parseHex = s => { const m = String(s).trim().replace(/^#/, '').match(/^([0-9a-f]{6})$/i); if (!m) throw new Error(`colour "${s}" is not #rrggbb`); const n = parseInt(m[1], 16); return [n >> 16, (n >> 8) & 255, n & 255]; };
const dist = (a, b) => Math.max(Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1]), Math.abs(a[2] - b[2]));   // largest channel difference
const px = (img, x, y) => { const o = (y * img.width + x) * 4, d = img.data; return d[o + 3] < 128 ? [-1, -1, -1] : [d[o], d[o + 1], d[o + 2]]; };   // transparent = [-1,-1,-1]
const same = (a, b, tol) => (a[0] < 0 || b[0] < 0) ? a[0] === b[0] : dist(a, b) <= tol;

// Colour changes along every row and column, as zones [a, b]: a clean edge is [x, x]; runs of 1-2 px between longer runs
// (anti-aliased edges) join into one zone, so the true edge is anywhere inside it.
function edgeZones(img, axis, tol) {
	const n = axis === 'x' ? img.width : img.height, lines = axis === 'x' ? img.height : img.width, zones = [];
	for (let l = 0; l < lines; l++) {
		const runs = []; let start = 0, prev = axis === 'x' ? px(img, 0, l) : px(img, l, 0);
		for (let i = 1; i <= n; i++) {
			const c = i < n ? (axis === 'x' ? px(img, i, l) : px(img, l, i)) : null;
			if (!c || !same(c, prev, tol)) { runs.push([start, i]); start = i; prev = c; }
		}
		for (let r = 1; r < runs.length; r++) {
			let a = runs[r][0], k = r;
			while (k < runs.length - 1 && runs[k][1] - runs[k][0] <= 2) k++;   // short runs at a boundary: one zone
			zones.push([a, runs[k][0]]); r = k;
		}
	}
	return zones;
}
// For cell size s, the grid offset that most edge zones agree with, and that share.
function alignment(zones, s) {
	if (!zones.length) return { off: 0, share: 1 };
	const hist = new Uint32Array(s);
	for (const [a, b] of zones) { const seen = new Set(); for (let p = a; p <= Math.min(b, a + s - 1); p++) seen.add(p % s); for (const r of seen) hist[r]++; }
	let off = 0; for (let r = 1; r < s; r++) if (hist[r] > hist[off]) off = r;
	return { off, share: hist[off] / zones.length };
}
// The colour most of a cell's inner pixels have (their average) (the 1-px ring is left out when the cell is 3 px or more: edge noise).
function cellColour(img, x0, y0, s, tol) {
	const m = s >= 3 ? 1 : 0, counts = [];
	for (let y = y0 + m; y < y0 + s - m; y++) for (let x = x0 + m; x < x0 + s - m; x++) {
		const c = px(img, x, y), hit = counts.find(e => same(e.c, c, tol)); if (hit) { hit.n++; hit.s.forEach((v, i) => { hit.s[i] = v + c[i]; }); } else counts.push({ c, n: 1, s: [...c] });
	}
	counts.sort((a, b) => b.n - a.n); const total = (s - 2 * m) ** 2;
	const t = counts[0]; return { c: t.c[0] < 0 ? t.c : t.s.map(v => Math.round(v / t.n)), uniform: t.n / total >= 0.75 };   // the average of the agreeing pixels
}

// The pixel-art grid of a picture: cell size in picture px, grid origin and size, and each cell's colour.
export function detectGrid(img, tol = 10) {
	const zx = edgeZones(img, 'x', tol), zy = edgeZones(img, 'y', tol), max = Math.min(128, Math.floor(Math.min(img.width, img.height) / 2));
	for (let s = max; s >= 2; s--) {
		const ax = alignment(zx, s), ay = alignment(zy, s);
		if (ax.share < 0.85 || ay.share < 0.85) continue;   // nearly every edge must sit on the grid
		const gw = Math.floor((img.width - ax.off) / s), gh = Math.floor((img.height - ay.off) / s); if (gw < 1 || gh < 1) continue;
		const cells = []; let uniform = 0;
		for (let gy = 0; gy < gh; gy++) for (let gx = 0; gx < gw; gx++) { const c = cellColour(img, ax.off + gx * s, ay.off + gy * s, s, tol); cells.push(c.c); if (c.uniform) uniform++; }
		if (uniform / cells.length >= 0.97) return { cell: s, origin: [ax.off, ay.off], gw, gh, cells, uniform: +(uniform / cells.length).toFixed(3) };
	}
	const cells = []; for (let y = 0; y < img.height; y++) for (let x = 0; x < img.width; x++) cells.push(px(img, x, y));
	return { cell: 1, origin: [0, 0], gw: img.width, gh: img.height, cells, uniform: 1 };
}

// Palette: colours within `merge` of a more frequent one join it; then the rarest join their nearest until max_colors.
function quantize(cells, maxColors, merge) {
	const uniq = new Map(); for (const c of cells) { const k = c.join(); uniq.set(k, { c, n: (uniq.get(k)?.n ?? 0) + 1 }); }
	const pal = [], map = new Map();
	for (const u of [...uniq.values()].sort((a, b) => b.n - a.n)) {
		const hit = pal.find(p => (p.c[0] < 0) === (u.c[0] < 0) && (u.c[0] < 0 || dist(p.c, u.c) <= merge));
		if (hit) { hit.n += u.n; map.set(u.c.join(), hit); } else { const p = { c: u.c, n: u.n }; pal.push(p); map.set(u.c.join(), p); }
	}
	while (pal.filter(p => p.c[0] >= 0).length > maxColors) {
		const opaque = pal.filter(p => p.c[0] >= 0).sort((a, b) => a.n - b.n), r = opaque[0];
		const into = opaque.slice(1).reduce((best, p) => dist(p.c, r.c) < dist(best.c, r.c) ? p : best);
		into.n += r.n; for (const [k, v] of map) if (v === r) map.set(k, into); pal.splice(pal.indexOf(r), 1);
	}
	return { pal, idx: cells.map(c => pal.indexOf(map.get(c.join()))) };
}

// Fewest rectangles for one colour: horizontal runs per row, equal runs in the next rows stacked into one rectangle.
export function rectsOf(idx, gw, gh, want) {
	const out = [], open = new Map();   // "x,w" -> rect still growing downwards
	for (let y = 0; y < gh; y++) {
		const runs = [];
		for (let x = 0; x < gw;) { if (idx[y * gw + x] !== want) { x++; continue; } let e = x; while (e < gw && idx[y * gw + e] === want) e++; runs.push([x, e - x]); x = e; }
		const next = new Map();
		for (const [x, w] of runs) { const k = `${x},${w}`, r = open.get(k); if (r) { r[3]++; next.set(k, r); } else { const n = [x, y, w, 1]; out.push(n); next.set(k, n); } }
		open.clear(); for (const [k, v] of next) open.set(k, v);
	}
	return out.sort((a, b) => b[2] * b[3] - a[2] * a[3]);
}

// The whole plan behind pixel_plan.
export function pixelPlan(img, { max_colors = 16, background = 'auto', merge = 24, max_rects = 3000 } = {}) {
	const g = detectGrid(img), { pal, idx } = quantize(g.cells, max_colors, merge);
	let bg = -1;
	if (background === 'auto') {   // the colour most border cells have (transparent counts)
		const n = new Map(); const add = i => n.set(idx[i], (n.get(idx[i]) ?? 0) + 1);
		for (let x = 0; x < g.gw; x++) { add(x); add((g.gh - 1) * g.gw + x); } for (let y = 0; y < g.gh; y++) { add(y * g.gw); add(y * g.gw + g.gw - 1); }
		bg = [...n].sort((a, b) => b[1] - a[1])[0][0];
	} else if (background && background !== 'none') {
		const want = parseHex(background); let best = -1;
		pal.forEach((p, i) => { if (p.c[0] >= 0 && dist(p.c, want) <= merge && (best < 0 || dist(p.c, want) < dist(pal[best].c, want))) best = i; });
		bg = best;
	}
	const colours = pal.map((p, i) => ({ i, hex: p.c[0] < 0 ? 'transparent' : hex(...p.c), cells: idx.filter(v => v === i).length }))
		.filter(c => c.cells).sort((a, b) => b.cells - a.cells);
	const skipped = colours.filter(c => c.i === bg || c.hex === 'transparent').map(c => c.hex);
	const paint = colours.filter(c => !skipped.includes(c.hex)).map(c => ({ hex: c.hex, cells: c.cells, rects: rectsOf(idx, g.gw, g.gh, c.i) }));
	const nRects = paint.reduce((s, c) => s + c.rects.length, 0);
	const bgHex = bg >= 0 ? pal[bg].c[0] < 0 ? 'transparent' : hex(...pal[bg].c) : null;
	if (nRects > max_rects) return { cell_px: g.cell, grid: [g.gw, g.gh], palette: colours.map(c => c.hex), counts: { colours: paint.length, rects: nRects },
		error: `not pixel art at this size: ${nRects} rectangles (limit ${max_rects}). Use a reference whose pixels are clean blocks, or shrink it to its real pixel size first.` };
	return {
		cell_px: g.cell, origin_px: g.origin, grid: [g.gw, g.gh], uniform_cells: g.uniform,
		palette: colours.map(c => c.hex), background: bgHex, skipped, paint_order: paint.map(c => c.hex), colours: paint,
		counts: { colours: paint.length, rects: nRects, cells: paint.reduce((s, c) => s + c.cells, 0) },
		summary: `Grid ${g.gw}x${g.gh} cells of ${g.cell} px (origin ${g.origin.join(',')}), ${colours.length} colours`
			+ `${bgHex ? `, background ${bgHex} skipped (make the document ${g.gw}x${g.gh} px with that background)` : ''}; paint ${nRects} rectangles in ${paint.length} colours, biggest first`
			+ `${g.uniform < 1 ? `; ${Math.round((1 - g.uniform) * 100)}% of cells were not one colour (noise or detail below the grid)` : ''}.`,
	};
}

// Change check between two pictures of the same window (RGBA, same size). Pixels in `canvas` are sampled every `step`
// px; a pixel counts as changed when a channel moved more than `tol`. Changes are allowed inside `allowed` rects (grown
// by `border`) and on the thin `bands` (selection edges: marching ants). `expect` {rects, color} asks that at least
// 90% of the expect rects' inner pixels (or cell centres, with expect.grid {x, y, cw, ch}) be within `colorTol` of the colour. All rects are [x, y, w, h] in picture px.
// `outline` [{box, side: 'before' | 'after', loose}]: the pointer's brush outline, there in one picture only. A change in
// its box passes when that picture's pixel is a 1-2 px near-white / near-black line, or (loose) when the pixel after is
// none of the `paint` colours; stray paint (a solid cell of a paint colour) next to the pointer still counts.
export function changeCheck({ before, after, canvas, allowed = [], bands = [], border = 3, step = 2, tol = 24, expect = null, colorTol = 40, maxOutside = 4, antsBox = null, outline = [], paint = [] }) {
	if (!before || !after || before.width !== after.width || before.height !== after.height) return { ok: false, reason: 'the window picture changed size: map_canvas again' };
	const W = after.width, [cx, cy, cw, ch] = clip(canvas ?? [0, 0, W, after.height], after);
	const grow = (r, b) => [r[0] - b, r[1] - b, r[2] + 2 * b, r[3] + 2 * b];
	const inR = (x, y, r) => x >= r[0] && y >= r[1] && x < r[0] + r[2] && y < r[1] + r[3];
	const ok = allowed.map(r => grow(r, border)), edge = bands.map(r => [grow(r, border), grow(r, -border)]);
	const A = after.data, B = before.data, paintCols = paint.map(parseHex); let outside = 0, x0 = 1e9, y0 = 1e9, x1 = -1, y1 = -1; const seen = new Map();
	for (let y = cy; y < cy + ch; y += step) for (let x = cx; x < cx + cw; x += step) {
		const o = (y * W + x) * 4;
		if (Math.abs(A[o] - B[o]) <= tol && Math.abs(A[o + 1] - B[o + 1]) <= tol && Math.abs(A[o + 2] - B[o + 2]) <= tol) continue;
		if (ok.some(r => inR(x, y, r)) || edge.some(([o2, i2]) => inR(x, y, o2) && !inR(x, y, i2))) continue;
		if (antsBox && inR(x, y, antsBox) && thinLine(A, W, after.height, x, y)) continue;   // marching ants on a merged selection outline (Knox, 2026-12-19)
		if (outline.some(q => inR(x, y, q.box) && (thinLine(q.side === 'before' ? B : A, W, after.height, x, y) || (q.loose && !paintCols.some(c => dist([A[o], A[o + 1], A[o + 2]], c) <= colorTol))))) continue;
		outside++; x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y);
		const k = hex(A[o] & 0xf0, A[o + 1] & 0xf0, A[o + 2] & 0xf0); seen.set(k, (seen.get(k) ?? 0) + 1);
	}
	const res = { ok: true, outside_changed: outside };
	if (outside > maxOutside) {
		const top = [...seen].sort((a, b) => b[1] - a[1])[0][0];
		Object.assign(res, { ok: false, outside_box: [x0, y0, x1 - x0 + 1, y1 - y0 + 1], outside_colour: top,
			reason: `${outside} sampled pixels changed outside the allowed region, in [${x0},${y0},${x1 - x0 + 1},${y1 - y0 + 1}] (now about ${top})` });
	}
	if (expect?.color && expect.rects?.length) {
		const want = parseHex(expect.color); let n = 0, hit = 0, masked = 0; const found = new Map();
		const mask = expect.mask ?? [];   // the brush outline around the pointer hides the paint under it (Knox, 2026-12-19)
		for (const r0 of expect.rects) {
			const r = clip(grow(r0, -Math.min(border, Math.floor((Math.min(r0[2], r0[3]) - 1) / 2))), after);
			// With a grid (map_canvas), only cell centres count: the editor's pixel-grid lines sit on cell edges.
			const g = expect.grid, xs = [], ys = [];
			if (g) { for (let x = g.x + g.cw / 2; x < r0[0] + r0[2]; x += g.cw) if (x >= r0[0]) xs.push(Math.floor(x)); for (let y = g.y + g.ch / 2; y < r0[1] + r0[3]; y += g.ch) if (y >= r0[1]) ys.push(Math.floor(y)); }
			else { for (let x = r[0]; x < r[0] + r[2]; x += step) xs.push(x); for (let y = r[1]; y < r[1] + r[3]; y += step) ys.push(y); }
			for (const y of ys) for (const x of xs) {
				if (x < 0 || y < 0 || x >= W || y >= after.height) continue;
				if (mask.some(m => inR(x, y, m))) { masked++; continue; }
				const o = (y * W + x) * 4, c = [A[o], A[o + 1], A[o + 2]]; n++;
				if (dist(c, want) <= colorTol) hit++; else { const k = hex(...c); found.set(k, (found.get(k) ?? 0) + 1); }
			}
		}
		res.colour_match = n ? +(hit / n).toFixed(3) : 0;
		if (!n && masked) res.colour_match = null;   // all under the pointer outline: the end-of-batch re-check (pointer elsewhere) checks it
		else if (!n || hit / n < 0.9) {
			const top = [...found].sort((a, b) => b[1] - a[1])[0]?.[0];
			res.ok = false; res.found_colour = top;
			res.reason = (res.reason ? res.reason + '; ' : '') + `only ${Math.round(res.colour_match * 100)}% of the expected region is ${expect.color}${top ? ` (mostly ${top})` : ''}`;
		}
	}
	return res;
}
function clip(r, img) {
	const x = Math.max(0, Math.round(r[0])), y = Math.max(0, Math.round(r[1]));
	return [x, y, Math.max(0, Math.min(img.width, Math.round(r[0] + r[2])) - x), Math.max(0, Math.min(img.height, Math.round(r[1] + r[3])) - y)];
}

// A 1-2 px line of near-white or near-black (selection ants): the pixel differs from its neighbours 2 px away on both
// sides across the line, so a filled black or white region is never mistaken for one.
function thinLine(A, W, H, x, y) {
	const o = (y * W + x) * 4, v = A[o] + A[o + 1] + A[o + 2];
	if (!(v >= 660 || v <= 120)) return false;
	const at = (xx, yy) => { if (xx < 0 || yy < 0 || xx >= W || yy >= H) return -1; const q = (yy * W + xx) * 4; return A[q] + A[q + 1] + A[q + 2]; };
	const far = w => w < 0 || Math.abs(w - v) > 90;
	return (far(at(x, y - 2)) && far(at(x, y + 2))) || (far(at(x - 2, y)) && far(at(x + 2, y)));
}
// How many sampled pixels differ between two pictures inside `canvas`, leaving out `bands` (for "has it settled").
export function diffCount(a, b, canvas, bands = [], border = 3, step = 4, tol = 24) {
	if (!a || !b || a.width !== b.width || a.height !== b.height) return Infinity;
	const r = changeCheck({ before: a, after: b, canvas, bands, border, step, tol, maxOutside: Infinity });
	return r.outside_changed;
}

// Every cell of `rects` (window px on the grid g {x, y, cw, ch}) must be `color` (within tol) at one of 5 points (its
// centre and 4 between centre and corners; points under `mask` are skipped). Stricter than changeCheck's 90%: one missing
// cell of a long pencil row counts. Returns the cells that are not, with their colour now and before (unchanged = never painted).
export function cellsCheck(before, after, g, rects, color, mask = [], tol = 40) {
	const want = parseHex(color), bad = []; let n = 0, masked = 0;
	const at = (img, x, y) => { const o = (y * img.width + x) * 4; return [img.data[o], img.data[o + 1], img.data[o + 2]]; };
	for (const r of rects) {
		const gx0 = Math.round((r[0] - g.x) / g.cw), gy0 = Math.round((r[1] - g.y) / g.ch), nw = Math.max(1, Math.round(r[2] / g.cw)), nh = Math.max(1, Math.round(r[3] / g.ch));
		for (let gy = gy0; gy < gy0 + nh; gy++) for (let gx = gx0; gx < gx0 + nw; gx++) {
			// The centre and 4 points between it and the corners: the pointer's outline or crosshair covers some, not all.
			const cx = g.x + (gx + 0.5) * g.cw, cy = g.y + (gy + 0.5) * g.ch, pts = [[0, 0], [-1, -1], [1, -1], [-1, 1], [1, 1]].map(([dx, dy]) => [Math.floor(cx + dx * g.cw / 4), Math.floor(cy + dy * g.ch / 4)])
				.filter(([x, y]) => x >= 0 && y >= 0 && x < after.width && y < after.height && !mask.some(m => x >= m[0] && y >= m[1] && x < m[0] + m[2] && y < m[1] + m[3]));
			if (!pts.length) { masked++; continue; }
			n++; if (pts.some(([x, y]) => dist(at(after, x, y), want) <= tol)) continue;
			const [x, y] = pts[0], c = at(after, x, y), b = before ? at(before, x, y) : null;
			bad.push({ cell: [gx, gy], now: hex(...c), ...(b ? { was: hex(...b), unchanged: dist(b, c) <= 24 } : {}) });
		}
	}
	return { n, masked, bad };
}

// Where the canvas area of `ref` is in `img` now: the offset (within maxShift px) with the fewest sampled pixels that
// differ by more than tol, when at most `maxBad` of them differ (the pointer outline may sit on it). null: not found.
// `skip`: rects left out (painted since `ref` was taken).
export function canvasShift(ref, img, canvas, { maxShift = 40, maxBad = 0.03, tol = 24, skip = [] } = {}) {
	const [cx, cy, cw, ch] = canvas.map(Math.round), step = Math.max(2, Math.round(Math.sqrt(cw * ch / 1500))), pts = [];
	for (let y = cy; y < cy + ch; y += step) for (let x = cx; x < cx + cw; x += step) if (x >= 0 && y >= 0 && x < ref.width && y < ref.height && !skip.some(r => x >= r[0] && y >= r[1] && x < r[0] + r[2] && y < r[1] + r[3])) pts.push([x, y]);
	if (!pts.length) return null;
	const diff = (dx, dy, cap) => {
		let bad = 0;
		for (const [x, y] of pts) {
			const X = x + dx, Y = y + dy; if (X < 0 || Y < 0 || X >= img.width || Y >= img.height) { if (++bad > cap) return bad; continue; }
			const o = (y * ref.width + x) * 4, q = (Y * img.width + X) * 4, A = ref.data, B = img.data;
			if (Math.abs(A[o] - B[q]) > tol || Math.abs(A[o + 1] - B[q + 1]) > tol || Math.abs(A[o + 2] - B[q + 2]) > tol) if (++bad > cap) return bad;
		}
		return bad;
	};
	const cap = Math.floor(maxBad * pts.length); let best = { dx: 0, dy: 0, bad: diff(0, 0, pts.length) };
	if (best.bad > cap) for (let r = 1; r <= maxShift && best.bad > cap; r++) for (let dy = -r; dy <= r; dy++) for (let dx = -r; dx <= r; dx++) {
		if (Math.max(Math.abs(dx), Math.abs(dy)) !== r) continue;   // rings outward: the smallest shift that fits wins
		const b = diff(dx, dy, best.bad); if (b < best.bad) best = { dx, dy, bad: b };
	}
	return best.bad <= cap ? { dx: best.dx, dy: best.dy, mismatch: +(best.bad / pts.length).toFixed(3) } : null;
}

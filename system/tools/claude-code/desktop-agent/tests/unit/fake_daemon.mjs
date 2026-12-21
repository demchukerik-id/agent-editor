// Test stand-in for `DesktopAgent.exe client`: a 300x200 "window" with a 16x12-cell canvas (10 px cells) at [50,40],
// rectangle select that snaps to cells, marching ants that change every picture, and a Fill OK button at [280,190].
// FAKE_BAD_FILL=n makes the n-th fill cover the whole canvas; FAKE_UNSTICK=n shows the n-th fill in a few pictures, then
// it vanishes (a fill that did not stick, Knox 2026-12-19). FAKE_LEASE_END=n ends the takeover at the n-th input (the
// user moved the mouse): that input answers takeover_ended, later ones no_takeover until takeover_start. A click at
// [280,10] is Edit > Undo (the last fill), [10,10] toggles add-selection mode, [10,190] deselects. FAKE_DELAY_MS delays
// every answer (the real daemon: about 75 ms a picture). A background click at [250,20] ("Open dialog") opens a fake
// "Save As" dialog 300 ms later (drawn at [215,25,80,50], in the element tree and the window title); a background click
// at [255,65] ("Save") closes it 300 ms later. FAKE_LOG=file appends every request (method and params, one JSON line).
// FAKE_STATUS=n:status answers the n-th real input (real_click/drag/type/key) with that status (paused, desktop_locked,
// changed...); FAKE_ERROR=n:message answers it with that error. FAKE_SCREEN=ox,oy,k: a whole-screen picture (no window_id)
// has that origin and screen px per picture px. FAKE_OUTLINE=1: after takeover_start, the next real input draws a dark
// brush outline in the canvas's bottom-right cell [200,150,10,10] (the editor's pointer preview). FAKE_MOUSE_OUTLINE=n:
// every picture shows an n x n dark ring at the real pointer (the last real click / drag end; FAKE_MOUSE_START=x,y after
// takeover_start), like Photopea's brush outline. FAKE_PENCIL=1: a drag or click inside the canvas paints the cells on
// its row from start to end with the colour (a pencil). FAKE_DRAG_MS=n: a real drag or click answers n ms later on top
// of FAKE_DELAY_MS (the glide). FAKE_BAD_STROKE=n:kind spoils the n-th pencil stroke: canvas (fills the whole canvas),
// colour (paints green), short (misses the last cell), stray (also paints the cell one row below its first cell).
// FAKE_TITLE=t: list_windows shows window 0x1 with that title. FAKE_TOAST=n:k: from the n-th real input a dark toast
// [60,40,100,14] (canvas top edge) covers the canvas in the next k pictures (k 0: until its X at [152,47] is clicked);
// strokes that start on it paint nothing. FAKE_NAV=n: the n-th real input hits an advert: the window shows another site
// and its title becomes "Zermatt - Matterhorn"; input does nothing until key alt+left or ctrl+w goes back
// (FAKE_NAV_SHIFT=dy: the page then comes back dy px lower). FAKE_TREE=lines (split on newlines): get_window_state
// answers with these element lines instead of the built-in tree, and act answers like the real one (steps, snapshot_id). FAKE_WINDOWS=json list: list_windows answers with these
// windows, filtered like the real one when app_name is given (app or title contains it). FAKE_READ_STATUS=status:
// get_window_state answers {status, reason} (a refused read). Never touches the real mouse or keyboard.
import { writeFileSync, mkdirSync, appendFileSync } from 'node:fs';
import { dirname } from 'node:path';
import { createInterface } from 'node:readline';
import { encodePNG } from './png_encode.mjs';
const W = 300, H = 200, C = [50, 40, 160, 120], CELL = 10, bad = Number(process.env.FAKE_BAD_FILL ?? 0), unstick = Number(process.env.FAKE_UNSTICK ?? 0), leaseEnd = Number(process.env.FAKE_LEASE_END ?? 0), delay = Number(process.env.FAKE_DELAY_MS ?? 0);
let inputs = 0, leaseOn = true, add = false; const hist = [];
const LOG = process.env.FAKE_LOG, at = v => { const m = String(v ?? '').match(/^(\d+):(.*)$/s); return m ? [Number(m[1]), m[2]] : [0, '']; };
const [statusAt, statusVal] = at(process.env.FAKE_STATUS), [errorAt, errorVal] = at(process.env.FAKE_ERROR);
const MO = Number(process.env.FAKE_MOUSE_OUTLINE ?? 0), MSTART = process.env.FAKE_MOUSE_START?.split(',').map(Number) ?? null; let mouse = null;
const PENCIL = process.env.FAKE_PENCIL === '1', inC = q => q[0] >= C[0] && q[1] >= C[1] && q[0] < C[0] + C[2] && q[1] < C[1] + C[3];
const pencil = (a, b) => {
	// FAKE_PENCIL_LAG=1: like Photopea, the last half cell of a stroke is not drawn (the end of the line is lost).
	const lag = process.env.FAKE_PENCIL_LAG === '1' && a !== b ? CELL * 0.45 : 0;
	const gy = Math.floor((a[1] - C[1]) / CELL), x0 = Math.floor((Math.min(a[0], b[0]) - C[0]) / CELL), x1 = Math.floor((Math.max(a[0], b[0]) - lag - C[0]) / CELL), kind = ++strokes === badAt ? badKind : '';
	if (kind === 'canvas') return fill(C);
	const keep = fg; if (kind === 'colour') fg = [20, 200, 20];
	for (let gx = x0; gx <= (kind === 'short' ? x1 - 1 : x1); gx++) fill([C[0] + gx * CELL, C[1] + gy * CELL, CELL, CELL]);
	if (kind === 'stray' && gy + 1 < C[3] / CELL) fill([C[0] + x0 * CELL, C[1] + (gy + 1) * CELL, CELL, CELL]);
	fg = keep;
};
const DRAG_MS = Number(process.env.FAKE_DRAG_MS ?? 0), [badAt, badKind] = at(process.env.FAKE_BAD_STROKE); let strokes = 0;
let title = process.env.FAKE_TITLE ?? '', toast = null, toastLeft = 0, nav = false; const [toastAt, toastK] = at(process.env.FAKE_TOAST), T = [60, 40, 100, 14], X = [148, 43, 8, 8];
const NAV = Number(process.env.FAKE_NAV ?? 0), NAV_SHIFT = Number(process.env.FAKE_NAV_SHIFT ?? 0), TITLE0 = title;
const inR = (q, r) => q && q[0] >= r[0] && q[1] >= r[1] && q[0] < r[0] + r[2] && q[1] < r[1] + r[3];
let outline = false; const OUTLINE = process.env.FAKE_OUTLINE === '1';
const SCREEN = process.env.FAKE_SCREEN ? process.env.FAKE_SCREEN.split(',').map(Number) : null; let realInputs = 0;
let undo = null, shotsLeft = 0, dialog = null;   // dialog: the pixels under the open dialog
const img = new Uint8Array(W * H * 4); let sel = [], fg = [0, 0, 0], fills = 0, phase = 0;
const put = (x, y, c) => img.set([...c, 255], (y * W + x) * 4);
for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) put(x, y, x >= C[0] && x < C[0] + C[2] && y >= C[1] && y < C[1] + C[3] ? [120, 180, 230] : [60, 60, 60]);
const fill = r => { for (let y = r[1]; y < r[1] + r[3]; y++) for (let x = r[0]; x < r[0] + r[2]; x++) put(x, y, fg); };
const snap = (v, o) => o + Math.round((v - o) / CELL) * CELL;
const unwin = p => /^[A-Z]:\\/.test(p) ? `/mnt/${p[0].toLowerCase()}/${p.slice(3).replaceAll('\\', '/')}` : p.replaceAll('\\', '/');
function shot(path, wid) {
	if (undo && shotsLeft-- <= 0) { img.set(undo); undo = null; }
	const out = new Uint8Array(img); phase ^= 1;
	if (nav) { for (let i = 0; i < W * H; i++) out.set([245, 240, 225, 255], i * 4); for (let y = 30; y < 120; y++) for (let x = 20; x < 280; x++) out.set([(x * 7) & 255, 120, (y * 5) & 255, 255], (y * W + x) * 4); }
	else if (toast && (toastK === '0' || toastLeft-- > 0)) { for (let y = T[1]; y < T[1] + T[3]; y++) for (let x = T[0]; x < T[0] + T[2]; x++) out.set(inR([x, y], X) ? [240, 240, 240, 255] : [40, 40, 40, 255], (y * W + x) * 4); }
	else toast = null;
	if (MO && mouse) { const h = MO >> 1, [mx, my] = mouse.map(Math.round); for (let d = -h; d <= h; d++) for (const [px, py] of [[mx + d, my - h], [mx + d, my + h], [mx - h, my + d], [mx + h, my + d]]) if (px >= 0 && py >= 0 && px < W && py < H) out.set([10, 10, 10, 255], (py * W + px) * 4); }
	for (const [x, y, w, h] of sel) { const dot = (px, py) => { if ((px + py + phase) % 2) out.set([0, 0, 0, 255], (py * W + px) * 4); };
		for (let px = x; px < x + w; px++) { dot(px, y); dot(px, y + h - 1); } for (let py = y; py < y + h; py++) { dot(x, py); dot(x + w - 1, py); } }
	const f = unwin(path); mkdirSync(dirname(f), { recursive: true }); writeFileSync(f, encodePNG(W, H, out));
	return SCREEN && !wid ? { picture: path, origin: [SCREEN[0], SCREEN[1]], size: [W, H], screen_per_picture_px: SCREEN[2] } : { picture: path, origin: [0, 0], size: [W, H], screen_per_picture_px: 1 };
}
const done = { status: 'done', method: 'fake' };
const D = [215, 25, 80, 50];
function setDialog(open) {
	if (open === !!dialog) return;
	if (open) { dialog = new Uint8Array(img); for (let y = D[1]; y < D[1] + D[3]; y++) for (let x = D[0]; x < D[0] + D[2]; x++) put(x, y, y < D[1] + 10 ? [0, 90, 180] : [240, 240, 240]); }
	else { for (let y = D[1]; y < D[1] + D[3]; y++) for (let x = D[0]; x < D[0] + D[2]; x++) { const o = (y * W + x) * 4; img.set(dialog.subarray(o, o + 4), o); } dialog = null; }
}
const TREE = process.env.FAKE_TREE ? process.env.FAKE_TREE.split('\n') : null, WINDOWS = process.env.FAKE_WINDOWS ? JSON.parse(process.env.FAKE_WINDOWS) : null, READ_STATUS = process.env.FAKE_READ_STATUS;
const tree = () => TREE ?? ['[1] Window "Fake App"', '[2] Button "Open dialog" {invoke} @250,20,20,10',
	...(dialog ? ['[3] Window "Save As" @215,25,80,50', '[4] Edit "File name" value="picture.png" @220,40,70,10', '[5] Button "Save" {invoke} @255,65,30,8'] : [])];
const INPUT = new Set(['real_click', 'real_drag', 'real_type', 'real_key']);
createInterface({ input: process.stdin }).on('line', line => {
	const { id, method, params: p = {} } = JSON.parse(line); let result, error;
	if (LOG) appendFileSync(LOG, JSON.stringify({ method, params: p }) + '\n');
	if ((method === 'real_click' || method === 'real_drag') && p.coordinate) mouse = p.coordinate;
	if (INPUT.has(method) && outline) { outline = false; for (let y = 150; y < 160; y++) for (let x = 200; x < 210; x++) put(x, y, [20, 20, 20]); }
	if (INPUT.has(method)) { realInputs++; if (realInputs === statusAt) result = { status: statusVal, reason: `fake ${statusVal}` }; if (realInputs === errorAt) error = errorVal; }
	if (INPUT.has(method) && leaseEnd) { inputs++; if (!leaseOn) error = 'no_takeover: the lease ended (user_input); call takeover_start again'; else if (inputs === leaseEnd) { leaseOn = false; result = { status: 'takeover_ended', ended_by: 'user_input' }; } }
	if (INPUT.has(method) && realInputs === toastAt) { toast = true; toastLeft = Number(toastK); }
	if (INPUT.has(method) && realInputs === NAV) { nav = true; title = 'Zermatt - Matterhorn'; result = done; }
	if (result || error) {}
	else if (nav && method === 'real_key' && /alt\+left|ctrl\+w/i.test(p.key)) { nav = false; title = TITLE0; if (NAV_SHIFT) { const old = new Uint8Array(img); for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const sy = y - NAV_SHIFT; img.set(sy >= 0 && sy < H ? old.subarray((sy * W + x) * 4, (sy * W + x) * 4 + 4) : [60, 60, 60, 255], (y * W + x) * 4); } C[1] += NAV_SHIFT; } result = done; }
	else if (nav && INPUT.has(method)) result = done;   // input lands on the other site
	else if (toast && method === 'real_click' && inR(p.coordinate, X)) { toast = null; result = done; }
	else if (toast && (method === 'real_drag' || method === 'real_click') && inR(p.start_coordinate ?? p.coordinate, T)) result = done;   // the toast takes the stroke
	else if (method === 'list_windows' && WINDOWS) { const q = p.app_name ? String(p.app_name).toLowerCase() : null; result = { windows: WINDOWS.filter(w => !q || String(w.app ?? '').toLowerCase().includes(q) || String(w.window_title ?? '').toLowerCase().includes(q)) }; }
	else if (method === 'act' && TREE) result = { status: 'done', steps: (p.actions ?? []).map((x, i) => ({ step: i, ok: true, method: 'fake' })), snapshot_id: p.snapshot_id, tree_diff: '', focus_changed: false };
	else if (method === 'get_window_state' && READ_STATUS) result = { status: READ_STATUS, reason: `fake ${READ_STATUS}` };
	else if (method === 'list_windows') result = { windows: title ? [{ window_id: '0x1', window_title: title, app: 'chrome', foreground: true, minimized: false, policy: 'allowed' }] : [] };
	else if (method === 'get_window_state') { const e = tree(); result = { snapshot_id: `s${Date.now()}`, app: 'fake', window_title: dialog ? 'Fake App - Save As' : 'Fake App', element_count: e.length, elements: e.join('\n') }; }
	else if (method === 'click') { const [x, y] = p.coordinate; if (Math.abs(x - 250) < 10 && Math.abs(y - 20) < 6) setTimeout(() => setDialog(true), 300); else if (dialog && Math.abs(x - 255) < 15 && Math.abs(y - 65) < 5) setTimeout(() => setDialog(false), 300); result = done; }
	else if (method === 'screenshot' || method === 'capture') result = shot(p.path, p.window_id);
	else if (method === 'takeover_start') { leaseOn = true; outline = OUTLINE; mouse = MSTART; result = { status: 'takeover' }; }
	else if (method === 'takeover_end' || method === 'real_key') result = done;
	else if (method === 'real_type') { const m = String(p.text).match(/#?([0-9a-f]{6})/i); if (m) { const n = parseInt(m[1], 16); fg = [n >> 16, (n >> 8) & 255, n & 255]; } result = done; }
	else if (PENCIL && (method === 'real_drag' || method === 'real_click') && inC(p.coordinate)) { pencil(p.start_coordinate ?? p.coordinate, p.coordinate); result = done; }
	else if (method === 'real_drag') { const [a, b] = [p.start_coordinate, p.coordinate]; const x0 = snap(Math.min(a[0], b[0]), C[0]), y0 = snap(Math.min(a[1], b[1]), C[1]), x1 = snap(Math.max(a[0], b[0]), C[0]), y1 = snap(Math.max(a[1], b[1]), C[1]); sel = [...(add ? sel : []), [x0, y0, x1 - x0, y1 - y0]]; result = done; }
	else if (method === 'real_click') {
		const [x, y] = p.coordinate;
		if (x > 270 && y > 180) { fills++; hist.push(new Uint8Array(img)); if (fills === unstick) { undo = new Uint8Array(img); shotsLeft = 2; } if (fills === bad) fill(C); else if (sel.length) sel.forEach(fill); else fill(C); }
		else if (x > 270 && y < 20 && hist.length) img.set(hist.pop());
		else if (x < 20 && y < 20) add = !add;
		else if (x < 20 && y > 180) sel = [];
		result = done;
	}
	else result = done;
	const reply = () => process.stdout.write(JSON.stringify(error ? { id, error } : { id, result }) + '\n');
	const wait = delay + (DRAG_MS && (method === 'real_drag' || method === 'real_click') ? DRAG_MS : 0);
	wait ? setTimeout(reply, wait) : reply();
});

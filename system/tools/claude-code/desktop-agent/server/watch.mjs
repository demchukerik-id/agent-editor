// Watching a delegated desktop task, no dependencies. The supervisor agent sees what the worker sees: a low-rate,
// change-only recording read as one contact sheet, pause/resume of the worker, and a side-by-side layout check that
// fails loudly (Knox, 2026-12-19: the browser floated over the reference and nobody saw it). index.mjs injects the
// server's own shot(), call() and list_windows, so this file never talks to the daemon itself.
import { decodePNG } from './pixels.mjs';
import { encodePNG } from './png_encode.mjs';

// ---------- change detection and downscaling (pure) ----------

// Compare two decoded pictures on a sample grid (every `step` px) grouped in `block` px blocks. A block changed when one
// sample in it differs by more than `tol` on any channel. A change that touches at most `ignore_blocks` blocks is
// cursor-sized (the drawn cursor, a caret, a tooltip edge) and not meaningful. A different size is a full change.
export function frameDiff(a, b, { step = 4, block = 24, tol = 32, ignore_blocks = 6 } = {}) {
	if (!a || !b || a.width !== b.width || a.height !== b.height) return { changed_blocks: Infinity, total_blocks: 0, pct: 100, bbox: null, meaningful: true };
	const W = a.width, H = a.height, A = a.data, B = b.data, bx = Math.ceil(W / block), by = Math.ceil(H / block);
	let n = 0, x0 = W, y0 = H, x1 = -1, y1 = -1;
	for (let j = 0; j < by; j++) for (let i = 0; i < bx; i++) {
		const ye = Math.min(H, (j + 1) * block), xe = Math.min(W, (i + 1) * block); let hit = false;
		for (let y = j * block + (step >> 1); y < ye && !hit; y += step) for (let x = i * block + (step >> 1), o = (y * W + x) * 4; x < xe; x += step, o += step * 4)
			if (Math.abs(A[o] - B[o]) > tol || Math.abs(A[o + 1] - B[o + 1]) > tol || Math.abs(A[o + 2] - B[o + 2]) > tol) { hit = true; break; }
		if (hit) { n++; x0 = Math.min(x0, i * block); y0 = Math.min(y0, j * block); x1 = Math.max(x1, xe); y1 = Math.max(y1, ye); }
	}
	const total = bx * by;
	return { changed_blocks: n, total_blocks: total, pct: Math.round(1000 * n / total) / 10, bbox: n ? [x0, y0, x1 - x0, y1 - y0] : null, meaningful: n > ignore_blocks };
}

// Box-filter downscale of an RGBA picture by `scale` (0 < scale <= 1): each output pixel is the mean of its source box.
export function downscale(img, scale) {
	const W = img.width, H = img.height, w = Math.max(1, Math.round(W * scale)), h = Math.max(1, Math.round(H * scale)), src = img.data;
	const xs = Int32Array.from({ length: w + 1 }, (_, i) => Math.min(W, Math.round(i * W / w))), ys = Int32Array.from({ length: h + 1 }, (_, i) => Math.min(H, Math.round(i * H / h)));
	const out = new Uint8Array(w * h * 4), acc = new Uint32Array(w * 3);
	for (let j = 0; j < h; j++) {
		acc.fill(0);
		for (let y = ys[j]; y < ys[j + 1]; y++) for (let i = 0, r = y * W * 4; i < w; i++) {
			let s0 = 0, s1 = 0, s2 = 0;
			for (let x = xs[i], o = r + x * 4; x < xs[i + 1]; x++, o += 4) { s0 += src[o]; s1 += src[o + 1]; s2 += src[o + 2]; }
			acc[i * 3] += s0; acc[i * 3 + 1] += s1; acc[i * 3 + 2] += s2;
		}
		const rows = Math.max(1, ys[j + 1] - ys[j]);
		for (let i = 0; i < w; i++) {
			const n = rows * Math.max(1, xs[i + 1] - xs[i]), o = (j * w + i) * 4;
			out[o] = acc[i * 3] / n; out[o + 1] = acc[i * 3 + 1] / n; out[o + 2] = acc[i * 3 + 2] / n; out[o + 3] = 255;
		}
	}
	return { width: w, height: h, data: out };
}

// ---------- contact sheet ----------

// 3x5 glyphs for the burned-in labels ("20:41:05 +34%"), one bit string per row.
const FONT = { 0: '111101101101111', 1: '010110010010111', 2: '111001111100111', 3: '111001111001111', 4: '101101111001001', 5: '111100111001111',
	6: '111100111101111', 7: '111001010010010', 8: '111101111101111', 9: '111101111001111', ':': '000010000010000', '+': '000010111010000',
	'%': '101001010100101', '.': '000000000000010', '#': '101111101111101', ' ': '000000000000000', '-': '000000111000000' };
const GS = 2, LABEL_H = 5 * GS + 4, GAP = 4;
function drawText(img, x, y, s, rgb = [255, 255, 255]) {
	for (const ch of s) {
		const g = FONT[ch] ?? FONT[' '];
		for (let r = 0; r < 5; r++) for (let c = 0; c < 3; c++) if (g[r * 3 + c] === '1')
			for (let dy = 0; dy < GS; dy++) for (let dx = 0; dx < GS; dx++) {
				const px = x + c * GS + dx, py = y + r * GS + dy; if (px < img.width && py < img.height) img.data.set(rgb, (py * img.width + px) * 4);
			}
		x += 4 * GS;
	}
}
export const clock = t => new Date(t).toTimeString().slice(0, 8);
// Frames ({ img, label }) in a grid, oldest first, newest last (bottom right), each with its label on a dark band above it.
export function contactSheet(frames) {
	const n = frames.length, cols = n <= 1 ? 1 : n <= 4 ? 2 : n <= 9 ? 3 : 4, rows = Math.ceil(n / cols);
	const fw = Math.max(...frames.map(f => f.img.width)), fh = Math.max(...frames.map(f => f.img.height));
	const W = cols * fw + (cols + 1) * GAP, H = rows * (fh + LABEL_H) + (rows + 1) * GAP, data = new Uint8Array(W * H * 4);
	for (let o = 0; o < data.length; o += 4) { data[o] = data[o + 1] = data[o + 2] = 40; data[o + 3] = 255; }
	const sheet = { width: W, height: H, data };
	frames.forEach((f, k) => {
		const x0 = GAP + (k % cols) * (fw + GAP), y0 = GAP + Math.floor(k / cols) * (fh + LABEL_H + GAP);
		drawText(sheet, x0 + 2, y0 + 2, f.label, k === n - 1 ? [255, 210, 80] : [235, 235, 235]);   // newest label in amber
		const im = f.img;
		for (let y = 0; y < im.height; y++) data.set(im.data.subarray(y * im.width * 4, (y + 1) * im.width * 4), ((y0 + LABEL_H + y) * W + x0) * 4);
	});
	return { width: W, height: H, png: encodePNG(W, H, data, 3, 4) };
}

// ---------- the watcher ----------

// createWatcher({ shot, call, decodePNG?, release?, now?, idle_ms? }):
//   shot()      -> the server's shot(): { r, png, data: PNG Buffer, hash } (whole screen when called without a window)
//   call(m, p)  -> the server's daemon call, for pause_agent / resume_agent
//   release(s)  -> optional: drop a picture file once it is decoded (the watcher keeps only its own small copies)
//   idle_ms     -> the loop stops by itself this long after the last read (default 30 min)
export function createWatcher({ shot, call, decodePNG: decode = decodePNG, release, now = Date.now, idle_ms = 30 * 60e3 } = {}) {
	let timer = null, running = false, busy = false, opts = null, base = null, baseHash = null, seq = 0, lastReadSeq = 0, lastReadAt = 0, startedAt = 0, stopped_reason = null;
	let frames = [], st = { shots: 0, same: 0, small: 0, kept: 0, errors: 0, ms_sum: 0, ms_max: 0, last_error: null };
	const schedule = ms => { if (timer) clearTimeout(timer); timer = null; if (running) { timer = setTimeout(tick, ms); timer.unref?.(); } };

	async function tick() {
		timer = null; if (!running || busy) return;
		if (now() - lastReadAt > (opts.idle_ms ?? idle_ms)) { { const ms = opts.idle_ms ?? idle_ms; stop(`auto-stopped: ${ms >= 60e3 ? Math.round(ms / 60e3) + ' min' : Math.round(ms / 1000) + ' s'} without watch_read`); }; return; }
		busy = true; const t0 = now();
		try { await grab(t0); } catch (e) { st.errors++; st.last_error = `${clock(t0)} ${String(e?.message ?? e).slice(0, 160)}`; }
		busy = false;
		schedule(Math.max(0, opts.every_s * 1000 - (now() - t0)));   // at most one screenshot per every_s
	}
	async function grab(t) {
		const s = await shot(); st.shots++;
		if (!s?.data) { st.last_error = `${clock(t)} no picture: ${JSON.stringify(s?.r ?? s).slice(0, 120)}`; return; }
		try {
			if (baseHash && s.hash && s.hash === baseHash) { st.same++; return; }   // byte-identical: no decode needed
			const c0 = Date.now(), img = decode(s.data), d = frameDiff(base, img, opts);
			const ms = Date.now() - c0; st.ms_sum += ms; st.ms_max = Math.max(st.ms_max, ms);
			if (base && !d.meaningful) { st.small++; return; }   // cursor-sized: compare the next one with the same base,
			base = img; baseHash = s.hash ?? null; st.kept++;    // so slow small changes still add up to a kept frame
			frames.push({ seq: ++seq, t, first: seq === 1, pct: Number.isFinite(d.changed_blocks) ? d.pct : 100, bbox: d.bbox, img: downscale(img, opts.scale), screen: s.r?.size ?? null });
			if (frames.length > opts.keep) frames.shift();
		} finally { if (release) try { release(s); } catch {} }
	}

	function start({ every_s = 2.5, scale = 0.3, keep = 24, ...rest } = {}) {
		every_s = Math.min(60, Math.max(0.01, Number(every_s) || 2.5)); scale = Math.min(1, Math.max(0.05, Number(scale) || 0.3)); keep = Math.min(48, Math.max(1, Math.round(Number(keep) || 12)));
		opts = { ...rest, every_s, scale, keep };
		if (!running) { running = true; startedAt = now(); lastReadAt = startedAt; stopped_reason = null; frames = []; base = baseHash = null; seq = lastReadSeq = 0; st = { shots: 0, same: 0, small: 0, kept: 0, errors: 0, ms_sum: 0, ms_max: 0, last_error: null }; schedule(0); }
		else lastReadAt = now();
		return status();
	}
	function stop(reason = 'stopped by watch_stop') {
		if (timer) clearTimeout(timer); timer = null;
		if (running) { running = false; stopped_reason = reason; base = null; }   // the full-size base goes; the small frames stay readable
		return status();
	}
	function status() {
		const decoded = st.kept + st.small;
		return { running, every_s: opts?.every_s ?? null, scale: opts?.scale ?? null, keep: opts?.keep ?? null, frames_held: frames.length, unread: frames.filter(f => f.seq > lastReadSeq).length,
			shots: st.shots, kept: st.kept, unchanged: st.same, cursor_sized: st.small, errors: st.errors, last_error: st.last_error,
			ms_per_frame: decoded ? { avg: Math.round(st.ms_sum / decoded), max: st.ms_max } : null, started: startedAt ? clock(startedAt) : null, stopped_reason };
	}
	// read({ since }): one contact sheet of the frames kept since the last read (or since `since`: epoch ms, ISO time or
	// HH:MM:SS today), newest last, and a text list; then "since" moves to now.
	function read({ since } = {}) {
		let from = null;
		if (since != null && since !== '') {
			if (typeof since === 'number') from = since;
			else if (/^\d{1,2}:\d{2}(:\d{2})?$/.test(String(since))) { const d = new Date(now()); const [h, m, s = 0] = String(since).split(':').map(Number); d.setHours(h, m, s, 0); from = d.getTime(); }
			else { from = Date.parse(since); if (Number.isNaN(from)) throw new Error(`since "${since}" is not a time (epoch ms, ISO, or HH:MM:SS)`); }
		}
		const pick = frames.filter(f => from != null ? f.t > from : f.seq > lastReadSeq);
		const dropped = from == null ? Math.max(0, seq - lastReadSeq - pick.length) : 0;
		const prevRead = lastReadAt; lastReadSeq = seq; lastReadAt = now();
		const lines = pick.map((f, k) => `${k + 1}. ${clock(f.t)} ${f.first ? 'first frame' : `${f.pct}% of the screen changed` + (f.bbox ? ` around [${f.bbox.map(v => Math.round(v)).join(',')}] picture px` : '')}`);
		const head = pick.length ? `watch: ${pick.length} frame${pick.length > 1 ? 's' : ''} since ${clock(from ?? prevRead)}, newest last (bottom right, amber label)` : `watch: no meaningful change since ${clock(from ?? prevRead)}`;
		const tail = [dropped ? `${dropped} older frame(s) dropped (keep=${opts?.keep}): read more often or raise keep.` : '',
			running ? `Watching every ${opts.every_s} s at scale ${opts.scale}; stops by itself after ${Math.round((opts.idle_ms ?? idle_ms) / 60e3)} min without watch_read.` : `Not watching (${stopped_reason ?? 'never started'}).`,
			st.last_error ? `Last error: ${st.last_error}` : ''].filter(Boolean);
		const out = { frames: pick.map(f => ({ time: clock(f.t), t: f.t, changed_pct: f.first ? null : f.pct, bbox: f.bbox })), dropped, status: status(), image: null, width: 0, height: 0 };
		if (pick.length) { const sh = contactSheet(pick.map(f => ({ img: f.img, label: `${clock(f.t)}${f.first ? '' : ` +${f.pct}%`}` }))); out.image = sh.png; out.width = sh.width; out.height = sh.height; }
		out.text = [head, ...lines, ...tail].join('\n');
		return out;
	}
	return { start, stop, read, status, tick: () => (running ? tick() : Promise.resolve()), pause_worker: agent => pauseWorker(call, agent), resume_worker: agent => resumeWorker(call, agent) };
}

// The daemon already pauses a worker: its acting calls answer status 'paused' and its takeover lease ends.
const need = (call, agent) => { if (typeof call !== 'function') throw new Error('call() was not injected'); if (!agent || typeof agent !== 'string') throw new Error('agent (the worker\'s name) is required'); };
export async function pauseWorker(call, agent) { need(call, agent); return call('pause_agent', { agent }); }
export async function resumeWorker(call, agent) { need(call, agent); return call('resume_agent', { agent }); }

// ---------- side-by-side layout ----------

const ZOOM = 'Reminder: the browser page zoom must be 100% (a "50%" zoom bubble made the page tiny before). This check cannot press keys: if the page looks small, reset it with Ctrl+0 inside a takeover.';
const isBrowser = w => /chrome/i.test(String(w.app ?? '')) && /\s-\sTern$/.test(String(w.window_title ?? w.title ?? ''));
const rectOf = w => Array.isArray(w.rect) ? w.rect.map(Number) : w.rect && typeof w.rect === 'object' ? [w.rect.x, w.rect.y, w.rect.w ?? w.rect.width, w.rect.h ?? w.rect.height].map(Number) : null;

// Pure check: does the browser lie in the right half of the screen? screen = { origin: [x, y], size: [w, h] } in screen px.
export function checkSideBySide(windows, screen, { tolerance_px = 20 } = {}) {
	const problems = [], warnings = [], list = (Array.isArray(windows) ? windows : windows?.windows ?? []).filter(w => w && !w.minimized);
	const cands = list.filter(isBrowser).filter(w => rectOf(w));
	if (!screen?.size) {   // fall back to the bounding box of the largest window (the maximized editor)
		const big = list.map(rectOf).filter(Boolean).sort((a, b) => b[2] * b[3] - a[2] * a[3])[0];
		if (big) { screen = { origin: [big[0], big[1]], size: [big[2], big[3]], guessed: true }; warnings.push('screen size unknown: used the largest window as the screen'); }
	}
	if (!cands.length) { problems.push(`NO BROWSER WINDOW: list_windows has no window of app chrome with a title ending " - Tern" (open it with editor-browser --right).`); return { ok: false, browser_rect: null, screen, problems, warnings }; }
	const b = cands.find(w => w.foreground) ?? cands.sort((p, q) => rectOf(q)[2] * rectOf(q)[3] - rectOf(p)[2] * rectOf(p)[3])[0], r = rectOf(b);
	if (cands.length > 1) warnings.push(`${cands.length} Tern windows: checked "${b.window_title ?? b.title}"`);
	if (!screen?.size) { problems.push('cannot tell where the screen halves are (no screen size and no windows)'); return { ok: false, browser_rect: r, screen, problems, warnings }; }
	const [ox, oy] = screen.origin ?? [0, 0], [sw, sh] = screen.size, mid = ox + sw / 2, into = Math.round(mid - r[0]);
	if (into > tolerance_px) problems.push(`LAYOUT WRONG: the browser window [${r.join(', ')}] reaches ${into} px into the LEFT half (screen ${sw}x${sh}, middle at x ${Math.round(mid)}; allowed ${tolerance_px} px), so it covers the reference. Place it again with editor-browser --right, then re-check.`);
	if (r[0] + r[2] > ox + sw + tolerance_px) problems.push(`LAYOUT WRONG: the browser window [${r.join(', ')}] runs ${Math.round(r[0] + r[2] - ox - sw)} px past the right edge of the screen.`);
	if (r[1] + r[3] < oy + 10 || r[1] > oy + sh - 10) problems.push(`LAYOUT WRONG: the browser window [${r.join(', ')}] is off the screen vertically.`);
	const fillShare = Math.round(100 * Math.max(0, Math.min(r[0] + r[2], ox + sw) - Math.max(r[0], mid)) * Math.max(0, Math.min(r[1] + r[3], oy + sh) - Math.max(r[1], oy)) / ((sw / 2) * sh));
	if (!problems.length && fillShare < 60) warnings.push(`the browser fills only ${fillShare}% of the right half: the canvas will be small`);
	return { ok: problems.length === 0, browser_rect: r, browser_title: b.window_title ?? b.title, right_half_filled_pct: fillShare, screen, problems, warnings };
}

// layoutSideBySide({ run, listWindows, shot, sleep? }, { reference_path, timeout_ms = 4000, tolerance_px = 20 })
//   run(cmd, args)  -> runs a WSL command on PATH (e.g. promisified execFile); rejects on failure
//   listWindows()   -> the daemon's list_windows result ({ windows } or an array)
//   shot()          -> the server's shot() of the whole screen: { r: { size, origin, screen_per_picture_px }, png, data }
// Places the reference on the left and the browser on the right, waits up to timeout_ms for the browser to land in the
// right half, and returns { ok, browser_rect, problems, warnings, picture (the shot() result, for picture()), text }.
export async function layoutSideBySide({ run, listWindows, shot, sleep = ms => new Promise(r => setTimeout(r, ms)) } = {}, { reference_path, timeout_ms = 4000, tolerance_px = 20 } = {}) {
	if (!reference_path) throw new Error('reference_path is required (the reference picture to show on the left half)');
	const problems = [];
	for (const [cmd, args] of [['editor-open', ['--left', reference_path]], ['editor-browser', ['--right']]])
		try { await run(cmd, args); } catch (e) { problems.push(`${cmd} ${args.join(' ')} failed: ${String(e?.stderr || e?.message || e).trim().slice(0, 200)}`); }
	let s0 = null; try { s0 = await shot(); } catch {}
	const k = Number(s0?.r?.screen_per_picture_px) || 1;   // the picture is scaled down: its size times k is the screen in screen px (window rects are screen px)
	const screen = s0?.r?.size ? { origin: s0.r.origin ?? [0, 0], size: s0.r.size.map(v => Math.round(v * k)) } : null;
	const t0 = Date.now(); let res;
	for (;;) {   // the window moves with an animation: poll until it is in place or the time is up
		let ws = []; try { ws = await listWindows(); } catch (e) { res = { ok: false, browser_rect: null, screen, problems: [`list_windows failed: ${e?.message ?? e}`], warnings: [] }; break; }
		res = checkSideBySide(ws, screen, { tolerance_px });
		if (res.ok || Date.now() - t0 >= timeout_ms) break;
		await sleep(300);
	}
	let picture = null; try { picture = await shot(); } catch {}
	res.problems = [...problems, ...res.problems]; res.ok = res.problems.length === 0;
	const note = 'The reference side was not verified separately: its file window lives inside the Agent Editor window, not as a top-level window. Check in the picture that the reference is fully visible on the left.';
	res.text = (res.ok ? `LAYOUT OK: the browser window [${res.browser_rect.join(', ')}] is on the right half (fills ${res.right_half_filled_pct}% of it).`
		: `LAYOUT WRONG - DO NOT START THE TASK.\n- ${res.problems.join('\n- ')}`) + (res.warnings.length ? `\nWarnings: ${res.warnings.join('; ')}.` : '') + `\n${note}\n${ZOOM}`;
	return { ...res, picture };
}

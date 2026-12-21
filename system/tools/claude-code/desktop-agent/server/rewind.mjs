// Rewind: reads the always-on light screen ring that Agent Editor's recorder keeps (short closed mp4 segments of the last
// minutes plus index.json: {segments: [{file, start, end (epoch ms), width, height, fps}]}) and turns a time range, or a
// list of moments, into one labelled contact sheet. It only reads the ring; the recorder writes and trims it.
import { execFile } from 'node:child_process';
import { existsSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { frameDiff, contactSheet, clock } from './watch.mjs';

const FFMPEG = process.env.DESKTOP_AGENT_FFMPEG || 'ffmpeg', MAX_CANDIDATES = 120;

// The time on the Windows clock, which the recorder stamps segments with. WSL's own clock can swing by more than a second
// within half a minute (measured 2026-12-20), so every moment that is compared with the ring is taken here: a file
// written in `dir` (on the Windows disk) gets its time from Windows. Costs about 3 ms.
export function winNow(dir) {
	try { const f = `${dir}/.clock`; writeFileSync(f, String(process.pid)); return Math.round(statSync(f).mtimeMs); } catch { return Date.now(); }
}

// The closed segments, oldest first.
export function readRing(dir) {
	let j; try { j = JSON.parse(readFileSync(`${dir}/index.json`, 'utf8')); } catch { return []; }
	return (j.segments ?? []).map(s => ({ ...s, path: `${dir}/${String(s.file).split(/[\\/]/).pop()}` }))
		.filter(s => s.end > s.start && existsSync(s.path)).sort((a, b) => a.start - b.start);
}

// Raw RGBA frames of one segment from `from` to `to` (epoch ms), `rate` per second, `width` px wide.
function decode(seg, from, to, rate, width) {
	const w = Math.min(width, seg.width) & ~1, h = Math.round(seg.height * w / seg.width) & ~1;
	const off = Math.max(0, from - seg.start) / 1000, dur = Math.max(0.01, (Math.min(to, seg.end) - seg.start) / 1000 - off);
	return new Promise((res, rej) => execFile(FFMPEG, ['-v', 'error', '-ss', off.toFixed(3), '-i', seg.path, '-t', dur.toFixed(3), '-vf', `fps=${rate}:round=up,scale=${w}:${h}`, '-pix_fmt', 'rgba', '-f', 'rawvideo', '-'],
		{ encoding: 'buffer', maxBuffer: 1 << 30, timeout: 30000 }, (e, out, err) => {
			if (e?.code === 'ENOENT') return rej(new Error('rewind needs ffmpeg: install it or set DESKTOP_AGENT_FFMPEG to its path'));
			if (e) return rej(new Error(`ffmpeg could not read ${seg.file}: ${String(err).trim().slice(0, 160)}`));
			const n = w * h * 4, frames = [];
			for (let k = 0; (k + 1) * n <= out.length; k++) frames.push({ t: seg.start + off * 1000 + k * 1000 / rate, img: { width: w, height: h, data: out.subarray(k * n, (k + 1) * n) } });
			res(frames);
		}));
}

// Keep the frames where the screen really changed: raise the bar until at most `max` are left. The first always stays.
export function pickChanged(frames, max) {
	if (!frames.length) return [];
	for (let bar = 6; ; bar = Math.ceil(bar * 1.5)) {
		const out = [{ ...frames[0], pct: null }]; let base = frames[0].img;
		for (const f of frames.slice(1)) { const d = frameDiff(base, f.img, { ignore_blocks: bar }); if (d.meaningful) { out.push({ ...f, pct: Math.min(100, d.pct) }); base = f.img; } }
		if (out.length <= max) return out;
		if (bar > 1e6) return out.slice(0, max);
	}
}

const ringInfo = segs => ({ from: segs[0].start, to: segs.at(-1).end });
const cellWidth = n => n <= 1 ? 1920 : n <= 4 ? 760 : 510;   // the sheet stays about 1550 px wide
const sheetOf = frames => contactSheet(frames.map(f => ({ img: f.img, label: f.label })));

// What changed on the screen between two moments: at most `max` frames.
export async function rewindRange(dir, from, to, max = 9) {
	const segs = readRing(dir); if (!segs.length) return { empty: 'no screen ring yet: it is recorded while Agent Editor is open' };
	const ring = ringInfo(segs), hit = segs.filter(s => s.end > from && s.start < to);
	if (!hit.length) return { ring, empty: `nothing recorded between ${clock(from)} and ${clock(to)}; the ring holds ${clock(ring.from)} to ${clock(ring.to)}` };
	const covered = hit.reduce((n, s) => n + Math.min(to, s.end) - Math.max(from, s.start), 0);
	const rate = Math.min(hit[0].fps || 4, MAX_CANDIDATES / Math.max(covered / 1000, 1)), all = [];
	for (const s of hit) all.push(...await decode(s, from, to, +rate.toFixed(4), cellWidth(max)));
	const frames = max === 1 ? all.slice(0, 1) : pickChanged(all, max);
	if (!frames.length) return { ring, empty: 'the recording holds no frame in this range' };
	for (const f of frames) f.label = clock(f.t) + (f.pct ? ` +${f.pct}%` : '');
	const gaps = []; let at = Math.max(from, ring.from);
	for (const s of hit) { if (s.start - at > 1500) gaps.push(`${clock(at)}-${clock(s.start)}`); at = Math.max(at, s.end); }
	return { ring, frames, sheet: sheetOf(frames), gaps, looked_at: all.length };
}

// One frame at each moment ({ t, label }); moments the ring does not hold are left out.
export async function rewindMoments(dir, moments) {
	const segs = readRing(dir), found = moments.map(m => ({ ...m, seg: segs.find(s => m.t >= s.start && m.t < s.end) })).filter(m => m.seg), out = [];
	for (const m of found) {
		const step = 1000 / (m.seg.fps || 4), t = Math.max(m.seg.start, Math.min(m.t, m.seg.end - 2 * step));
		const [f] = await decode(m.seg, t, t + 2 * step, m.seg.fps || 4, cellWidth(found.length)); if (f) out.push({ ...m, img: f.img });
	}
	return out.length ? { frames: out, sheet: sheetOf(out) } : null;
}

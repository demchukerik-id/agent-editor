#!/usr/bin/env node
// Paint jobs checked once per chunk, pop-ups and export, through the real MCP server against tests/unit/fake_daemon.mjs
// (no real mouse, keyboard or Windows). Pencil recipe (split rows, cell_line) as in the live run of 2026-12-19:
// exact painting per chunk; every kind of wrong paint caught per chunk and per step (whole-canvas fill, wrong colour,
// missing last cell, stray paint), with the bad row named; a toast that goes, one that is dismissed, one that stays; a page
// that navigates away (recovered, with the canvas moved; and not recovered); lessons added once; export_canvas.
// Usage: node tests/unit/paint_batch_test.mjs [--bench]   (--bench: 200 rows at 75 ms per answer + 120 ms per stroke,
// checked per step and per chunk, rows per minute of each)
import { spawn } from 'node:child_process';
import { mkdtempSync, mkdirSync, writeFileSync, chmodSync, rmSync, readFileSync, existsSync, readdirSync, copyFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { decodePNG, parseHex } from '../../server/pixels.mjs';
const here = new URL('.', import.meta.url).pathname, tmp = mkdtempSync(`${tmpdir()}/paintbatch-`);
const exe = `${tmp}/tools/desktop-agent/DesktopAgent.exe`; mkdirSync(`${tmp}/tools/desktop-agent`, { recursive: true });
writeFileSync(exe, `#!/bin/sh\nexec node ${here}fake_daemon.mjs "$@"\n`); chmodSync(exe, 0o755);
const KNOW = `${tmp}/knowledge/`; mkdirSync(`${KNOW}sites`, { recursive: true }); copyFileSync(`${here}../../knowledge/index.json`, `${KNOW}index.json`);
let fails = 0; const ok = (c, what) => { console.log(`${c ? 'PASS' : 'FAIL'} ${what}`); if (!c) fails++; };
const sleep = ms => new Promise(r => setTimeout(r, ms));
let n = 0;
function server(env = {}) {
	const log = `${tmp}/log-${++n}.jsonl`;
	const srv = spawn('node', [process.env.PAINT_TEST_SERVER ?? `${here}../../server/index.mjs`], { env: { ...process.env, DESKTOP_AGENT_EXE: exe, DESKTOP_AGENT_PICTURES: `${tmp}/pics-${n}`, DESKTOP_AGENT_KNOWLEDGE: KNOW, DESKTOP_AGENT_DOWNLOADS: `${tmp}/Downloads`, AGENT_NAME: 'BatchTest', FAKE_LOG: log, FAKE_PENCIL: '1', FAKE_TITLE: 'Untitled-1.psd - Photopea', ...env }, stdio: ['pipe', 'pipe', 'inherit'] });
	let buf = '', id = 0; const wait = new Map();
	srv.stdout.on('data', d => { buf += d; let i; while ((i = buf.indexOf('\n')) >= 0) { const m = JSON.parse(buf.slice(0, i)); buf = buf.slice(i + 1); wait.get(m.id)?.(m); } });
	const rpc = (method, params) => new Promise(r => { const k = ++id; wait.set(k, r); srv.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: k, method, params }) + '\n'); });
	const tool = async (name, args) => { const r = (await rpc('tools/call', { name, arguments: args })).result; return { j: (() => { try { return JSON.parse(r.content[0].text); } catch { return r.content[0].text; } })(), content: r.content, err: r.isError }; };
	const calls = () => existsSync(log) ? readFileSync(log, 'utf8').trim().split('\n').map(l => JSON.parse(l)) : [];
	return { rpc, tool, calls, end: () => srv.stdin.end() };
}
const C = (s, a) => s.tool('computer', a);
const pencil = { color_steps: [{ action: 'type', text: '{hex}' }], rect_steps: [{ action: 'left_click_drag', cell_line: '{cell_rect}' }] };
// the stroke alone (no end click on the last cell), so one bad stroke is one bad row for the catch tests below
const strokeOnly = { ...pencil, rect_steps: [{ action: 'left_click_drag', cell_line: '{cell_rect}', line_end_click: false }] };
const BG = [120, 180, 230];
// A plan of one-row rectangles: colours [[hex, [[x,y,w], ...]], ...].
const planOf = cs => ({ grid: [16, 12], colours: cs.map(([hex, rows]) => ({ hex, rects: rows.map(([x, y, w]) => [x, y, w, 1]) })) });
// 8 red rows on even lines away from the canvas edge; item 6 is [2,8,4,1] (a stray cell below it is [2,9]).
const small = planOf([['#c82828', [[2, 2, 4], [7, 2, 4], [2, 4, 4], [7, 4, 4], [2, 6, 4], [7, 6, 4], [2, 8, 4], [7, 8, 4]]]]);
async function start(env, plan, extra = {}, mapExtra = {}) {
	const s = server(env); await s.rpc('initialize', {});
	await C(s, { action: 'map_canvas', window_id: '0x1', canvas: [50, 40, 160, 120], grid: [16, 12], ...mapExtra });
	return { s, job: (await C(s, { action: 'paint_plan', window_id: '0x1', plan, recipe: pencil, ...extra })).j };
}
async function until(s, job, ms = 180000) { const t = Date.now(); let r; while (Date.now() - t < ms) { r = await C(s, { action: 'paint_status', job }); if (r.j.state !== 'running') return r; await sleep(150); } return r; }
// Cells whose centre is not the colour the plan leaves there (later rows over earlier ones); dy: the canvas moved down.
function wrongCells(content, plan, dy = 0) {
	const im = content.find(c => c.type === 'image'); if (!im) return -1;
	const img = decodePNG(Buffer.from(im.data, 'base64')), want = Array.from({ length: 12 }, () => Array(16).fill(BG));
	for (const c of plan.colours) for (const [x, y, w] of c.rects) for (let k = 0; k < w; k++) want[y][x + k] = parseHex(c.hex);
	let bad = 0;
	for (let gy = 0; gy < 12; gy++) for (let gx = 0; gx < 16; gx++) { const o = ((40 + dy + gy * 10 + 5) * 300 + 50 + gx * 10 + 5) * 4, w = want[gy][gx]; if (img.data[o] !== w[0] || img.data[o + 1] !== w[1] || img.data[o + 2] !== w[2]) bad++; }
	return bad;
}

if (!process.env.PAINT_TEST_SERVER) {   // with another server: the bench only
// A0. Photopea loses the end of a stroke (Knox, live 2026-12-20: the last cell of short rows stayed white). The stroke
// now ends just inside the last cell's outer edge, so the last cell is painted even when the final half cell is lost.
{
	const plan = planOf([['#c82828', [[7, 3, 3], [2, 5, 7], [12, 7, 2]]]]);
	const { s, job } = await start({ FAKE_PENCIL_LAG: '1' }, plan);
	const r = await until(s, job.job);
	ok(r.j.state === 'done' && wrongCells(r.content, plan) === 0, `stroke end lost: last cells still painted: ${r.j.state} ${JSON.stringify(r.j.stop ?? null).slice(0, 120)}, ${wrongCells(r.content, plan)} cells wrong`);
	s.end?.();
}
// A1. The default end click repairs a short stroke (the live miss): the job ends done with every cell right.
{
	const { s, job } = await start({ FAKE_BAD_STROKE: '7:short' }, small);
	const r = await until(s, job.job);
	ok(r.j.state === 'done' && wrongCells(r.content, small) === 0, `default end click repairs a short stroke: ${r.j.state}, ${wrongCells(r.content, small)} cells wrong`);
	s.end?.();
}
// A. Per chunk (the default): the pencil recipe paints exactly, with the pointer outline in every picture.
{
	const plan = planOf([['#c82828', [[0, 0, 5], [6, 0, 3], [0, 1, 16], [3, 2, 1], [9, 2, 4]]], ['#1e1e28', [[1, 5, 6], [8, 5, 1], [0, 11, 16]]]]);
	const { s, job } = await start({ FAKE_MOUSE_OUTLINE: '5' }, plan);
	const r = await until(s, job.job);
	ok(job.check_every === 'chunk' && job.title_watch === 'photopea' && r.j.state === 'done' && wrongCells(r.content, plan) === 0 && r.j.last_check?.rows > 0,
		`per chunk paints exactly: ${r.j.state} ${r.j.rects.done}/${r.j.rects.total}, ${wrongCells(r.content, plan)} cells wrong, last check ${JSON.stringify(r.j.last_check)}, title watch ${job.title_watch}`);
	// export_canvas: the canvas crop of the window picture, as a PNG that decodes to the same pixels
	const e = await C(s, { action: 'export_canvas', window_id: '0x1', path: `${tmp}/out/helmet.png` });
	const after = await C(s, { action: 'screenshot', window_id: '0x1' });   // the pointer is parked off the canvas now: the export must equal this, outline-free
	const png = existsSync(`${tmp}/out/helmet.png`) ? decodePNG(readFileSync(`${tmp}/out/helmet.png`)) : null, win = decodePNG(Buffer.from((after.content ?? after.c ?? []).find?.(c => c.type === 'image')?.data ?? r.content.find(c => c.type === 'image').data, 'base64'));
	let diff = png ? 0 : -1; if (png) for (let y = 0; y < 120; y++) for (let x = 0; x < 160; x++) { const o = (y * 160 + x) * 4, q = ((40 + y) * 300 + 50 + x) * 4; if (png.data[o] !== win.data[q] || png.data[o + 1] !== win.data[q + 1] || png.data[o + 2] !== win.data[q + 2]) diff++; }
	ok(e.j.status === 'saved' && png?.width === 160 && png?.height === 120 && diff === 0, `export_canvas to a path: ${JSON.stringify(e.j).slice(0, 160)}; ${png?.width}x${png?.height}, ${diff} pixels differ from the canvas area`);
	await C(s, { action: 'batch', window_id: '0x1', check: false, screenshot: false, steps: [{ action: 'takeover_start', screenshot: false }] });
	const e2 = await C(s, { action: 'export_canvas', window_id: '0x1' }), files = existsSync(`${tmp}/Downloads`) ? readdirSync(`${tmp}/Downloads`) : [];
	ok(e2.j.status === 'saved' && files.length === 1 && /^photopea-\d{4}-\d\d-\d\d-\d\d-\d\d-\d\d\.png$/.test(files[0]) && s.calls().some(c => c.method === 'takeover_end') && /ended/.test(e2.j.pointer),
		`export_canvas default: Downloads/${files[0]}; takeover ended first: ${e2.j.pointer}`);
	s.end();
}

// B. Every kind of wrong paint is caught, per chunk (with the bad row named) and per step.
for (const [kind, what] of [['canvas', 'outside'], ['colour', 'wrong_colour'], ['short', 'missing'], ['stray', 'outside']]) {
	const { s, job } = await start({ FAKE_BAD_STROKE: `7:${kind}` }, small, { recipe: strokeOnly });
	const r = await until(s, job.job), st = r.j.stop ?? {};
	const named = what === 'outside' ? r.j.rects.done === 0 && st.outside_box : r.j.rects.done === 6 && JSON.stringify(st.row) === '[2,8,4,1]' && st.colour === '#c82828' && st.strokes_after === 1;
	ok(r.j.state === 'stopped' && st.reason === 'unexpected_change' && st.what === what && named,
		`per chunk catches ${kind}: ${st.what} at rect ${st.at_rect}, row ${JSON.stringify(st.row ?? null)}, colour ${st.colour}, found ${st.found_colour ?? st.outside_colour}, ${st.why ?? ''}${st.near_row ? `, near row ${JSON.stringify(st.near_row)}` : ''}`);
	s.end();
	const p = await start({ FAKE_BAD_STROKE: `7:${kind}` }, small, { check_every: 'step', recipe: strokeOnly }), rp = await until(p.s, p.job.job);
	ok(rp.j.state === 'stopped' && rp.j.stop?.reason === 'unexpected_change' && rp.j.rects.done === 6, `per step catches ${kind}: at rect ${rp.j.rects.done}: ${String(rp.j.stop?.what).slice(0, 110)}`);
	p.s.end();
}

// C. A toast that goes after 4 pictures (it took the strokes that started on it): waited out, the chunk painted once
// more, done exactly; the lesson is written once.
const lessons = () => readFileSync(`${KNOW}sites/photopea.md`, 'utf8').split('\n').filter(l => /automatic/.test(l));
const topRows = planOf([['#c82828', [[2, 0, 6], [9, 0, 5], [2, 2, 6], [9, 2, 5], [2, 4, 6]]]]);
{
	const { s, job } = await start({ FAKE_TOAST: '3:4', FAKE_MOUSE_OUTLINE: '5' }, topRows);
	const r = await until(s, job.job), ev = r.j.events?.find(e => e.kind === 'overlay');
	ok(r.j.state === 'done' && wrongCells(r.content, topRows) === 0 && ev?.gone === true && ev.waited_s >= 1, `toast that goes: ${r.j.state}, ${wrongCells(r.content, topRows)} cells wrong, event ${JSON.stringify(ev)}`);
	s.end();
}
// D. A toast that stays: dismiss_steps (a click on its X) close it, then done.
{
	const { s, job } = await start({ FAKE_TOAST: '3:0', FAKE_MOUSE_OUTLINE: '5' }, topRows, { recipe: { ...pencil, dismiss_steps: [{ action: 'left_click', coordinate: [152, 47] }] }, overlay_wait_s: 2 });
	const r = await until(s, job.job), ev = r.j.events?.find(e => e.kind === 'overlay');
	ok(r.j.state === 'done' && wrongCells(r.content, topRows) === 0 && ev?.dismissed === true && ev.gone === true, `toast dismissed: ${r.j.state}, ${wrongCells(r.content, topRows)} cells wrong, event ${JSON.stringify(ev)}`);
	s.end();
}
// E. A toast that stays and no dismiss_steps: the job stops after overlay_wait_s, saying so.
{
	const { s, job } = await start({ FAKE_TOAST: '3:0' }, topRows, { overlay_wait_s: 2 });
	const r = await until(s, job.job), st = r.j.stop ?? {};
	ok(r.j.state === 'stopped' && st.reason === 'unexpected_change' && st.overlay?.gone === false && st.overlay.waited_s >= 2, `toast that stays: ${st.reason}, overlay ${JSON.stringify(st.overlay)}`);
	ok(lessons().filter(l => /toast or pop-up/.test(l)).length === 1, `overlay lesson written once: ${lessons().filter(l => /toast/.test(l)).length} line(s)`);
	s.end();
}

// F. An advert navigates the tab away at the 9th input: input stops at once; recover_steps (alt+left) go back, the canvas
// is found 6 px lower, the map follows it, and the job finishes exactly. G. Without recover_steps: stopped navigated_away.
for (const recover of [true, false]) {
	const recipe = recover ? { ...pencil, recover_steps: [{ action: 'key', text: 'alt+left' }] } : pencil;
	const { s, job } = await start({ FAKE_NAV: '9', FAKE_NAV_SHIFT: recover ? '6' : '0', DESKTOP_AGENT_TITLE_EVERY_MS: '0' }, small, { recipe });
	const r = await until(s, job.job), log = s.calls(), inputs = log.filter(c => /^real_/.test(c.method)), back = inputs.findIndex(c => c.method === 'real_key');
	const away = back < 0 ? inputs.length - 9 : back - 9;   // inputs sent after the one that hit the advert, before going back
	if (recover) {
		const ev = r.j.events?.find(e => e.kind === 'navigated_away');
		ok(r.j.state === 'done' && wrongCells(r.content, small, 6) === 0 && ev?.recovered && JSON.stringify(ev.canvas_moved) === '[0,6]' && away === 0,
			`navigated away, recovered: ${r.j.state}, ${wrongCells(r.content, small, 6)} cells wrong (canvas 6 px lower), event ${JSON.stringify(ev)}, ${away} inputs on the other site`);
	} else ok(r.j.state === 'stopped' && r.j.stop?.reason === 'navigated_away' && r.j.stop.title === 'Zermatt - Matterhorn' && away === 0 && /alt\+left/.test(r.j.stop.detail), `navigated away, no recover_steps: ${JSON.stringify(r.j.stop).slice(0, 200)}; ${away} inputs on the other site`);
	s.end();
}
ok(lessons().filter(l => /left the site/.test(l)).length === 1, `navigation lesson written once after two events: ${lessons().filter(l => /left the site/.test(l)).length} line(s)`);
ok(existsSync(`${tmp}/desktop-agent/mistakes`) && readdirSync(`${tmp}/desktop-agent/mistakes`).some(d => JSON.parse(readFileSync(`${tmp}/desktop-agent/mistakes/${d}/record.json`, 'utf8')).auto === 'navigated_away'), 'each event saved as a mistake record');

}

// H. Bench: 200 rows, daemon-like latency, checked per step and per chunk.
if (process.argv.includes('--bench')) {
	const slots = []; for (let y = 0; y < 12; y++) for (let x = 0; x <= 12; x += 3) slots.push([x, y, 3]);
	const big = planOf(['#c82828', '#1e1e28', '#e6be28', '#28a050', '#f08c28'].map((h, k) => [h, Array.from({ length: 40 }, (_, i) => slots[(i * 7 + k * 11) % slots.length])]));
	const env = { FAKE_DELAY_MS: '75', FAKE_DRAG_MS: '120', FAKE_MOUSE_OUTLINE: '5' }, rate = {};
	for (const every of process.env.PAINT_TEST_SERVER ? ['step'] : ['step', 'chunk']) {   // PAINT_TEST_SERVER: another server (e.g. the code before), per step only
		const { s, job } = await start(env, big, { check_every: every }), t = Date.now(), r = await until(s, job.job, 900000), min = (Date.now() - t) / 60000;
		rate[every] = Math.round(r.j.rects.done / min);
		ok(r.j.state === 'done' && wrongCells(r.content, big) === 0, `BENCH check_every ${every}: ${r.j.rects.done} rows in ${(min * 60).toFixed(1)} s = ${rate[every]} rows/min (job's own active rate ${r.j.rects_per_minute}), ${wrongCells(r.content, big)} cells wrong`);
		s.end();
	}
	if (rate.chunk) console.log(`INFO per chunk is ${(rate.chunk / rate.step).toFixed(1)}x per step (${rate.step} -> ${rate.chunk} rows/min)`);
}

rmSync(tmp, { recursive: true, force: true });
console.log(fails ? `${fails} FAILED` : 'all passed'); process.exit(fails ? 1 : 0);

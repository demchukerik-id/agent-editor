#!/usr/bin/env node
// paint_plan end to end through the real MCP server, against tests/unit/fake_daemon.mjs (no real mouse, keyboard or
// Windows): a 3-colour reference painted by the server's background job, a bad fill that stops it and a resume after the
// fix, a lease the user ends, progress while it runs, and grouped fills. Usage: node tests/unit/paint_plan_test.mjs
import { spawn } from 'node:child_process';
import { mkdtempSync, mkdirSync, writeFileSync, chmodSync, rmSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { encodePNG } from './png_encode.mjs';
import { decodePNG, parseHex } from '../../server/pixels.mjs';
const here = new URL('.', import.meta.url).pathname, tmp = mkdtempSync(`${tmpdir()}/paintplan-`);
const exe = `${tmp}/tools/desktop-agent/DesktopAgent.exe`; mkdirSync(`${tmp}/tools/desktop-agent`, { recursive: true });
writeFileSync(exe, `#!/bin/sh\nexec node ${here}fake_daemon.mjs "$@"\n`); chmodSync(exe, 0o755);
let fails = 0; const ok = (c, what) => { console.log(`${c ? 'PASS' : 'FAIL'} ${what}`); if (!c) fails++; };
const sleep = ms => new Promise(r => setTimeout(r, ms));

// The reference: 16x12 cells of 4 px; background = the fake canvas colour, so the finished canvas must equal it exactly.
const BG = [120, 180, 230], RED = [200, 40, 40], VIS = [30, 30, 40], GLD = [230, 190, 40], GW = 16, GH = 12, S = 4;
const cellColour = (x, y) => (y >= 5 && y <= 6 && x >= 6 && x <= 11) ? VIS : (x + y) % 5 === 0 && y > 2 && y < 9 ? GLD
	: (y >= 2 && y <= 9 && x >= 4 && x <= 12) || (y === 1 && x >= 6 && x <= 10) ? RED : BG;
const ref = new Uint8Array(GW * S * GH * S * 4);
for (let y = 0; y < GH * S; y++) for (let x = 0; x < GW * S; x++) ref.set([...cellColour(Math.floor(x / S), Math.floor(y / S)), 255], (y * GW * S + x) * 4);
const refPath = `${tmp}/reference.png`; writeFileSync(refPath, encodePNG(GW * S, GH * S, ref));

function server(env = {}) {
	const srv = spawn('node', [`${here}../../server/index.mjs`], { env: { ...process.env, DESKTOP_AGENT_EXE: exe, DESKTOP_AGENT_PICTURES: `${tmp}/pics`, AGENT_NAME: 'PaintTest', ...env }, stdio: ['pipe', 'pipe', 'inherit'] });
	let buf = '', id = 0; const wait = new Map();
	srv.stdout.on('data', d => { buf += d; let i; while ((i = buf.indexOf('\n')) >= 0) { const m = JSON.parse(buf.slice(0, i)); buf = buf.slice(i + 1); wait.get(m.id)?.(m); } });
	const rpc = (method, params) => new Promise(r => { const n = ++id; wait.set(n, r); srv.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: n, method, params }) + '\n'); });
	const tool = async (name, args) => { const r = (await rpc('tools/call', { name, arguments: args })).result; return { j: (() => { try { return JSON.parse(r.content[0].text); } catch { return r.content[0].text; } })(), content: r.content, err: r.isError }; };
	return { rpc, tool, end: () => srv.stdin.end() };
}
const recipe = { color_steps: [{ action: 'type', text: '{hex}' }], rect_steps: [{ action: 'left_click_drag', cell_rect: '{cell_rect}' }, { action: 'left_click', coordinate: [280, 190] }] };
async function start(env, extra = {}) {
	const s = server(env); await s.rpc('initialize', {});
	await s.tool('computer', { action: 'map_canvas', window_id: '0x1', canvas: [50, 40, 160, 120], grid: [GW, GH] });
	const plan = (await s.tool('pixel_plan', { path: refPath })).j;
	return { s, plan, started: Date.now(), job: (await s.tool('computer', { action: 'paint_plan', window_id: '0x1', plan, recipe, ...extra })).j };
}
async function until(s, job, states = ['done', 'stopped', 'failed'], ms = 120000) {
	const t = Date.now(); let r;
	while (Date.now() - t < ms) { r = await s.tool('computer', { action: 'paint_status', job }); if (states.includes(r.j.state)) return r; await sleep(150); }
	return r;
}
// Every pixel inside each cell (the 1-px ring left out: selection edges) must be the plan colour, or the canvas colour.
function mismatches(content) {
	const im = content.find(c => c.type === 'image'); if (!im) return -1;
	const img = decodePNG(Buffer.from(im.data, 'base64')); let bad = 0;
	for (let gy = 0; gy < GH; gy++) for (let gx = 0; gx < GW; gx++) {
		const want = cellColour(gx, gy);
		for (let y = 1; y < 9; y++) for (let x = 1; x < 9; x++) { const o = ((40 + gy * 10 + y) * 300 + 50 + gx * 10 + x) * 4; if (img.data[o] !== want[0] || img.data[o + 1] !== want[1] || img.data[o + 2] !== want[2]) { bad++; break; } }
	}
	return bad;
}

// 0. split "rows" (Knox 2026-12-19): every rectangle becomes one-row rectangles; with drag_inset_px 0.5 they paint
// exactly like the plan (the fake's rectangle select snaps to cells), and the row count is the sum of the heights.
{
	const { s, plan, job } = await start({}, { split: 'rows', drag_inset_px: 0.5 });
	const rows = plan.colours.reduce((n, c) => n + c.rects.reduce((k, r) => k + r[3], 0), 0);
	ok(job.rects === rows, `split rows: ${job.rects} row rectangles from ${plan.counts.rects} rectangles (sum of heights ${rows})`);
	const r = await until(s, job.job);
	ok(r.j.state === 'done' && mismatches(r.content) === 0, `split rows painted exactly: ${r.j.state} ${r.j.rects.done}/${r.j.rects.total}, ${mismatches(r.content)} cells wrong`);
	s.end?.();
}
// 1. A complete 3-colour painting.
{
	const { s, plan, job } = await start({});
	ok(job.state === 'running' && job.rects === plan.counts.rects && plan.colours.length === 3, `paint_plan returns at once: ${JSON.stringify(job)} (plan: ${plan.summary})`);
	const r = await until(s, job.job);
	ok(r.j.state === 'done' && r.j.rects.done === r.j.rects.total && mismatches(r.content) === 0, `painted completely: ${r.j.state} ${JSON.stringify(r.j.stop ?? null)} ${r.j.rects.done}/${r.j.rects.total} rectangles, ${mismatches(r.content)} cells differ from the plan, ${r.j.elapsed_s} s, ${r.j.rects_per_minute} rectangles per minute`);
	s.end();
	const s2 = server({}); await s2.rpc('initialize', {}); const again = await s2.tool('computer', { action: 'paint_status', job: job.job });
	ok(existsSync(`${tmp}/pics/paint-jobs/${job.job}.json`) && again.j.state === 'done' && again.j.rects.done === 32, `a new server reports the job from its JSON: ${again.j.state} ${again.j.rects?.done}/${again.j.rects?.total}`);
	s2.end();
}

// 2. Checked per step: a bad fill stops the job at that rectangle; after the fix (one Edit > Undo) paint_resume continues to done.
{
	const { s, job } = await start({ FAKE_BAD_FILL: '5' }, { check_every: 'step' });
	const r = await until(s, job.job);
	ok(r.j.state === 'stopped' && r.j.stop?.reason === 'unexpected_change' && r.j.rects.done === 4 && r.content.some(c => c.type === 'image') && /-stop\.png$/.test(r.j.picture), `bad fill stops at rectangle ${r.j.rects.done}: ${r.j.stop?.reason}: ${r.j.stop?.reason === 'unexpected_change' ? r.j.stop.what + ' at rect ' + r.j.stop.at_rect + ' / ' + String(r.j.stop.outside_changed) + ' px outside' : JSON.stringify(r.j.stop)}`);
	const fix = await s.tool('computer', { action: 'batch', window_id: '0x1', check: false, screenshot: false, steps: [{ action: 'takeover_start', screenshot: false }, { action: 'left_click', coordinate: [280, 10] }] });
	const res = await s.tool('computer', { action: 'paint_resume', job: job.job });
	ok(!fix.err && res.j.from_rect === 4, `fixed (Edit > Undo) and resumed from rectangle ${res.j.from_rect}`);
	const d = await until(s, job.job);
	ok(d.j.state === 'done' && mismatches(d.content) === 0, `resume finished: ${d.j.state}, ${d.j.rects.done}/${d.j.rects.total}, ${mismatches(d.content)} cells differ`);
	s.end();
}

// 2b. Checked per chunk (the default): the same bad fill stops the job at the chunk's first rectangle with what
// 'outside' and the number of strokes in the chunk; undoing that many fills and resuming paints it exactly.
{
	const { s, job } = await start({ FAKE_BAD_FILL: '5' });
	const r = await until(s, job.job), st = r.j.stop ?? {};
	ok(r.j.state === 'stopped' && st.reason === 'unexpected_change' && st.what === 'outside' && r.j.rects.done === 0 && st.strokes > 4 && st.outside_box, `per chunk: bad fill stops at the chunk start: ${st.what}, rect ${r.j.rects.done}, ${st.strokes} strokes in the chunk, box ${JSON.stringify(st.outside_box)}`);
	await s.tool('computer', { action: 'batch', window_id: '0x1', check: false, screenshot: false, steps: [{ action: 'takeover_start', screenshot: false }, ...Array.from({ length: st.strokes }, () => ({ action: 'left_click', coordinate: [280, 10] }))] });
	await s.tool('computer', { action: 'paint_resume', job: job.job });
	const d = await until(s, job.job);
	ok(d.j.state === 'done' && mismatches(d.content) === 0, `per chunk: undo the chunk, resume: ${d.j.state}, ${d.j.rects.done}/${d.j.rects.total}, ${mismatches(d.content)} cells differ`);
	s.end();
}

// 3. The user moves the mouse mid-run: the lease ends and the job stops with that reason, no more input.
{
	const { s, job } = await start({ FAKE_LEASE_END: '12' });
	const r = await until(s, job.job);
	ok(r.j.state === 'stopped' && r.j.stop?.reason === 'takeover_ended' && r.j.rects.done === 5, `lease end stops the job: ${JSON.stringify(r.j.stop)} after ${r.j.rects.done} rectangles`);
	s.end();
}

// 4. Progress while it runs, other input refused, and paint_stop.
{
	const { s, job } = await start({ FAKE_DELAY_MS: '60' }, { chunk: 4 });   // small chunks: checks land while it runs
	await sleep(2500);
	const r = await s.tool('computer', { action: 'paint_status', job: job.job });
	const other = await s.tool('computer', { action: 'left_click', coordinate: [10, 10] });
	ok(r.j.state === 'running' && r.j.rects.done > 0 && r.j.rects.done < r.j.rects.total && r.j.current_colour && r.j.rects_per_minute > 0 && r.j.last_check, `status while running: ${JSON.stringify(r.j)}`);
	ok(other.err && /painting/.test(other.j), `other input is refused while painting: ${String(other.j).slice(0, 80)}`);
	await s.tool('computer', { action: 'paint_stop', job: job.job });
	const st = await until(s, job.job, ['stopped', 'done', 'failed'], 10000);
	ok(st.j.state === 'stopped' && st.j.stop?.reason === 'paint_stop', `paint_stop: ${st.j.state} (${st.j.stop?.reason}) at ${st.j.rects.done}/${st.j.rects.total}`);
	s.end();
}

// 5. Grouped fills (add-selection mode): 4 rectangles selected, then one fill.
{
	const s = server({}); await s.rpc('initialize', {});
	await s.tool('computer', { action: 'map_canvas', window_id: '0x1', canvas: [50, 40, 160, 120], grid: [GW, GH] });
	await s.tool('computer', { action: 'batch', window_id: '0x1', check: false, screenshot: false, steps: [{ action: 'takeover_start', screenshot: false }, { action: 'left_click', coordinate: [10, 10] }] });
	const g = { color_steps: recipe.color_steps, group: 4, select_steps: [recipe.rect_steps[0]], fill_steps: [{ action: 'left_click', coordinate: [280, 190] }, { action: 'left_click', coordinate: [10, 190] }] };
	const job = (await s.tool('computer', { action: 'paint_plan', window_id: '0x1', plan: { path: refPath }, recipe: g })).j;
	const r = await until(s, job.job);
	ok(r.j.state === 'done' && mismatches(r.content) === 0, `grouped fills (4 per fill): ${r.j.state}, ${r.j.rects.done}/${r.j.rects.total}, ${mismatches(r.content)} cells differ, ${r.j.rects_per_minute} rectangles per minute`);
	const bad = await s.tool('computer', { action: 'paint_plan', window_id: '0x1', plan: { path: refPath }, recipe: { rect_steps: [{ action: 'left_click', coordinate: [1, 1] }] } });
	ok(bad.err && /cell_rect/.test(bad.j), `a recipe without {cell_rect} is refused: ${String(bad.j).slice(0, 70)}`);
	s.end();
}

// 6. Speed with daemon-like latency (75 ms per answer, like a real picture).
if (process.argv.includes('--latency')) {
	const { s, job } = await start({ FAKE_DELAY_MS: '75' });
	const r = await until(s, job.job);
	console.log(`INFO with 75 ms per daemon answer: ${r.j.state}, ${r.j.rects.done} rectangles in ${r.j.elapsed_s} s = ${r.j.rects_per_minute} per minute`);
	s.end();
}

rmSync(tmp, { recursive: true, force: true });
console.log(fails ? `${fails} FAILED` : 'all passed'); process.exit(fails ? 1 : 0);

#!/usr/bin/env node
// Regression tests for the 2026-12-19 review findings, through the real MCP server against tests/unit/fake_daemon.mjs
// (no real mouse, keyboard or Windows). Each block names its finding. Usage: node tests/unit/review_fixes_test.mjs
import { spawn } from 'node:child_process';
import { mkdtempSync, mkdirSync, writeFileSync, chmodSync, rmSync, readFileSync, existsSync, readdirSync, utimesSync } from 'node:fs';
import { tmpdir } from 'node:os';
const here = new URL('.', import.meta.url).pathname, tmp = mkdtempSync(`${tmpdir()}/reviewfix-`);
const exe = `${tmp}/tools/desktop-agent/DesktopAgent.exe`; mkdirSync(`${tmp}/tools/desktop-agent`, { recursive: true });
writeFileSync(exe, `#!/bin/sh\nexec node ${here}fake_daemon.mjs "$@"\n`); chmodSync(exe, 0o755);
// Stubs first on PATH: a regression must never run the real editor-open / editor-browser (they move the user's windows).
const stubs = `${tmp}/bin`; mkdirSync(stubs);
for (const c of ['editor-open', 'editor-browser']) { writeFileSync(`${stubs}/${c}`, `#!/bin/sh\necho "$0 $@" >> ${tmp}/stub-calls.txt\nexit 1\n`); chmodSync(`${stubs}/${c}`, 0o755); }
let fails = 0; const ok = (c, what) => { console.log(`${c ? 'PASS' : 'FAIL'} ${what}`); if (!c) fails++; };
const sleep = ms => new Promise(r => setTimeout(r, ms));
let n = 0;
function server(env = {}) {
	const log = `${tmp}/log-${++n}.jsonl`, pics = env.PICS ?? `${tmp}/pics-${n}`;
	const srv = spawn('node', [`${here}../../server/index.mjs`], { env: { ...process.env, DESKTOP_AGENT_EXE: exe, DESKTOP_AGENT_PICTURES: pics, DESKTOP_AGENT_KNOWLEDGE: `${tmp}/knowledge/`, AGENT_NAME: 'ReviewTest', FAKE_LOG: log, ...env, PATH: `${stubs}:${process.env.PATH}` }, stdio: ['pipe', 'pipe', 'inherit'] });
	let buf = '', id = 0; const wait = new Map(), got = new Set();
	srv.stdout.on('data', d => { buf += d; let i; while ((i = buf.indexOf('\n')) >= 0) { const m = JSON.parse(buf.slice(0, i)); buf = buf.slice(i + 1); got.add(m.id); wait.get(m.id)?.(m); } });
	const send = o => srv.stdin.write(JSON.stringify({ jsonrpc: '2.0', ...o }) + '\n');
	const rpc = (method, params) => new Promise(r => { const k = ++id; wait.set(k, r); send({ id: k, method, params }); });
	const tool = async (name, args) => { const r = (await rpc('tools/call', { name, arguments: args })).result; return { j: (() => { try { return JSON.parse(r.content[0].text); } catch { return r.content[0].text; } })(), content: r.content, err: r.isError }; };
	const calls = () => existsSync(log) ? readFileSync(log, 'utf8').trim().split('\n').map(l => JSON.parse(l)) : [];
	return { rpc, tool, send, got, nextId: () => ++id, calls, pics, end: () => srv.stdin.end() };
}
const C = (s, a) => s.tool('computer', a);
const inputs = s => s.calls().filter(c => /^real_/.test(c.method));
const map = s => C(s, { action: 'map_canvas', window_id: '0x1', canvas: [50, 40, 160, 120], grid: [16, 12] });
const OK = [280, 190], RED = '#c82828';
const paint = (rect, color) => [{ action: 'type', text: color }, { action: 'left_click_drag', cell_rect: rect }, { action: 'left_click', coordinate: OK, expect: { cell_rect: rect, color } }];
async function until(s, job, ms = 30000) { const t = Date.now(); let r; while (Date.now() - t < ms) { r = await C(s, { action: 'run_status', job }); if (r.j.state !== 'running') return r; await sleep(100); } return r; }
const recipe = { color_steps: [{ action: 'type', text: '{hex}' }], rect_steps: [{ action: 'left_click_drag', cell_rect: '{cell_rect}' }, { action: 'left_click', coordinate: OK }] };
const plan = { grid: [16, 12], colours: [{ hex: '#c82828', rects: [[1, 1, 2, 2], [4, 1, 2, 2], [7, 1, 2, 2], [10, 1, 2, 2]] }] };

// F1: a refused step (paused / desktop_locked / changed) stops a batch; a paint job maps them to their own reasons.
{
	const s = server({ FAKE_STATUS: '2:paused' }); await s.rpc('initialize', {}); await map(s);
	const r = await C(s, { action: 'batch', window_id: '0x1', steps: [{ action: 'takeover_start', screenshot: false }, ...paint([1, 1, 2, 2], RED), ...paint([4, 1, 2, 2], RED)] });
	const bad = r.j.find?.(x => !x.ok);
	ok(bad?.status === 'paused' && r.j.length === 3 && inputs(s).length === 2, `F1 batch stops at a paused step: ${JSON.stringify(r.j)?.slice(0, 160)}; ${inputs(s).length} real inputs`);
	s.end();
}
for (const [env, want, rx] of [[{ FAKE_STATUS: '3:paused' }, 'paused', /resume/i], [{ FAKE_STATUS: '3:desktop_locked' }, 'desktop_locked', /locked/i], [{ FAKE_ERROR: '3:stopped: the user pressed Stop' }, 'user_stop', /Resume/], [{ FAKE_STATUS: '3:changed' }, 'changed', /.+/]]) {
	const s = server(env); await s.rpc('initialize', {}); await map(s);
	const job = (await C(s, { action: 'paint_plan', window_id: '0x1', plan, recipe })).j;
	const r = await until(s, job.job);
	ok(r.j.state === 'stopped' && r.j.stop?.reason === want && rx.test(JSON.stringify(r.j.stop)) && inputs(s).length === 3, `F1 paint job: ${Object.values(env)[0]} -> ${r.j.stop?.reason} (${JSON.stringify(r.j.stop)?.slice(0, 140)}); ${inputs(s).length} real inputs`);
	s.end();
}

// F2: during a takeover, type at a coordinate does not type when the click answered changed.
{
	const s = server({ FAKE_STATUS: '1:changed' }); await s.rpc('initialize', {});
	await C(s, { action: 'takeover_start', screenshot: false });
	const r = await C(s, { action: 'type', coordinate: [100, 100], text: 'secret' });
	ok(!s.calls().some(c => c.method === 'real_type') && r.j?.status === 'changed', `F2 type after a changed click: ${JSON.stringify(r.j)}; real_type sent: ${s.calls().some(c => c.method === 'real_type')}`);
	s.end();
}

// F3: notifications/cancelled stops a running batch (no further input); a direct batch stops at its time cap.
{
	const s = server({ FAKE_DELAY_MS: '150' }); await s.rpc('initialize', {});
	const id = s.nextId(), steps = [{ action: 'takeover_start', screenshot: false }, ...Array.from({ length: 20 }, (_, i) => ({ action: 'left_click', coordinate: [20 + i, 100] }))];
	s.send({ id, method: 'tools/call', params: { name: 'computer', arguments: { action: 'batch', screenshot: false, steps } } });
	await sleep(900); s.send({ method: 'notifications/cancelled', params: { requestId: id, reason: 'user' } });
	await sleep(300); const k = inputs(s).length; await sleep(1500);
	ok(inputs(s).length === k && k < 20 && !s.got.has(id), `F3 cancelled batch sends no more input: ${k} clicks before, ${inputs(s).length} after, replied: ${s.got.has(id)}`);
	s.end();
	const s2 = server({ FAKE_DELAY_MS: '150', DESKTOP_AGENT_BATCH_MS: '1000' }); await s2.rpc('initialize', {});
	const t = Date.now(), r = await C(s2, { action: 'batch', screenshot: false, steps });
	const last = r.j.at?.(-1);
	ok(last?.status === 'timeout' && /run_plan|new call/.test(JSON.stringify(last)) && Date.now() - t < 4000 && inputs(s2).length < 20, `F3 batch time cap: ${JSON.stringify(last)} after ${Date.now() - t} ms, ${inputs(s2).length} clicks`);
	s2.end();
}

// F4: a job reads done only once its final picture exists and new input is accepted.
{
	const s = server({ FAKE_DELAY_MS: '60' }); await s.rpc('initialize', {});
	const job = (await C(s, { action: 'run_plan', window_id: '0x1', steps: [{ action: 'left_click', coordinate: [30, 180] }] })).j;
	let bad = null; const t = Date.now();
	while (Date.now() - t < 10000) {
		const r = await C(s, { action: 'run_status', job: job.job });
		if (r.j.state === 'running') continue;
		const other = await C(s, { action: 'left_click', coordinate: [31, 181] });
		if (!r.content.some(c => c.type === 'image') || other.err) bad = { state: r.j.state, image: r.content.some(c => c.type === 'image'), other: other.j };
		break;
	}
	ok(!bad, `F4 done comes with its picture and input is free: ${JSON.stringify(bad)}`);
	s.end();
}

// F7: pictures do not pile up during checked batches and paint jobs; the day folder is capped.
{
	const s = server({}); await s.rpc('initialize', {}); await map(s);
	await C(s, { action: 'batch', window_id: '0x1', steps: [{ action: 'takeover_start', screenshot: false }, ...paint([1, 1, 2, 2], RED), ...paint([4, 1, 2, 2], RED), ...paint([7, 1, 2, 2], RED), ...paint([10, 4, 2, 2], RED)] });
	const day = `${s.pics}/${new Date().toISOString().slice(0, 10)}`, count = () => readdirSync(day).filter(f => f.endsWith('.png')).length;
	const a = count();
	const job = (await C(s, { action: 'paint_plan', window_id: '0x1', plan: { grid: [16, 12], colours: [{ hex: '#1e1e28', rects: Array.from({ length: 8 }, (_, i) => [i * 2, 8, 2, 2]) }] }, recipe })).j;
	const r = await until(s, job.job);
	ok(a <= 7 && count() <= 7 && r.j.state === 'done', `F7 pictures kept: ${a} after a 4-rectangle batch, ${count()} after an 8-rectangle job (${r.j.state})`);
	s.end();
	const pics = `${tmp}/pics-cap`, d2 = `${pics}/${new Date().toISOString().slice(0, 10)}`; mkdirSync(d2, { recursive: true });
	for (let i = 0; i < 320; i++) { const f = `${d2}/old-${String(i).padStart(3, '0')}.png`; writeFileSync(f, 'x'); utimesSync(f, new Date(Date.now() - 3600e3 + i * 1000), new Date(Date.now() - 3600e3 + i * 1000)); }
	const s2 = server({ PICS: pics }); await s2.rpc('initialize', {}); await sleep(200);
	const left = readdirSync(d2);
	ok(left.length <= 300 && !left.includes('old-000.png') && left.includes('old-319.png'), `F7 day folder capped at 300 files, oldest first: ${left.length} left`);
	s2.end();
}

// F8: a whole-screen picture then an action with window_id sends a screen point without window_id; a job's status
// picture becomes the coordinate space.
{
	const s = server({ FAKE_SCREEN: '100,50,2' }); await s.rpc('initialize', {});
	await C(s, { action: 'screenshot' });
	await C(s, { action: 'left_click', window_id: '0x1', coordinate: [10, 10] });
	const c1 = s.calls().filter(c => c.method === 'click').at(-1)?.params;
	ok(c1 && c1.coordinate[0] === 120 && c1.coordinate[1] === 70 && c1.window_id === undefined, `F8 screen picture + window_id: click ${JSON.stringify(c1)}`);
	const job = (await C(s, { action: 'run_plan', window_id: '0x1', steps: [{ action: 'left_click', coordinate: [30, 180] }] })).j;
	await until(s, job.job); await C(s, { action: 'screenshot' });
	await C(s, { action: 'run_status', job: job.job });
	await C(s, { action: 'left_click', window_id: '0x1', coordinate: [10, 10] });
	const c2 = s.calls().filter(c => c.method === 'click').at(-1)?.params;
	ok(c2 && c2.coordinate[0] === 10 && c2.coordinate[1] === 10 && c2.window_id === '0x1', `F8 job status picture sets the coordinate space: click ${JSON.stringify(c2)}`);
	s.end();
}

// F9: non-numbers never become (0,0) input.
{
	const s = server({}); await s.rpc('initialize', {}); await map(s);
	const bads = [
		await C(s, { action: 'left_click', coordinate: ['a', null] }),
		await C(s, { action: 'left_click', coordinate: [null, 5] }),
		await C(s, { action: 'batch', window_id: '0x1', check: false, steps: [{ action: 'takeover_start', screenshot: false }, { action: 'left_click_drag', start_coordinate: [1, 'x'], coordinate: [5, 5] }] }),
		await C(s, { action: 'batch', window_id: '0x1', check: false, steps: [{ action: 'takeover_start', screenshot: false }, { action: 'left_click_drag', cell_rect: [15, 0, 4, 1] }] }),
		await C(s, { action: 'batch', window_id: '0x1', check: false, steps: [{ action: 'takeover_start', screenshot: false }, { action: 'left_click_drag', cell_rect: [1, 1, 1, 1], drag_inset_px: 'big' }] }),
		await C(s, { action: 'map_canvas', window_id: '0x2', canvas: [null, 0, 100, 100], grid: [10, 10] }),
		await C(s, { action: 'map_canvas', window_id: '0x2', canvas: [0, 0, 100, 100], grid: ['ten', 10] })];
	const sent = s.calls().filter(c => /^(click|real_)/.test(c.method));
	ok(bads.every(b => b.err) && sent.length === 0, `F9 bad numbers refused: ${bads.map(b => (b.err ? 'err' : 'ran') + ':' + String(b.j).slice(0, 40)).join(' | ')}; input sent: ${sent.length}`);
	s.end();
}

// P2: layout_side_by_side is refused while a job runs.
{
	const s = server({ FAKE_DELAY_MS: '40' }); await s.rpc('initialize', {});
	const job = (await C(s, { action: 'run_plan', window_id: '0x1', steps: [{ action: 'wait_for', text: 'never', timeout_ms: 3000 }] })).j;
	await sleep(300);
	const l = await s.tool('layout_side_by_side', { reference_path: '/nonexistent.png' });
	ok(l.err && /job/.test(l.j), `P2 layout refused during a job: ${String(l.j).slice(0, 80)}`);
	await C(s, { action: 'run_stop', job: job.job }); s.end();
}

// P8: expect without a mapped canvas, or with check:false, or a colour without rects, is an error before any input.
{
	const s = server({}); await s.rpc('initialize', {});
	const a = await C(s, { action: 'batch', window_id: '0x9', steps: [{ action: 'takeover_start', screenshot: false }, { action: 'left_click', coordinate: OK, expect: { cell_rect: [1, 1, 1, 1], color: RED } }] });
	await map(s);
	const b = await C(s, { action: 'batch', window_id: '0x1', check: false, steps: [{ action: 'takeover_start', screenshot: false }, { action: 'left_click', coordinate: OK, expect: { cell_rect: [1, 1, 1, 1], color: RED } }] });
	const c = await C(s, { action: 'batch', window_id: '0x1', steps: [{ action: 'takeover_start', screenshot: false }, { action: 'left_click', coordinate: OK, expect: { color: RED } }] });
	ok(a.err && b.err && c.err && inputs(s).length === 0, `P8 expect errors: ${[a, b, c].map(x => String(x.j).slice(0, 50)).join(' | ')}; inputs ${inputs(s).length}`);
	s.end();
}

// P10: with 8 px cells a 1-cell rectangle-select drag keeps at least 6 px (inset 0.5); 10 px cells keep the 2 px inset.
{
	const s = server({}); await s.rpc('initialize', {});
	await C(s, { action: 'map_canvas', window_id: '0x1', canvas: [50, 40, 160, 120], grid: [20, 15] });
	await C(s, { action: 'batch', window_id: '0x1', check: false, screenshot: false, steps: [{ action: 'takeover_start', screenshot: false }, { action: 'left_click_drag', cell_rect: [1, 1, 1, 1] }] });
	const d = s.calls().filter(c => c.method === 'real_drag').at(-1)?.params, len = d ? d.coordinate[0] - d.start_coordinate[0] : 0;
	await map(s);
	await C(s, { action: 'batch', window_id: '0x1', check: false, screenshot: false, steps: [{ action: 'left_click_drag', cell_rect: [1, 1, 1, 1] }] });
	const d2 = s.calls().filter(c => c.method === 'real_drag').at(-1)?.params, len2 = d2 ? d2.coordinate[0] - d2.start_coordinate[0] : 0;
	ok(len >= 6 && len2 === 6, `P10 1-cell drag length: ${len} px at 8 px cells, ${len2} px at 10 px cells`);
	s.end();
}

// P7: record_mistake needs a lesson, keeps it on one line, capped, and keeps the newest 40 lessons.
{
	const s = server({}); await s.rpc('initialize', {});
	const e = await s.tool('record_mistake', { lesson: '  ', app_key: 'testapp' });
	for (let i = 0; i < 45; i++) await s.tool('record_mistake', { app_key: 'testapp', lesson: i === 44 ? 'line one\nLessons:\nline two ' + 'x'.repeat(400) : `lesson ${i}` });
	const f = readFileSync(`${tmp}/knowledge/sites/testapp.md`, 'utf8'), les = f.split(/\nLessons:\n/)[1].split('\n').filter(Boolean);
	ok(e.err && les.length === 40 && (f.match(/Lessons:/g) ?? []).length === 1 && /lesson 5\b/.test(f) && !/lesson 4\b/.test(f) && les.at(-1).length < 360 && /line one line two/.test(les.at(-1)), `P7 lessons: empty refused ${!!e.err}, ${les.length} kept, last ${les.at(-1)?.length} chars`);
	s.end();
}

// F11 (Kestrel, live run): the first checked step compares with a picture taken right before it, not one from before
// the takeover: a brush outline the takeover leaves on the canvas is not a wrong change.
{
	const s = server({ FAKE_OUTLINE: '1' }); await s.rpc('initialize', {}); await map(s);
	const r = await C(s, { action: 'batch', window_id: '0x1', steps: [{ action: 'takeover_start', screenshot: false }, ...paint([1, 1, 2, 2], RED), ...paint([4, 1, 2, 2], RED)] });
	ok(Array.isArray(r.j) && r.j.every(x => x.ok), `F11 batch after takeover with a brush outline: ${JSON.stringify(r.j)?.slice(0, 200)}`);
	s.end();
	const s2 = server({ FAKE_OUTLINE: '1' }); await s2.rpc('initialize', {}); await map(s2);
	const job = (await C(s2, { action: 'paint_plan', window_id: '0x1', plan, recipe })).j;
	const d = await until(s2, job.job);
	ok(d.j.state === 'done', `F11 paint job start with a brush outline: ${d.j.state} ${JSON.stringify(d.j.stop ?? null).slice(0, 160)}`);
	s2.end();
}

// F12 (Kestrel, live run): the brush outline at the real pointer moves with every drag; the check tolerates it around
// the pointer positions (before, start, end), also when the position before is unknown after a takeover, and stays
// strict elsewhere (ring 19 px on 10 px cells = Photopea's 11 px ring on 8.3 px cells: it reaches past the selection band). A pencil recipe (cell_line) paints rows far apart, so the outline leaves the allowed region.
{
	const pencil = { color_steps: [{ action: 'type', text: '{hex}' }], rect_steps: [{ action: 'left_click_drag', cell_line: '{cell_rect}' }] };
	const rows = { grid: [16, 12], colours: [{ hex: '#c82828', rects: [[1, 1, 3, 1], [9, 4, 3, 1], [2, 8, 4, 1], [12, 10, 1, 1]] }] };
	const s = server({ FAKE_MOUSE_OUTLINE: '19', FAKE_MOUSE_START: '150,120', FAKE_PENCIL: '1' }); await s.rpc('initialize', {}); await map(s);
	const job = (await C(s, { action: 'paint_plan', window_id: '0x1', plan: rows, recipe: pencil })).j;
	const d = await until(s, job.job);
	ok(d.j.state === 'done', `F12 pencil rows with a moving brush outline: ${d.j.state} ${JSON.stringify(d.j.stop ?? null).slice(0, 200)}`);
	s.end();
	const s2 = server({ FAKE_MOUSE_OUTLINE: '19', FAKE_MOUSE_START: '150,120', FAKE_BAD_FILL: '2' }); await s2.rpc('initialize', {}); await map(s2);
	const r = await C(s2, { action: 'batch', window_id: '0x1', steps: [{ action: 'takeover_start', screenshot: false }, ...paint([1, 1, 2, 2], RED), ...paint([4, 1, 2, 2], RED)] });
	ok(r.j.at?.(-1)?.status === 'unexpected_change', `F12 still strict: a fill over the whole canvas is caught: ${JSON.stringify(r.j.at?.(-1))?.slice(0, 120)}`);
	s2.end();
}

// F10: the descriptions do not claim password managers / credentials / Windows Security are always refused.
{
	const s = server({}); const init = await s.rpc('initialize', {}); const tl = await s.rpc('tools/list', {});
	const all = JSON.stringify(tl.result) + init.result.instructions;
	ok(!/password managers, credential and UAC prompts and Windows Security are refused/.test(all) && !/never controlled: terminals, security, password apps/.test(all) && /shield/.test(all), 'F10 descriptions follow the protection shield');
	s.end();
}

rmSync(tmp, { recursive: true, force: true });
console.log(fails ? `${fails} FAILED` : 'all passed'); process.exit(fails ? 1 : 0);

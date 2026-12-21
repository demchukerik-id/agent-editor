#!/usr/bin/env node
// run_plan end to end through the real MCP server, against tests/unit/fake_daemon.mjs (no real mouse, keyboard or
// Windows): a plan whose waits (change, text, title, gone) all come -> done with wait times; a wait that never comes ->
// wait_timeout with details, then run_resume past it; run_status while waiting, other input refused, run_stop; 5 clicks
// that change nothing -> no_progress. Usage: node tests/unit/run_plan_test.mjs
import { spawn } from 'node:child_process';
import { mkdtempSync, mkdirSync, writeFileSync, chmodSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
const here = new URL('.', import.meta.url).pathname, tmp = mkdtempSync(`${tmpdir()}/runplan-`);
const exe = `${tmp}/tools/desktop-agent/DesktopAgent.exe`; mkdirSync(`${tmp}/tools/desktop-agent`, { recursive: true });
writeFileSync(exe, `#!/bin/sh\nexec node ${here}fake_daemon.mjs "$@"\n`); chmodSync(exe, 0o755);
let fails = 0; const ok = (c, what) => { console.log(`${c ? 'PASS' : 'FAIL'} ${what}`); if (!c) fails++; };
const sleep = ms => new Promise(r => setTimeout(r, ms));

function server(env = {}) {
	const srv = spawn('node', [`${here}../../server/index.mjs`], { env: { ...process.env, DESKTOP_AGENT_EXE: exe, DESKTOP_AGENT_PICTURES: `${tmp}/pics`, AGENT_NAME: 'RunPlanTest', ...env }, stdio: ['pipe', 'pipe', 'inherit'] });
	let buf = '', id = 0; const wait = new Map();
	srv.stdout.on('data', d => { buf += d; let i; while ((i = buf.indexOf('\n')) >= 0) { const m = JSON.parse(buf.slice(0, i)); buf = buf.slice(i + 1); wait.get(m.id)?.(m); } });
	const rpc = (method, params) => new Promise(r => { const n = ++id; wait.set(n, r); srv.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: n, method, params }) + '\n'); });
	const tool = async (name, args) => { const r = (await rpc('tools/call', { name, arguments: args })).result; return { j: (() => { try { return JSON.parse(r.content[0].text); } catch { return r.content[0].text; } })(), content: r.content, err: r.isError }; };
	return { rpc, tool, end: () => srv.stdin.end() };
}
const computer = (s, a) => s.tool('computer', a);
async function until(s, job, states = ['done', 'stopped', 'failed'], ms = 30000) {
	const t = Date.now(); let r;
	while (Date.now() - t < ms) { r = await computer(s, { action: 'run_status', job }); if (states.includes(r.j.state)) return r; await sleep(100); }
	return r;
}
const hasImage = r => r.content.some(c => c.type === 'image');

// 1. Every wait comes: open the dialog (picture change), its text and title, then Save and the dialog is gone.
{
	const s = server(); await s.rpc('initialize', {});
	const t0 = Date.now();
	const job = (await computer(s, { action: 'run_plan', window_id: '0x1', steps: [
		{ action: 'left_click', coordinate: [250, 20], wait_for: { change: true } },
		{ action: 'wait_for', text: 'save as' },
		{ action: 'wait_for', title: 'Save As', timeout_ms: 2000 },
		{ action: 'left_click', coordinate: [255, 65], wait_for: { gone: 'Save As' } }] })).j;
	ok(job.state === 'running' && job.steps === 4 && job.waits === 4 && Date.now() - t0 < 1000, `run_plan returns a job at once: ${JSON.stringify(job).slice(0, 120)}`);
	const r = await until(s, job.job);
	const w = r.j.waits ?? [];
	ok(r.j.state === 'done' && w.length === 4 && w[0].what === 'change' && w[0].s >= 0.25 && w[3].what === 'gone "Save As"' && w[3].s >= 0.25, `done with wait times: ${JSON.stringify(w)}`);
	ok(/^done: 4 steps in [\d.]+ s; waited for change [\d.]+ s, text "save as" [\d.]+ s, title "Save As" [\d.]+ s, gone "Save As" [\d.]+ s$/.test(r.j.summary) && hasImage(r), `summary line and final picture: ${r.j.summary}`);
	const bad = await computer(s, { action: 'run_plan', window_id: '0x1', steps: [{ action: 'wait_for', text: 'x', gone: 'y' }] });
	const bad2 = await computer(s, { action: 'run_plan', steps: [{ action: 'wait_for', text: 'x' }] });
	ok(bad.err && /exactly one/.test(bad.j) && bad2.err && /window_id/.test(bad2.j), `bad waits are refused at once: ${String(bad.j).slice(0, 60)} | ${String(bad2.j).slice(0, 60)}`);
	s.end();
}

// 2. A wait that never comes: wait_timeout with what was awaited, the tree and the picture; run_resume past it.
{
	const s = server(); await s.rpc('initialize', {});
	const job = (await computer(s, { action: 'run_plan', window_id: '0x1', steps: [
		{ action: 'left_click', coordinate: [250, 20] }, { action: 'wait_for', text: 'Never there', timeout_ms: 1500 }, { action: 'wait_for', title: 'save as' }] })).j;
	const r = await until(s, job.job), st = r.j.stop ?? {};
	ok(r.j.state === 'stopped' && st.reason === 'wait_timeout' && st.at_step === 1 && st.awaited?.value === 'Never there' && st.waited_ms >= 1400 && /Save As/.test(st.tree_excerpt ?? '') && hasImage(r),
		`wait_timeout: ${JSON.stringify({ reason: st.reason, at_step: st.at_step, awaited: st.awaited, waited_ms: st.waited_ms, tree: (st.tree_excerpt ?? '').split('\n').length + ' lines' })}`);
	const res = await computer(s, { action: 'run_resume', job: job.job, start_at: 2 });
	const d = await until(s, job.job);
	ok(res.j.from_step === 2 && d.j.state === 'done' && d.j.waits.length === 1 && d.j.waits[0].what === 'title "save as"', `run_resume start_at 2 -> ${d.j.state}: ${d.j.summary}`);
	s.end();
}

// 3. run_status while it waits, other input refused, run_stop.
{
	const s = server(); await s.rpc('initialize', {});
	const job = (await computer(s, { action: 'run_plan', window_id: '0x1', steps: [
		{ action: 'left_click', coordinate: [250, 20], wait_for: { text: 'save as' } }, { action: 'wait_for', gone: 'Open dialog', timeout_ms: 20000 }, { action: 'left_click', coordinate: [255, 65] }] })).j;
	await sleep(1800);
	const r = await computer(s, { action: 'run_status', job: job.job });
	const other = await computer(s, { action: 'left_click', coordinate: [10, 10] });
	const act = await s.tool('act', { window_id: '0x1', snapshot_id: 's1', actions: [{ op: 'invoke', element: 2 }] });
	ok(r.j.state === 'running' && r.j.steps.at === 1 && r.j.steps.total === 3 && /^wait_for gone "Open dialog" \([\d.]+ s\)$/.test(r.j.current) && r.j.waits.length === 1, `status while running: ${JSON.stringify(r.j)}`);
	ok(other.err && /run job .* run_status and run_stop/.test(other.j) && act.err && /run job/.test(act.j), `other input is refused while the plan runs: ${String(other.j).slice(0, 90)}`);
	const t = Date.now(); await computer(s, { action: 'run_stop', job: job.job });
	const st = await until(s, job.job, ['stopped', 'done', 'failed'], 5000);
	ok(st.j.state === 'stopped' && st.j.stop?.reason === 'run_stop' && st.j.stop.at_step === 1 && Date.now() - t < 2000, `run_stop: ${st.j.state} (${st.j.stop?.reason}) at step ${st.j.stop?.at_step} in ${Date.now() - t} ms`);
	const ps = await computer(s, { action: 'paint_status', job: job.job });
	ok(ps.j.kind === 'run' && ps.j.state === 'stopped', 'paint_status reads a run job too (one job table)');
	s.end();
}

// 4. Five clicks that change nothing: no_progress.
{
	const s = server(); await s.rpc('initialize', {});
	const job = (await computer(s, { action: 'run_plan', window_id: '0x1', steps: [10, 20, 30, 40, 50].map(x => ({ action: 'left_click', coordinate: [x, 180] })) })).j;
	const r = await until(s, job.job);
	ok(r.j.state === 'stopped' && r.j.stop?.reason === 'no_progress', `no_progress: ${JSON.stringify(r.j.stop)}`);
	s.end();
}

rmSync(tmp, { recursive: true, force: true });
console.log(fails ? `${fails} FAILED` : 'all passed'); process.exit(fails ? 1 : 0);

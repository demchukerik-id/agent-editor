#!/usr/bin/env node
// The automatic change check end to end through the real MCP server, against tests/unit/fake_daemon.mjs (no real
// mouse, keyboard or Windows). Paints two rectangles; a bad fill must stop the batch at that step.
// Usage: node tests/unit/batch_check_test.mjs
import { spawn } from 'node:child_process';
import { mkdtempSync, mkdirSync, writeFileSync, chmodSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
const here = new URL('.', import.meta.url).pathname, tmp = mkdtempSync(`${tmpdir()}/batchcheck-`);
const exe = `${tmp}/tools/desktop-agent/DesktopAgent.exe`; mkdirSync(`${tmp}/tools/desktop-agent`, { recursive: true });
writeFileSync(exe, `#!/bin/sh\nexec node ${here}fake_daemon.mjs "$@"\n`); chmodSync(exe, 0o755);
let fails = 0; const ok = (c, what) => { console.log(`${c ? 'PASS' : 'FAIL'} ${what}`); if (!c) fails++; };

async function run(bad, steps) {
	const srv = spawn('node', [`${here}../../server/index.mjs`], { env: { ...process.env, DESKTOP_AGENT_EXE: exe, DESKTOP_AGENT_PICTURES: `${tmp}/pics`, AGENT_NAME: 'CheckTest', FAKE_UNSTICK: String(globalThis.unstick ?? 0), FAKE_BAD_FILL: String(bad) }, stdio: ['pipe', 'pipe', 'inherit'] });
	let buf = '', id = 0; const wait = new Map();
	srv.stdout.on('data', d => { buf += d; let i; while ((i = buf.indexOf('\n')) >= 0) { const m = JSON.parse(buf.slice(0, i)); buf = buf.slice(i + 1); wait.get(m.id)?.(m); } });
	const rpc = (method, params) => new Promise(r => { const n = ++id; wait.set(n, r); srv.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: n, method, params }) + '\n'); });
	const tool = async (name, args) => (await rpc('tools/call', { name, arguments: args })).result;
	await rpc('initialize', {});
	const map = await tool('computer', { action: 'map_canvas', window_id: '0x1', canvas: [50, 40, 160, 120], grid: [16, 12] });
	const t = performance.now(), r = await tool('computer', { action: 'batch', window_id: '0x1', steps });
	srv.stdin.end();
	return { map: JSON.parse(map.content[0].text), summary: JSON.parse(r.content[0].text), content: r.content, ms: Math.round(performance.now() - t), err: r.isError };
}
const OK = [280, 190], RED = '#c82828', VIS = '#1e1e28';
const paint = (rect, color, expect = true) => [{ action: 'type', text: color }, { action: 'left_click_drag', cell_rect: rect }, { action: 'left_click', coordinate: OK, ...(expect ? { expect: { cell_rect: rect, color } } : {}) }];
const steps = [{ action: 'takeover_start', screenshot: false }, ...paint([4, 2, 9, 3], RED), ...paint([6, 5, 6, 2], VIS), ...paint([4, 7, 9, 3], RED)];

let g = await run(0, steps);
ok(g.map.status === 'mapped' && g.map.cell_px[0] === 10, `map_canvas: ${JSON.stringify(g.map)}`);
const checks = g.summary.filter(s => s.check);
ok(g.summary.every(s => s.ok) && checks.length === 6 && g.content.some(c => c.type === 'image'), `good drawing: ${g.summary.length} steps all ok, ${checks.length} checks, picture returned (${g.ms} ms, ${Math.round(g.ms / 3)} ms per rectangle)`);
console.log('  checks:', JSON.stringify(checks.map(s => s.check)));

let b = await run(2, steps);
const bad = b.summary.at(-1);
ok(bad.status === 'unexpected_change' && bad.step === 6 && b.summary.length === 7 && b.content.some(c => c.type === 'image'), `fill over the whole canvas stops the batch at step ${bad.step}: ${bad.reason}`);

const steps2 = [{ action: 'takeover_start', screenshot: false }, ...paint([4, 2, 9, 3], RED, false), ...paint([6, 5, 6, 2], VIS, false), ...paint([4, 7, 9, 3], RED, false)];
let c = await run(1, steps2);
const bad2 = c.summary.at(-1);
ok(bad2.status === 'unexpected_change' && bad2.step === 5, `a bad fill without expect is caught at the next drag (step ${bad2.step}): ${bad2.reason}`);

const steps3 = [{ action: 'takeover_start', screenshot: false }, { action: 'type', text: VIS }, { action: 'left_click_drag', cell_rect: [4, 2, 9, 3] }, { action: 'left_click', coordinate: OK, expect: { cell_rect: [4, 2, 9, 3], color: RED } }];
let d = await run(0, steps3);
ok(d.summary.at(-1).status === 'unexpected_change' && /expected region/.test(d.summary.at(-1).reason), `wrong colour stops the batch: ${d.summary.at(-1).reason}`);

globalThis.unstick = 2; let u = await run(0, steps); globalThis.unstick = 0;
const bu = u.summary.find(x => x.status === 'unexpected_change');
ok(bu && /did not stay|are gone/.test(bu.reason), `a fill that vanishes after a moment is caught: ${bu?.reason}`);

rmSync(tmp, { recursive: true, force: true });
console.log(fails ? `${fails} FAILED` : 'all passed'); process.exit(fails ? 1 : 0);

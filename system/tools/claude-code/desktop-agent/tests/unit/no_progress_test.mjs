#!/usr/bin/env node
// The no-progress detector through the real MCP server against tests/unit/fake_daemon.mjs (no real input): 4 clicks
// that change nothing, then a picture -> no_progress; the same point clicked 3 times -> no_progress; a click that
// changes the picture -> nothing. Usage: node tests/unit/no_progress_test.mjs
import { spawn } from 'node:child_process';
import { mkdtempSync, mkdirSync, writeFileSync, chmodSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
const here = new URL('.', import.meta.url).pathname, tmp = mkdtempSync(`${tmpdir()}/noprogress-`);
const exe = `${tmp}/tools/desktop-agent/DesktopAgent.exe`; mkdirSync(`${tmp}/tools/desktop-agent`, { recursive: true });
writeFileSync(exe, `#!/bin/sh\nexec node ${here}fake_daemon.mjs "$@"\n`); chmodSync(exe, 0o755);
const srv = spawn('node', [`${here}../../server/index.mjs`], { env: { ...process.env, DESKTOP_AGENT_EXE: exe, DESKTOP_AGENT_PICTURES: `${tmp}/pics`, AGENT_NAME: 'NoProgressTest' }, stdio: ['pipe', 'pipe', 'inherit'] });
let buf = '', id = 0; const wait = new Map();
srv.stdout.on('data', d => { buf += d; let i; while ((i = buf.indexOf('\n')) >= 0) { const m = JSON.parse(buf.slice(0, i)); buf = buf.slice(i + 1); wait.get(m.id)?.(m); } });
const rpc = (method, params) => new Promise(r => { const n = ++id; wait.set(n, r); srv.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: n, method, params }) + '\n'); });
const tool = async a => ((await rpc('tools/call', { name: 'computer', arguments: a })).result.content ?? []).map(c => c.text ?? '').join(' ');
let fails = 0; const ok = (c, w) => { console.log(`${c ? 'PASS' : 'FAIL'} ${w}`); if (!c) fails++; };
await rpc('initialize', {});
await tool({ action: 'screenshot' });
for (const x of [10, 30, 50, 70]) await tool({ action: 'left_click', coordinate: [x, 10] });
const t1 = await tool({ action: 'screenshot' });
ok(/no_progress: 4 input actions changed nothing/.test(t1), '4 clicks that change nothing are reported');
await tool({ action: 'left_click', coordinate: [100, 100] }); await tool({ action: 'left_click', coordinate: [102, 101] });
const t2 = await tool({ action: 'left_click', coordinate: [101, 100] });
ok(/no_progress: the same point was clicked 3 times/.test(t2), 'the same point clicked 3 times is reported');
await tool({ action: 'screenshot' });
await tool({ action: 'takeover_start', screenshot: false });
await tool({ action: 'type', text: '#c82828' }); await tool({ action: 'left_click_drag', start_coordinate: [55, 45], coordinate: [95, 75] });
await tool({ action: 'left_click', coordinate: [280, 190] }); await tool({ action: 'left_click', coordinate: [10, 10] });
const t3 = await tool({ action: 'screenshot' });
ok(!/no_progress/.test(t3), 'actions that changed the picture are not reported');
srv.stdin.end(); rmSync(tmp, { recursive: true, force: true });
console.log(fails ? `${fails} FAILED` : 'all passed'); setTimeout(() => process.exit(fails ? 1 : 0), 200);

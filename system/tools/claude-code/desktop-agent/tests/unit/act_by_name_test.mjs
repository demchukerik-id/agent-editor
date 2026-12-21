#!/usr/bin/env node
// act by control name and app_name (no read first), through the real MCP server against tests/unit/fake_daemon.mjs (no
// real mouse, keyboard or Windows): an exact name wins over a partial one, an ambiguous or missing name presses nothing
// and lists the controls, app_name finds the window, element numbers and the missing-snapshot error work as before.
// SERVER_FILE=<path> tests another server file (default ../../server/index.mjs). Usage: node tests/unit/act_by_name_test.mjs
import { spawn } from 'node:child_process';
import { mkdtempSync, mkdirSync, writeFileSync, chmodSync, rmSync, readFileSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
const here = new URL('.', import.meta.url).pathname, tmp = mkdtempSync(`${tmpdir()}/actname-`);
const SERVER = process.env.SERVER_FILE ? resolve(process.env.SERVER_FILE) : `${here}../../server/index.mjs`;
const exe = `${tmp}/tools/desktop-agent/DesktopAgent.exe`; mkdirSync(`${tmp}/tools/desktop-agent`, { recursive: true });
writeFileSync(exe, `#!/bin/sh\nexec node ${here}fake_daemon.mjs "$@"\n`); chmodSync(exe, 0o755);
const stubs = `${tmp}/bin`; mkdirSync(stubs);   // never the real editor-open / editor-browser
for (const c of ['editor-open', 'editor-browser']) { writeFileSync(`${stubs}/${c}`, '#!/bin/sh\nexit 1\n'); chmodSync(`${stubs}/${c}`, 0o755); }
let fails = 0; const ok = (c, what) => { console.log(`${c ? 'PASS' : 'FAIL'} ${what}`); if (!c) fails++; };
let n = 0;
function server(env = {}) {
	const log = `${tmp}/log-${++n}.jsonl`;
	const srv = spawn('node', [SERVER], { env: { ...process.env, DESKTOP_AGENT_EXE: exe, DESKTOP_AGENT_PICTURES: `${tmp}/pics-${n}`, DESKTOP_AGENT_KNOWLEDGE: `${tmp}/knowledge/`, AGENT_NAME: 'NameTest', FAKE_LOG: log, FAKE_TREE: TREE, FAKE_WINDOWS: JSON.stringify(WINDOWS), ...env, PATH: `${stubs}:${process.env.PATH}` }, stdio: ['pipe', 'pipe', 'inherit'] });
	let buf = '', id = 0; const wait = new Map();
	srv.stdout.on('data', d => { buf += d; let i; while ((i = buf.indexOf('\n')) >= 0) { const m = JSON.parse(buf.slice(0, i)); buf = buf.slice(i + 1); wait.get(m.id)?.(m); } });
	const rpc = (method, params) => new Promise(r => { const k = ++id; wait.set(k, r); srv.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: k, method, params }) + '\n'); });
	const tool = async (name, args) => { const r = (await rpc('tools/call', { name, arguments: args })).result; const t = r.content?.[0]?.text ?? ''; return { j: (() => { try { return JSON.parse(t); } catch { return t; } })(), t, err: !!r.isError }; };
	const calls = () => existsSync(log) ? readFileSync(log, 'utf8').trim().split('\n').map(l => JSON.parse(l)) : [];
	return { rpc, tool, calls, acts: () => calls().filter(c => c.method === 'act'), reads: () => calls().filter(c => c.method === 'get_window_state'), end: () => srv.stdin.end() };
}
// The window the tests press in. [4] is the only exact "Save"; "Save As" and "Save all" also contain it. Two "Delete"
// buttons. [9] has a name but nothing to press. [10] is a text box with a value after its name. [12] is disabled.
const TREE = [
	'[1] Window "Editor"',
	'  [2] Pane "Toolbar"',
	'    [3] Button "Save As" {invoke} @10,10,40,20',
	'    [4] Button "Save" #saveBtn {invoke} @60,10,40,20',
	'    [5] Button "Save all" {invoke} @110,10,40,20',
	'    [6] Button "Delete" {invoke} @160,10,40,20',
	'    [7] Button "Delete" {invoke} @210,10,40,20',
	'    [8] CheckBox "Word wrap" {toggle} state=Off @260,10,40,20',
	'    [9] Text "Status: ready" @10,40,80,12',
	'    [10] Edit "File name" #name {value} value="notes.txt" @10,60,120,20',
	'    [11] Hyperlink "Open settings" {invoke} @10,90,80,12',
	'    [12] Button "Export" {invoke} disabled @140,90,40,20',
].join('\n');
const WINDOWS = [
	{ window_id: '0x9', window_title: 'Mail', app: 'mailer', foreground: false, minimized: false, policy: 'allowed' },
	{ window_id: '0x7', window_title: 'notes.txt - Editor', app: 'editor', foreground: false, minimized: true, policy: 'allowed' },
	{ window_id: '0x1', window_title: 'draft.txt - Editor', app: 'editor', foreground: false, minimized: false, policy: 'allowed' },
];
const readsBefore = (s, k = 0) => { let acts = 0, reads = 0; for (const c of s.calls()) { if (c.method === 'act' && acts++ === k) break; if (c.method === 'get_window_state') reads++; } return reads; };   // reads after a press (what appeared) do not count
const step = (s, i = 0, k = 0) => s.acts()[k]?.params.actions?.[i];
const start = async env => { const s = server(env); await s.rpc('initialize', {}); return s; };

// 1. Exact name wins over partial: "Save" is [4], not "Save As" [3] or "Save all" [5]; case and spaces do not matter.
{
	const s = await start();
	const r = await s.tool('act', { window_id: '0x1', actions: [{ op: 'invoke', name: 'Save' }] });
	const a = s.acts()[0]?.params;
	ok(!r.err && s.acts().length === 1 && step(s)?.element === 4 && step(s)?.name === undefined, `exact "Save" presses [4]: sent ${JSON.stringify(a?.actions)}; reply ${r.t.slice(0, 80)}`);
	ok(readsBefore(s) === 1 && s.reads()[0].params.window_id === '0x1' && a?.snapshot_id && a.window_id === '0x1', `one read by the server before the press, its snapshot_id goes to act: reads ${readsBefore(s)}, snapshot ${a?.snapshot_id}`);
	await s.tool('act', { window_id: '0x1', actions: [{ op: 'invoke', name: '  save ' }] });
	ok(step(s, 0, 1)?.element === 4, `"  save " (case, spaces) presses [4]: ${JSON.stringify(step(s, 0, 1))}`);
	s.end();
}

// 2. A partial name that fits one control presses it; other fields of the step are kept.
{
	const s = await start();
	const r = await s.tool('act', { window_id: '0x1', actions: [{ op: 'invoke', name: 'settings', label: 'Open the settings' }, { op: 'toggle', name: 'word wrap' }, { op: 'set_value', name: 'File name', value: 'a.txt' }] });
	const a = s.acts()[0]?.params.actions ?? [];
	ok(!r.err && a[0]?.element === 11 && a[0]?.label === 'Open the settings' && a[1]?.element === 8 && a[1]?.op === 'toggle' && a[2]?.element === 10 && a[2]?.value === 'a.txt', `partial "settings" -> [11], "word wrap" -> [8], "File name" -> [10]: ${JSON.stringify(a)}`);
	s.end();
}

// 3. Ambiguous: two exact "Delete", and "Sav" inside three names. Nothing is pressed, the candidates are listed.
{
	const s = await start();
	const r = await s.tool('act', { window_id: '0x1', actions: [{ op: 'invoke', name: 'Delete' }] });
	ok(r.err && s.acts().length === 0 && /\[6\]/.test(r.t) && /\[7\]/.test(r.t) && /nothing was done/.test(r.t), `two "Delete": error, no act, both listed: ${r.t.replace(/\n/g, ' | ').slice(0, 200)}`);
	const r2 = await s.tool('act', { window_id: '0x1', actions: [{ op: 'invoke', name: 'Sav' }] });
	ok(r2.err && s.acts().length === 0 && [3, 4, 5].every(k => r2.t.includes(`[${k}]`)), `partial "Sav" fits three: error, no act, [3] [4] [5] listed: ${r2.t.replace(/\n/g, ' | ').slice(0, 200)}`);
	// one ambiguous step stops the whole batch, also when an earlier step was fine
	const r3 = await s.tool('act', { window_id: '0x1', actions: [{ op: 'invoke', name: 'Save' }, { op: 'invoke', name: 'Delete' }] });
	ok(r3.err && s.acts().length === 0, `batch with one ambiguous name sends no step at all: acts ${s.acts().length}`);
	s.end();
}

// 4. Missing name: nothing is pressed, the reply lists the controls that can be pressed (not the plain text [9]).
{
	const s = await start();
	const r = await s.tool('act', { window_id: '0x1', actions: [{ op: 'invoke', name: 'Print' }] });
	ok(r.err && s.acts().length === 0 && /no control named "Print"/.test(r.t) && /\[4\] Button "Save"/.test(r.t) && !/\[9\]/.test(r.t), `missing "Print": error, no act, controls listed: ${r.t.replace(/\n/g, ' | ').slice(0, 160)}`);
	// a name that only a control without any action carries is not a target
	const r2 = await s.tool('act', { window_id: '0x1', actions: [{ op: 'invoke', name: 'Status: ready' }] });
	ok(r2.err && s.acts().length === 0, `"Status: ready" (text, nothing to press) is not pressed: acts ${s.acts().length}`);
	s.end();
}

// 5. app_name resolves the window: the one in front, else the first that is not minimized, else the first match.
{
	const s = await start();
	const r = await s.tool('act', { app_name: 'editor', actions: [{ op: 'invoke', name: 'Save' }] });
	const lw = s.calls().find(c => c.method === 'list_windows');
	ok(!r.err && lw?.params.app_name === 'editor' && s.reads()[0]?.params.window_id === '0x1' && s.acts()[0]?.params.window_id === '0x1' && step(s)?.element === 4, `app_name "editor" -> window 0x1 (0x7 is minimized): read ${s.reads()[0]?.params.window_id}, act ${s.acts()[0]?.params.window_id}`);
	s.end();
	const front = WINDOWS.map(w => ({ ...w, foreground: w.window_id === '0x7', minimized: false }));
	const s2 = await start({ FAKE_WINDOWS: JSON.stringify(front) });
	await s2.tool('act', { app_name: 'editor', actions: [{ op: 'invoke', name: 'Save' }] });
	ok(s2.acts()[0]?.params.window_id === '0x7', `app_name prefers the window in front: act ${s2.acts()[0]?.params.window_id}`);
	const readsThen = s2.reads().length;
	const r3 = await s2.tool('act', { app_name: 'nosuchapp', actions: [{ op: 'invoke', name: 'Save' }] });
	ok(r3.err && /no open window matches "nosuchapp"/.test(r3.t) && s2.acts().length === 1 && s2.reads().length === readsThen, `unknown app_name: error, no read, no act: ${r3.t.slice(0, 80)}`);
	// window_id wins over app_name (no window lookup)
	const before = s2.calls().filter(c => c.method === 'list_windows').length;
	await s2.tool('act', { window_id: '0x1', app_name: 'mailer', actions: [{ op: 'invoke', name: 'Save' }] });
	ok(s2.acts()[1]?.params.window_id === '0x1' && s2.calls().filter(c => c.method === 'list_windows').length === before, `window_id given: app_name is not looked up: act ${s2.acts()[1]?.params.window_id}`);
	s2.end();
}

// 6. Element numbers still work: read, then act with snapshot_id and a number; no second read, the number is untouched.
{
	const s = await start();
	const st = await s.tool('get_window_state', { window_id: '0x1', include_picture: false });
	const sid = / snapshot (\S+) /.exec(st.t)?.[1];   // reply head: app · "title" · snapshot s12 · 12 elements
	const r = await s.tool('act', { window_id: '0x1', snapshot_id: sid, actions: [{ op: 'invoke', element: 6 }] });
	ok(!r.err && sid && s.reads().length === 1 && s.acts()[0]?.params.snapshot_id === sid && step(s)?.element === 6, `number [6] with snapshot ${sid}: reads ${s.reads().length}, sent ${JSON.stringify(step(s))}`);
	// the latest snapshot of the window is filled in when snapshot_id is left out, '#7' means 7
	await s.tool('act', { window_id: '0x1', actions: [{ op: 'click', element: '#7' }] });
	ok(s.reads().length === 1 && s.acts()[1]?.params.snapshot_id === sid && step(s, 0, 1)?.element === 7 && step(s, 0, 1)?.op === 'invoke', `no snapshot_id after a read: the last one is used: ${JSON.stringify(s.acts()[1]?.params).slice(0, 160)}`);
	// a step with both a number and a name uses the number (no read, no lookup)
	await s.tool('act', { window_id: '0x1', snapshot_id: sid, actions: [{ op: 'invoke', element: 5, name: 'Delete' }] });
	ok(s.reads().length === 1 && step(s, 0, 2)?.element === 5, `number and name together: the number is used: ${JSON.stringify(step(s, 0, 2))}`);
	// names and numbers mixed in one batch: only the named step is looked up
	await s.tool('act', { window_id: '0x1', snapshot_id: sid, actions: [{ op: 'invoke', element: 3 }, { op: 'invoke', name: 'Save' }] });
	ok(readsBefore(s, 3) === 2 && step(s, 0, 3)?.element === 3 && step(s, 1, 3)?.element === 4, `mixed batch: [3] kept, "Save" -> [4]: ${JSON.stringify(s.acts()[3]?.params.actions)}`);
	s.end();
}

// 7. No snapshot and no names: the old error, nothing is read or pressed.
{
	const s = await start();
	const r = await s.tool('act', { window_id: '0x1', actions: [{ op: 'invoke', element: 4 }] });
	ok(r.err && /snapshot_id is missing/.test(r.t) && s.acts().length === 0 && s.reads().length === 0, `number without a snapshot: ${r.t.slice(0, 70)}; acts ${s.acts().length}, reads ${s.reads().length}`);
	const r2 = await s.tool('act', { app_name: 'editor', actions: [{ op: 'invoke', element: 4 }] });
	ok(r2.err && /snapshot_id is missing/.test(r2.t) && s.acts().length === 0, `app_name with a number and no snapshot: ${r2.t.slice(0, 70)}; acts ${s.acts().length}`);
	const r3 = await s.tool('act', { window_id: '0x1', actions: [{ op: 'invoke', name: '' }] });
	ok(r3.err && s.acts().length === 0, `empty name without a snapshot: error, no act: ${r3.t.slice(0, 70)}`);
	s.end();
}

// 8. A refused read (denied window, stopped) is passed on and nothing is pressed.
{
	const s = await start({ FAKE_READ_STATUS: 'denied' });
	const r = await s.tool('act', { window_id: '0x1', actions: [{ op: 'invoke', name: 'Save' }] });
	ok(s.acts().length === 0 && /denied/.test(r.t), `read answered denied: no act, reply ${r.t.slice(0, 80)}`);
	s.end();
}

rmSync(tmp, { recursive: true, force: true });
console.log(fails ? `${fails} FAILED` : 'ALL PASS');
process.exit(fails ? 1 : 0);

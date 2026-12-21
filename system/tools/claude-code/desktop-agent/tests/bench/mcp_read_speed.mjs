#!/usr/bin/env node
// Speed check: time the read calls an agent makes before and after each step, through the real MCP server.
// Read-only: no clicks, no takeover. Usage: node tests/bench/mcp_read_speed.mjs [app filter, default explorer] [runs, default 3]
import { spawn } from 'node:child_process';
import { readFileSync } from 'node:fs';

const cfg = JSON.parse(readFileSync(`${process.env.HOME}/.claude.json`, 'utf8'));
const env = Object.values(cfg.projects ?? {}).map(p => p.mcpServers?.desktop).find(Boolean)?.env ?? cfg.mcpServers?.desktop?.env;
const srv = spawn('node', [new URL('../../server/index.mjs', import.meta.url).pathname], { env: { ...process.env, ...env, AGENT_NAME: 'SpeedTest' }, stdio: ['pipe', 'pipe', 'inherit'] });
let buf = '', id = 0; const wait = new Map();
srv.stdout.on('data', d => { buf += d; let i; while ((i = buf.indexOf('\n')) >= 0) { const m = JSON.parse(buf.slice(0, i)); buf = buf.slice(i + 1); wait.get(m.id)?.(m); } });
const rpc = (method, params) => new Promise(r => { const n = ++id; wait.set(n, r); srv.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: n, method, params }) + '\n'); });
const tool = async (name, args) => { const t = performance.now(); const m = await rpc('tools/call', { name, arguments: args }); return { ms: performance.now() - t, c: m.result?.content ?? [], err: m.result?.isError }; };

await rpc('initialize', {});
const filter = process.argv[2] ?? 'explorer', runs = Number(process.argv[3] ?? 3);
const med = a => a.sort((x, y) => x - y)[a.length >> 1];
const res = {};
const time = async (label, fn) => { const ms = []; let last; for (let i = 0; i < runs; i++) { last = await fn(); ms.push(last.ms); } res[label] = Math.round(med(ms)); return last; };

const lw = await time('list_windows', () => tool('list_windows', { app_name: filter }));
const win = JSON.parse(lw.c[0].text)?.windows?.find?.(w => !w.minimized) ?? JSON.parse(lw.c[0].text)?.[0];
const wid = win?.window_id ?? win?.id;
if (!wid) { console.log('no window for', filter, lw.c[0].text.slice(0, 300)); process.exit(1); }
await time('get_window_state_text', () => tool('get_window_state', { window_id: wid, include_picture: false }));
const gs = await time('get_window_state_pic', () => tool('get_window_state', { window_id: wid }));
const sc = await time('screenshot_full', () => tool('computer', { action: 'screenshot' }));
const img = c => c.find(x => x.type === 'image'); const kb = c => img(c) ? Math.round(img(c).data.length * 0.75 / 1024) : 0;
const dims = c => { const b = img(c) && Buffer.from(img(c).data, 'base64'); return b ? `${b.readUInt32BE(16)}x${b.readUInt32BE(20)}` : '-'; };
res.window = `${win.app ?? ''} ${wid}`; res.pic_window = `${dims(gs.c)} ${kb(gs.c)} KB`; res.pic_screen = `${dims(sc.c)} ${kb(sc.c)} KB`;
console.log(JSON.stringify(res));
srv.stdin.end(); setTimeout(() => process.exit(0), 300);

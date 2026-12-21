#!/usr/bin/env node
// The user's screen in a browser page: live (a picture stream, running only while a page shows it), and the recording to
// scrub through the last 10 minutes; lists the agents' desktop calls. Only this PC can reach it (127.0.0.1, own host name only); it reads the
// ring and the traces and changes nothing. Stops by itself after 30 minutes without an open page.
// Usage: node viewer/server.mjs [port]   (DESKTOP_AGENT_DATA = the desktop-agent data folder, else found from the profile)
import { createServer } from 'node:http';
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { execFileSync, spawn } from 'node:child_process';
import { readRing } from '../server/rewind.mjs';

const port = Number(process.argv[2] ?? 8794), here = new URL('.', import.meta.url).pathname;
const DATA = process.env.DESKTOP_AGENT_DATA || `${execFileSync('wslpath', [execFileSync('cmd.exe', ['/c', 'echo %LOCALAPPDATA%'], { cwd: '/mnt/c', stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim()]).toString().trim()}/AgentEditor/desktop-agent`;
const RING = `${DATA}/rewind`;
let lastSeen = Date.now(); setInterval(() => { if (Date.now() - lastSeen > 30 * 60e3) process.exit(0); }, 60e3);

function calls(since) {
	const out = [], dir = `${DATA}/trace`; if (!existsSync(dir)) return out;
	for (const d of readdirSync(dir).sort().slice(-2)) for (const f of readdirSync(`${dir}/${d}`)) for (const l of readFileSync(`${dir}/${d}/${f}`, 'utf8').split('\n').slice(-400)) {
		try { const e = JSON.parse(l); if (e.t >= since) out.push({ t: e.t, ms: e.ms, agent: e.agent, what: e.action ?? e.ops?.join(', ') ?? '', tool: e.tool, status: e.status }); } catch {}
	}
	return out.sort((a, b) => a.t - b.t).slice(-300);
}
function state() {
	const segments = readRing(RING); let idx = {}; try { idx = JSON.parse(readFileSync(`${RING}/index.json`, 'utf8')); } catch {}
	return { live: !!idx.live, updated: idx.updated ?? 0, bytes: segments.reduce((n, s) => n + statSync(s.path).size, 0), segments: segments.map(({ file, start, end }) => ({ file, start, end })), calls: segments.length ? calls(segments[0].start) : [] };
}
// ---- live: one ffmpeg copies the screen as JPEGs while at least one page watches; every page gets the newest picture,
// and a page that reads too slowly skips pictures instead of falling behind
const watchers = new Set(); let camera = null, ffmpeg = null;
function findFfmpeg() {   // as the recorder does: on the Windows path, else the WinGet package (it must be the Windows one: it reads the screen)
	if (process.env.VIEWER_FFMPEG) return process.env.VIEWER_FFMPEG;
	try { return execFileSync('wslpath', [execFileSync('cmd.exe', ['/c', 'where ffmpeg'], { cwd: '/mnt/c', stdio: ['ignore', 'pipe', 'ignore'] }).toString().split(/\r?\n/)[0]]).toString().trim(); } catch {}
	const root = `${DATA}/../../Microsoft/WinGet/Packages`;
	for (const d of existsSync(root) ? readdirSync(root).filter(d => /ffmpeg/i.test(d)) : []) for (const sub of readdirSync(`${root}/${d}`)) if (existsSync(`${root}/${d}/${sub}/bin/ffmpeg.exe`)) return `${root}/${d}/${sub}/bin/ffmpeg.exe`;
	return null;
}
function startCamera() {
	ffmpeg ??= findFfmpeg(); if (!ffmpeg) { for (const w of watchers) w.end(); return; }
	const own = camera = spawn(ffmpeg, ['-hide_banner', '-loglevel', 'error', '-filter_complex', 'ddagrab=output_idx=0:framerate=15:draw_mouse=1,hwdownload,format=bgra,scale=1600:-2:flags=bilinear,format=yuvj420p[v]', '-map', '[v]', '-c:v', 'mjpeg', '-q:v', '5', '-flush_packets', '1', '-f', 'image2pipe', 'pipe:1'], { cwd: '/mnt/c', stdio: ['pipe', 'pipe', 'ignore'] });
	let rest = Buffer.alloc(0);
	own.stdout.on('data', d => {
		rest = rest.length ? Buffer.concat([rest, d]) : d;
		for (let end; (end = rest.indexOf(Buffer.from([0xff, 0xd9]))) >= 0; rest = rest.subarray(end + 2)) {
			const jpg = rest.subarray(rest.indexOf(Buffer.from([0xff, 0xd8])), end + 2); lastSeen = Date.now();
			for (const w of watchers) if (w.writableLength < 400_000) { w.write(`--pic\r\ncontent-type: image/jpeg\r\ncontent-length: ${jpg.length}\r\n\r\n`); w.write(jpg); w.write('\r\n'); }
		}
	});
	own.stdin.on('error', () => {}); own.on('error', () => {});
	own.on('close', () => { if (camera === own) { camera = null; for (const w of watchers) w.end(); watchers.clear(); } });   // screen locked or no ffmpeg: the page goes on with the recording and asks again
}
function stopCamera() { const own = camera; camera = null; if (own) { own.stdin.end('q'); own.stdout.destroy(); setTimeout(() => own.kill(), 1000); } }
function live(r) {
	r.writeHead(200, { 'content-type': 'multipart/x-mixed-replace; boundary=pic', 'cache-control': 'no-store', 'cross-origin-resource-policy': 'same-origin' });
	watchers.add(r); r.on('close', () => { watchers.delete(r); if (!watchers.size) stopCamera(); });
	if (!camera) startCamera();
}
for (const s of ['SIGTERM', 'SIGINT']) process.on(s, () => { stopCamera(); process.exit(0); });

createServer((q, r) => {
	const send = (code, type, body) => { r.writeHead(code, { 'content-type': type, 'cache-control': 'no-store', 'cross-origin-resource-policy': 'same-origin', 'x-frame-options': 'DENY' }); r.end(body); };
	if (![`127.0.0.1:${port}`, `localhost:${port}`].includes(q.headers.host)) return send(403, 'text/plain', 'local only');   // another site's page must not reach the screen
	lastSeen = Date.now();
	try {
		if (q.url === '/') return send(200, 'text/html; charset=utf-8', readFileSync(`${here}index.html`));
		if (q.url.startsWith('/live')) return live(r);
		if (q.url === '/state') return send(200, 'application/json', JSON.stringify(state()));
		const m = q.url.match(/^\/seg\/(seg-\d+\.mp4)$/);
		if (m && existsSync(`${RING}/${m[1]}`)) return send(200, 'video/mp4', readFileSync(`${RING}/${m[1]}`));
		send(404, 'text/plain', 'not found');
	} catch (e) { send(500, 'text/plain', String(e.message)); }
}).listen(port, '127.0.0.1', () => console.log(`http://127.0.0.1:${port}/`));

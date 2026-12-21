// shot.mjs: open a local page in a hidden headless Chrome, wait until its title starts with PASS or FAIL
// (or for <ms> when the page has no checks), save a PNG, print "<title>\t<png>". Windows node; never a visible window.
//   node shot.mjs <page path or url> <out.png> [width=500] [height=900] [ms=0]
// ms > 0: capture after that many real milliseconds (animations run) instead of waiting for PASS/FAIL.
import { spawn } from 'child_process';
import { mkdtempSync, rmSync, writeFileSync, existsSync } from 'fs';
import { tmpdir } from 'os';
import { join } from 'path';
import { pathToFileURL } from 'url';

const [page, out, w = '500', h = '900', ms = '0'] = process.argv.slice(2);
const cut = page.search(/[?#]/), file = cut < 0 ? page : page.slice(0, cut), rest = cut < 0 ? '' : page.slice(cut);
const url = /^[a-z]+:\/\//i.test(page) ? page : pathToFileURL(file).href + rest;   // ?query and #hash kept
const chromes = ['C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe', 'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe'];
const exe = process.env.AP_SHOT_CHROME || chromes.find(existsSync);
if (!exe) { console.log('FAIL: no Chrome found (set AP_SHOT_CHROME)'); process.exit(1); }
const port = 9470 + Math.floor(Math.random() * 25);
const prof = mkdtempSync(join(tmpdir(), 'ap-shot-'));
const ch = spawn(exe, ['--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run', '--allow-file-access-from-files',
  `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, `--window-size=${w},${h}`, 'about:blank'], { stdio: 'ignore' });
ch.on('error', (e) => { console.log(`FAIL: cannot start Chrome ${exe} (${e.code || e.message})`); process.exit(1); });
const sleep = (t) => new Promise((r) => setTimeout(r, t));
let code = 1;
try {
  let t;
  for (let i = 0; i < 50 && !t; i++) { try { t = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((x) => x.type === 'page'); } catch {} if (!t) await sleep(100); }
  if (!t) throw new Error('headless Chrome did not start');
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise((r) => (ws.onopen = r));
  let id = 0;
  const call = (method, params = {}) => new Promise((r) => { const i = ++id; ws.addEventListener('message', function f(e) { const m = JSON.parse(e.data); if (m.id === i) { ws.removeEventListener('message', f); r(m.result || { error: m.error }); } }); ws.send(JSON.stringify({ id: i, method, params })); });
  await call('Emulation.setDeviceMetricsOverride', { width: +w, height: +h, deviceScaleFactor: 1, mobile: false });
  await call('Page.navigate', { url });
  const title = async () => (await call('Runtime.evaluate', { expression: 'document.title', returnByValue: true })).result?.value || '';
  let ttl = '';
  if (+ms > 0) { await sleep(+ms); ttl = await title(); }
  else { for (let i = 0; i < 100; i++) { ttl = await title(); if (/^(PASS|FAIL)/.test(ttl)) break; await sleep(100); } if (!/^(PASS|FAIL)/.test(ttl)) ttl = 'FAIL: no result after 10 s (title: ' + ttl + ')'; }
  const shot = await call('Page.captureScreenshot', { format: 'png' });
  writeFileSync(out, Buffer.from(shot.data, 'base64'));
  console.log(`${ttl}\t${out}`);
  code = /^FAIL/.test(ttl) ? 1 : 0;
  ws.close();
} catch (e) { console.log('FAIL: ' + e.message); }
ch.kill();
await sleep(300);
try { rmSync(prof, { recursive: true, force: true }); } catch {}
process.exit(code);

// Windows node: drives tests/harness.html (or $PAGE) in headless Chrome with real CDP input and writes screenshots.
//   node drive.mjs <outdir> <steps.json>
// With CDP_PORT set, drives that running editor's workbench page instead (the throwaway), launching nothing.
// A step's x may be "m": then x, y are offsets from the mascot's centre (MASCOT, a JS expression returning {x, y}).
// steps: [["clickel","css"],["hover",x,y],["down",x,y],["move",x,y],["up",x,y],["key","Enter"],["wheel",x,y,dy],["click",x,y],["type","abc"],["wait",ms],["shot","name"],["eval","js"]]
import { spawn } from 'node:child_process';
import { writeFileSync, readFileSync, mkdirSync } from 'node:fs';
import { join, resolve } from 'node:path';
const [, , out, stepsFile] = process.argv;
mkdirSync(out, { recursive: true });
const steps = JSON.parse(readFileSync(stepsFile, 'utf8'));
const live = process.env.CDP_PORT, port = live || 9455, chrome = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const prof = join(process.env.TEMP, 'mw-harness-chrome');
const proc = live ? null : spawn(chrome, ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, '--window-size=1000,800', '--autoplay-policy=no-user-gesture-required',
  'file:///' + resolve(new URL('.', import.meta.url).pathname.slice(1), process.env.PAGE || 'harness.html').replace(/\\/g, '/')], { stdio: 'ignore' });   // PAGE: another page, relative to tests/
const sleep = ms => new Promise(r => setTimeout(r, ms));
let page;
for (let i = 0; i < 50 && !page; i++) { await sleep(200); try { page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page' && (!live || t.url.includes('workbench'))); } catch { } }
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const pending = new Map(); const errors = [];
ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id && pending.has(d.id)) { pending.get(d.id)(d.result); pending.delete(d.id); }
  if (d.method === 'Runtime.exceptionThrown') errors.push(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text);
  if (d.method === 'Runtime.consoleAPICalled' && d.params.type === 'error') errors.push(d.params.args.map(a => a.value || a.description).join(' ')); };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
await send('Runtime.enable'); await send('Page.enable');
// The throwaway sits offscreen without OS focus: without this, key events go to the window, not the focused element.
await send('Emulation.setFocusEmulationEnabled', { enabled: true }); await sleep(600);
const mouse = (type, x, y, extra = {}) => send('Input.dispatchMouseEvent', { type, x, y, button: 'left', buttons: type === 'mouseReleased' ? 0 : 1, clickCount: 1, ...extra });
const results = [];
const MASCOT = process.env.MASCOT || "(() => { const r = document.getElementById('mascot').getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })()";
const M = (await send('Runtime.evaluate', { expression: MASCOT, returnByValue: true })).result?.value;
for (let [cmd, a, b, c, d] of steps) {
  if (a === 'm') { a = M.x + b; b = M.y + c; c = d; }
  if (cmd === 'down') await mouse('mousePressed', a, b);
  else if (cmd === 'move') await mouse('mouseMoved', a, b);
  else if (cmd === 'hover') await mouse('mouseMoved', a, b, { buttons: 0, button: 'none' });
  else if (cmd === 'up') await mouse('mouseReleased', a, b);
  else if (cmd === 'click') { await mouse('mousePressed', a, b); await mouse('mouseReleased', a, b); }
  else if (cmd === 'clickel') {   // a real click on the centre of the first element matching selector a
    const r = (await send('Runtime.evaluate', { expression: `(() => { const r = document.querySelector(${JSON.stringify(a)}).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()`, returnByValue: true })).result.value;
    await mouse('mousePressed', r[0], r[1]); await mouse('mouseReleased', r[0], r[1]); }
  else if (cmd === 'wheel') await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: a, y: b, deltaX: 0, deltaY: c });
  else if (cmd === 'key') { const t = { Enter: 13, Escape: 27, ArrowRight: 39, ArrowLeft: 37, ArrowUp: 38, ArrowDown: 40, Backspace: 8 }[a];
    await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: a, code: a, windowsVirtualKeyCode: t, ...(a === 'Enter' ? { text: '\r' } : {}) }); await send('Input.dispatchKeyEvent', { type: 'keyUp', key: a, code: a, windowsVirtualKeyCode: t }); }
  else if (cmd === 'type') await send('Input.insertText', { text: a });
  else if (cmd === 'wait') await sleep(a);
  else if (cmd === 'shot') writeFileSync(join(out, a + '.png'), Buffer.from((await send('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
  else if (cmd === 'eval') results.push((await send('Runtime.evaluate', { expression: a, returnByValue: true, awaitPromise: true })).result?.value);
  await sleep(40);
}
console.log(JSON.stringify({ results, errors }));
ws.close(); proc?.kill();

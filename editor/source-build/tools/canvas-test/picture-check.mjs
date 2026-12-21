// After picture-steps.mjs left a picture card open in the throwaway (CDP 9399): wheel over it, drag it, and
// save a screenshot of each state (%TEMP%\ae-canvas-test\pic-*.png).
import { writeFileSync } from 'node:fs';
const targets = await (await fetch('http://127.0.0.1:9399/json')).json();
const ws = new WebSocket(targets.find(t => t.type === 'page' && t.url.includes('workbench')).webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let n = 0; const pending = new Map();
ws.onmessage = m => { const d = JSON.parse(m.data); if (pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); } };
const send = (method, params = {}) => new Promise(r => { const id = ++n; pending.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const ev = async e => (await send('Runtime.evaluate', { expression: e, returnByValue: true })).result?.result?.value;
const shot = async name => { const r = await send('Page.captureScreenshot', { format: 'png' }); writeFileSync(process.env.TEMP + `\\ae-canvas-test\\pic-${name}.png`, Buffer.from(r.result.data, 'base64')); };
const box = JSON.parse(await ev(`(() => { const r = document.querySelector('.agent-file-card .afc-body').getBoundingClientRect(); return JSON.stringify([r.left, r.top, r.width, r.height]); })()`));
const cx = box[0] + box[2] / 2, cy = box[1] + box[3] / 2;
await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: cx, y: cy, button: 'none' }); await sleep(300);
await shot('1-open');
for (let i = 0; i < 6; i++) { await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: cx - 40, y: cy - 20, deltaX: 0, deltaY: -120 }); await sleep(40); }
await sleep(300); await shot('2-zoomed');
await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: cx, y: cy, button: 'left', buttons: 1, clickCount: 1 });
for (let i = 1; i <= 10; i++) { await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: cx + i * 8, y: cy + i * 4, button: 'left', buttons: 1 }); await sleep(16); }
await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: cx + 80, y: cy + 40, button: 'left', buttons: 0, clickCount: 1 }); await sleep(300);
await shot('3-moved');
await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: cx + 80, y: cy + 40, button: 'none' }); await sleep(200);
await ev(`(() => { const r = document.querySelector('.agent-file-card iframe').getBoundingClientRect(); return 0; })()`);
console.log('shots in %TEMP%\\ae-canvas-test\\pic-*.png; card', JSON.stringify(box));
ws.close();

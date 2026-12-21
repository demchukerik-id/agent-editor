// node halo.mjs <port> <out-prefix>: move the page's pointer (CDP input, no OS cursor or focus change), click, and
// screenshot right away, so the cursor halo and the click ripple can be seen.
import { writeFileSync } from 'node:fs';
const [, , port, out] = process.argv;
const page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page' && t.url.includes('workbench'));
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map();
ws.onmessage = m => { const d = JSON.parse(m.data); pend.get(d.id)?.(d.result); };
const send = (method, params) => new Promise(r => { pend.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
const mouse = (type, x, y) => send('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: 1 });
for (let i = 0; i <= 8; i++) await mouse('mouseMoved', 600 + i * 20, 400);
const shot = async n => writeFileSync(`${out}-${n}.png`, Buffer.from((await send('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
await shot('halo');
await mouse('mousePressed', 760, 400); await mouse('mouseReleased', 760, 400);
await new Promise(r => setTimeout(r, 120));
await shot('ripple');
ws.close();

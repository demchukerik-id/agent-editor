// node click.mjs <port>: click the record button with real CDP mouse events (not element.click())
const [, , port] = process.argv;
const page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page' && t.url.includes('workbench'));
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map(); ws.onmessage = m => { const d = JSON.parse(m.data); pend.get(d.id)?.(d.result); };
const send = (method, params) => new Promise(r => { pend.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
const r = (await send('Runtime.evaluate', { expression: "JSON.stringify(document.querySelector('.agent-rec-btn').getBoundingClientRect())", returnByValue: true })).result.value;
const b = JSON.parse(r), x = b.x + b.width / 2, y = b.y + b.height / 2;
for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) await send('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: 1 });
console.log('clicked at', Math.round(x), Math.round(y)); ws.close();

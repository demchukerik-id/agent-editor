// Finch: when the recorded steps set window.__wantSplit, wait 2.5 s and split the active editor (palette), making a new tab.
const targets = await (await fetch('http://127.0.0.1:9399/json')).json();
const ws = new WebSocket(targets.find(t => t.type === 'page' && t.url.includes('workbench')).webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let n = 0; const pend = new Map(); ws.onmessage = m => { const d = JSON.parse(m.data); pend.get(d.id)?.(d); };
const send = (method, params = {}) => new Promise(r => { const id = ++n; pend.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const key = async (k, code, vk, mods) => { for (const type of ['rawKeyDown', 'keyUp']) await send('Input.dispatchKeyEvent', { type, key: k, code, windowsVirtualKeyCode: vk, modifiers: mods }); };
for (let i = 0; i < 600; i++) { const v = await send('Runtime.evaluate', { expression: 'window.__wantSplit || 0', returnByValue: true }); if (v.result?.result?.value) break; await sleep(50); }
await sleep(1200);
await key('P', 'KeyP', 80, 2 | 8); await sleep(500); await send('Input.insertText', { text: 'View: Split Editor Right' }); await sleep(700); await key('Enter', 'Enter', 13, 0);
console.log('split sent'); ws.close();

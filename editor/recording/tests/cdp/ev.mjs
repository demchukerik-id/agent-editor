// node ev.mjs <port> <file.js>: evaluate a script file in the workbench page over CDP
import { readFileSync } from 'node:fs';
const [, , port, file] = process.argv;
const page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page' && t.url.includes('workbench'));
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
ws.onmessage = m => { const d = JSON.parse(m.data); console.log(JSON.stringify(d.result?.result?.value ?? d.result ?? d.error)); ws.close(); };
ws.send(JSON.stringify({ id: 1, method: 'Runtime.evaluate', params: { expression: readFileSync(file, 'utf8'), returnByValue: true, awaitPromise: true } }));

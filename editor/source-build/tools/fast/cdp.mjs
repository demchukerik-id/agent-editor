// Windows node: one CDP call on the throwaway.  node cdp.mjs eval "<js>" | shot <out.png>   (PORT env, default 9399)
import { writeFileSync } from 'node:fs';
const port = process.env.PORT || 9399, [, , cmd, arg] = process.argv;
const page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page' && t.url.includes('workbench'));
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
const send = (method, params) => new Promise(r => { ws.onmessage = m => r(JSON.parse(m.data).result); ws.send(JSON.stringify({ id: 1, method, params })); });
if (cmd === 'shot') writeFileSync(arg, Buffer.from((await send('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
else console.log(JSON.stringify((await send('Runtime.evaluate', { expression: arg, returnByValue: true, awaitPromise: true })).result?.value));
ws.close();

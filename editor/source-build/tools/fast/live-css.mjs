// Live style preview in the throwaway (CDP 9399): put CSS into the running workbench in about a second, no rebuild, to
// try a look before it goes into the source; then one fast-loop builds it for real.
//   node live-css.mjs <file.css> [shot.png]    replace the preview style with the file's rules (and save a screenshot)
//   node live-css.mjs --clear                  remove the preview style
import { readFileSync, writeFileSync } from 'node:fs';
const [arg, shotPath] = process.argv.slice(2);
const css = arg === '--clear' ? null : readFileSync(arg, 'utf8');
const targets = await (await fetch('http://127.0.0.1:9399/json')).json();
const ws = new WebSocket(targets.find(t => t.type === 'page' && t.url.includes('workbench')).webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let n = 0; const pending = new Map();
ws.onmessage = m => { const d = JSON.parse(m.data); if (pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); } };
const send = (method, params = {}) => new Promise(r => { const id = ++n; pending.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
const expr = `(() => { let s = document.getElementById('live-css-preview'); if (${css === null}) { s && s.remove(); return 'cleared'; }
  if (!s) { s = document.createElement('style'); s.id = 'live-css-preview'; document.head.appendChild(s); }
  s.textContent = ${JSON.stringify(css)}; return 'applied ' + s.sheet.cssRules.length + ' rules'; })()`;
console.log((await send('Runtime.evaluate', { expression: expr, returnByValue: true })).result?.result?.value);
if (shotPath) {
  await new Promise(r => setTimeout(r, 400));
  const r = await send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(shotPath, Buffer.from(r.result.data, 'base64')); console.log('shot', shotPath);
}
ws.close();

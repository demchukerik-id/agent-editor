// Find what draws faint vertical strips over the black hole in the throwaway editor (CDP 9399). Windows node.
//   node strips.mjs list                 thin tall painted things in the editor part (incl. ::before/::after), outside the canvas host
//   node strips.mjs shot <out.png> [css] screenshot, optionally after adding a CSS rule (removed again afterwards)
import { writeFileSync } from 'node:fs';
const [, , mode, out, css] = process.argv;
const targets = await (await fetch('http://127.0.0.1:9399/json')).json();
const ws = new WebSocket(targets.find(t => t.type === 'page').webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let n = 0; const pending = new Map();
ws.onmessage = m => { const d = JSON.parse(m.data); if (pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); } };
const send = (method, params = {}) => new Promise(r => { const id = ++n; pending.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
const ev = async e => (await send('Runtime.evaluate', { expression: e, returnByValue: true, awaitPromise: true })).result?.result?.value;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const key = async (k, code, vk, mods) => { for (const type of ['rawKeyDown', 'keyUp']) await send('Input.dispatchKeyEvent', { type, key: k, code, windowsVirtualKeyCode: vk, modifiers: mods }); };
if (mode === 'palette') { // run a command palette command by name (same way as Forge's drive.mjs)
  await key('P', 'KeyP', 80, 2 | 8); await sleep(600); await send('Input.insertText', { text: out }); await sleep(900); await key('Enter', 'Enter', 13, 0); await sleep(2500); console.log('ran', out);
} else if (mode === 'list') {
  console.log(await ev(`JSON.stringify((() => {
    const part = document.querySelector('.part.editor'), host = part.querySelector('.agent-canvas'), out = [];
    const desc = (e) => e.tagName.toLowerCase() + '.' + [...e.classList].join('.');
    for (const e of part.querySelectorAll('*')) {
      if (host && host.contains(e)) continue;
      if (e.querySelector('canvas') && e.style.zIndex === '37') continue;
      for (const pseudo of [null, '::before', '::after']) {
        const cs = getComputedStyle(e, pseudo);
        if (pseudo && (cs.content === 'none' || cs.content === 'normal')) continue;
        if (cs.display === 'none' || cs.visibility === 'hidden') continue;
        const r = e.getBoundingClientRect();
        const w = pseudo ? parseFloat(cs.width) : r.width, h = pseudo ? parseFloat(cs.height) || r.height : r.height;
        const painted = cs.backgroundColor !== 'rgba(0, 0, 0, 0)' || cs.backgroundImage !== 'none' || cs.boxShadow !== 'none' || parseFloat(cs.borderLeftWidth) > 0 || parseFloat(cs.borderRightWidth) > 0 || e.tagName === 'CANVAS';
        if (!painted || r.height < 200 || (w > 24 && !pseudo)) continue;
        out.push({ el: desc(e) + (pseudo || ''), x: Math.round(r.left), w: Math.round(w), h: Math.round(h), z: cs.zIndex, pos: cs.position, op: cs.opacity, bg: cs.backgroundColor, bl: cs.borderLeftWidth + ' ' + cs.borderLeftColor, br: cs.borderRightWidth + ' ' + cs.borderRightColor, shadow: cs.boxShadow.slice(0, 60) });
      }
    }
    return out;
  })())`));
} else if (mode === 'eval') { console.log(JSON.stringify(await ev(out)));
} else if (mode === 'shot') {
  if (css) await ev(`(() => { const s = document.createElement('style'); s.id = '__strips'; s.textContent = ${JSON.stringify(css)}; document.head.appendChild(s); return 1; })()`);
  await new Promise(r => setTimeout(r, 600));
  const r = await send('Page.captureScreenshot', { format: 'png' }); writeFileSync(out, Buffer.from(r.result.data, 'base64'));
  if (css) await ev(`document.getElementById('__strips')?.remove(), 1`);
  console.log('shot', out);
}
ws.close(); process.exit(0);

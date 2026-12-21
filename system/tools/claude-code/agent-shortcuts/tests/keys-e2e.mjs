// Windows node: real key events in the throwaway editor's agent tabs, checked on the agents' own screens.
//   node keys-e2e.mjs <queueDir> <keys|clipboard> <out folder>     sessions zz-keys-cl (Claude) and zz-keys-cx (Codex) must be running
import { copyFileSync, writeFileSync } from 'node:fs'; import { execFileSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
const port = process.env.PORT || 9399, [, , queue, part, out] = process.argv;
const page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page' && t.url.includes('workbench'));
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let n = 0, bad = 0; const pending = new Map();
ws.onmessage = m => { const d = JSON.parse(m.data); pending.get(d.id)?.(d.result); pending.delete(d.id); };
const focusPage = () => send('Emulation.setFocusEmulationEnabled', { enabled: true });   // the hidden desktop's window never has the focus
const send = (method, params = {}) => new Promise(r => { const id = ++n; pending.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const js = async e => (await send('Runtime.evaluate', { expression: e, returnByValue: true }))?.result?.value;
const until = async (f, ms) => { const t = Date.now(); let v; do { v = await f(); if (v) return v; await sleep(100); } while (Date.now() - t < ms); return v; };
const tmux = (...a) => execFileSync('wsl.exe', ['-e', 'tmux', ...a], { encoding: 'utf8' });
const clip = (...a) => execFileSync('powershell.exe', ['-NoProfile', '-STA', '-ExecutionPolicy', 'Bypass', '-File', fileURLToPath(new URL('clip.ps1', import.meta.url)), ...a], { encoding: 'utf8' }).trim();
const CODES = { ArrowLeft: 37, ArrowUp: 38, ArrowRight: 39, ArrowDown: 40, Home: 36, End: 35, Backspace: 8, Delete: 46, Escape: 27, Enter: 13 };
async function key(combo, times = 1) {   // "ctrl+shift+ArrowLeft"
  const parts = combo.split('+'), k = parts.pop(), has = m => parts.includes(m);
  const modifiers = (has('alt') ? 1 : 0) | (has('ctrl') ? 2 : 0) | (has('shift') ? 8 : 0);
  const p = { modifiers, key: has('shift') && k.length === 1 ? k.toUpperCase() : k, code: k.length === 1 ? 'Key' + k.toUpperCase() : k, windowsVirtualKeyCode: CODES[k] ?? k.toUpperCase().charCodeAt(0) };
  for (let i = 0; i < times; i++) { await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', ...p }); await send('Input.dispatchKeyEvent', { type: 'keyUp', ...p }); }
}
async function type(text) { for (const c of text) { const p = { key: c, code: /[a-z]/i.test(c) ? 'Key' + c.toUpperCase() : c === ' ' ? 'Space' : '', windowsVirtualKeyCode: c.toUpperCase().charCodeAt(0) };
  await send('Input.dispatchKeyEvent', { type: 'keyDown', text: c, ...p }); await send('Input.dispatchKeyEvent', { type: 'keyUp', ...p }); } }
const draft = s => { const l = tmux('capture-pane', '-p', '-t', `=${s}:`).split('\n').map(x => x.trimEnd()), r = l.flatMap((x, i) => /^─{5}/.test(x) ? [i] : []);
  return r.length < 2 ? `(no draft) ${l.join(' ').trim().slice(-120)}` : l.slice(r.at(-2) + 1, r.at(-1)).map(x => x.slice(2)).join('\n').replace(/^(Ask Codex to do anything|Try ".*)$/, ''); };
const bars = () => js(`[...document.querySelectorAll('.agent-keys-selection')].reduce((a, l) => a + l.children.length, 0)`);
const shot = async f => writeFileSync(`${out}\\${f}`, Buffer.from((await send('Page.captureScreenshot', { format: 'png' })).data, 'base64'));

await focusPage();
for (const s of ['zz-keys-cl', 'zz-keys-cx']) {
  const at = () => js(`(() => { const t = [...document.querySelectorAll('.part.editor .tab')].find(t => t.textContent.includes('${s}')); if (!t) return; const r = t.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`);
  if (!await at()) writeFileSync(`${queue}\\${s}.json`, JSON.stringify({ session: s }));
  const p = await until(at, 15000); if (!p) { console.log('FAIL no tab for', s); process.exit(1); }
  for (const t of ['mousePressed', 'mouseReleased']) await send('Input.dispatchMouseEvent', { type: t, x: p[0], y: p[1], button: 'left', clickCount: 1 });
  const inside = () => js(`(() => { const t = [...document.querySelectorAll('.part.editor .tab')].find(t => t.textContent.includes('${s}')); const g = t.closest('.editor-group-container').getBoundingClientRect();
    const x = [...document.querySelectorAll('.xterm-screen')].map(e => e.getBoundingClientRect()).find(r => r.width && r.x >= g.x - 20 && r.x < g.right && r.y >= g.y - 5 && r.y < g.bottom); return x && [x.x + x.width / 2, x.y + x.height * .8]; })()`);
  const click = async () => { const c = await until(inside, 5000); if (c) for (const t of ['mousePressed', 'mouseReleased']) await send('Input.dispatchMouseEvent', { type: t, x: c[0], y: c[1], button: 'left', clickCount: 1 }); };
  await click(); await sleep(600); await click();   // a new tab still moves its column at first: the first click can miss
  if (!await until(() => js(`document.activeElement?.className.includes('xterm-helper-textarea')`), 3000)) { console.log('FAIL the terminal has no focus'); await shot('focus.png'); process.exit(1); }
  await sleep(700);
  const test = async (name, want, run) => {
    await run(); let got; const ok = await until(() => { got = draft(s); return want instanceof RegExp ? want.test(got) : got === want; }, 2500);
    console.log(ok ? 'ok  ' : 'FAIL', s, name, ok ? '' : JSON.stringify({ want: String(want), got })); if (!ok) bad++;
  };
  const same = (name, ok, got) => { console.log(ok ? 'ok  ' : 'FAIL', s, name, ok ? '' : JSON.stringify(got)); if (!ok) bad++; };
  const clear = async () => { await key('Escape'); await key('ctrl+a'); await key('Backspace'); await until(() => draft(s) === '', 2500); };
  await until(() => !draft(s).startsWith('(no draft)'), 5000);
  if (part === 'keys') {
    await type('start'); await clear();
    await test('type', 'alpha beta gamma', () => type('alpha beta gamma'));
    if (draft(s) !== 'alpha beta gamma') { console.log('typing does not arrive: stopped'); process.exit(1); }
    await key('ctrl+a'); await sleep(200); same('Ctrl+A shows a selection', await bars() === 1, await bars()); await shot(`${s}-all.png`);
    await test('typing replaces it', 'new', () => type('new'));
    await clear(); await type('alpha beta gamma'); await sleep(900);
    await test('Ctrl+A, Delete', '', async () => { await key('ctrl+a'); await key('Delete'); });
    await test('Ctrl+Z brings it back', 'alpha beta gamma', () => key('ctrl+z'));
    await test('Shift+Left x5, Backspace', 'alpha beta', async () => { await key('shift+ArrowLeft', 5); await key('Backspace'); });
    await test('Ctrl+Shift+Left, type', 'alpha X', async () => { await key('ctrl+shift+ArrowLeft'); await type('X'); });
    await test('Shift+Home, Delete', '', async () => { await key('shift+Home'); await key('Delete'); });
    await test('Home, Shift+Right x2, type', 'Zcd', async () => { await type('abcd'); await key('Home'); await key('shift+ArrowRight', 2); await type('Z'); });
    await clear(); await test('Ctrl+A, Left, type', 'Qone two', async () => { await type('one two'); await key('ctrl+a'); await key('ArrowLeft'); await type('Q'); });
    await test('Ctrl+Backspace', 'Qone', async () => { await key('End'); await key('ctrl+Backspace'); });
    await test('Home, Ctrl+Delete', '', async () => { await key('Home'); await key('ctrl+Delete'); });
    await test('three lines', 'l one\nl two\nl three', async () => { for (const w of ['one', 'two']) { await type('l ' + w); await key('shift+Enter'); } await type('l three'); });
    await key('shift+ArrowUp', 2); await until(async () => await bars() === 2, 1500); same('Shift+Up selects over two rows', await bars() === 2, await bars()); await shot(`${s}-rows.png`);
    await test('and deletes them', 'l one', () => key('Backspace'));
    await key('shift+Enter'); await type('l two');
    await sleep(900); await test('clear all rows', '', async () => { await key('ctrl+a'); await key('Backspace'); });
    await test('Ctrl+Z brings all rows back', /^l one\nl two/, () => key('ctrl+z'));
    for (let i = 1; i <= 5; i++) {
      await key('ctrl+a'); await key('Backspace'); await until(() => draft(s) === '', 2500);
      await test(`clear and undo, round ${i}`, /^l one\nl two *$/, () => key('ctrl+z'));
    }
    await key('ctrl+a'); await key('Escape'); await sleep(200); same('Esc drops the selection, keeps the text', await bars() === 0 && draft(s) !== '', [await bars(), draft(s)]);
    await clear(); await key('ctrl+a'); await sleep(300); same('Ctrl+A on an empty draft: nothing', await bars() === 0, await bars());
    await type('one two three'); await sleep(900);
    await test('fast: select a word, replace, new line, type', 'one two xy\nz', async () => { await key('ctrl+shift+ArrowLeft'); await type('xy'); await key('shift+Enter'); await type('z'); });
    await clear();
    if (s === 'zz-keys-cl') {
      await key('shift+Home'); await key('ctrl+c');
      same('Ctrl+C still reaches the agent after an empty selection', await until(() => /again to exit/i.test(tmux('capture-pane', '-p', '-t', `=${s}:`)), 1500), draft(s)); await sleep(1200);
    }
  } else {
    await clear(); clip('text', 'pasted words');
    await test('Ctrl+V text', 'pasted words', () => key('ctrl+v'));
    await key('Home'); await key('ctrl+shift+ArrowRight'); await key('ctrl+c'); await sleep(500);
    const got = clip('get'); same('Ctrl+C copies the selection', got.trim() === 'pasted', got); same('and keeps the draft', draft(s) === 'pasted words', draft(s));
    await key('ctrl+a'); await key('ctrl+x'); await sleep(600); const cut = clip('get'); same('Ctrl+X', cut === 'pasted words' && draft(s) === '', [cut, draft(s)]);
    clip('picture'); await test('Ctrl+V picture', /^\[Image #\d+\]$/, () => key('ctrl+v'));
    await test('Ctrl+V picture over a selection', /^\[Image #\d+\]$/, async () => { await key('ctrl+a'); await key('ctrl+v'); }); await shot(`${s}-picture.png`);
    await clear(); await test('picture, new line and text keep their order', /^\[Image #\d+\] ?\nabc$/, async () => { await key('ctrl+v'); await key('shift+Enter'); await type('abc'); });
    copyFileSync('C:\\Windows\\System32\\@AudioToastIcon.png', `${out}\\a & b.png`); clip('files', `${out}\\a & b.png`); await clear();
    await test('Ctrl+V a copied picture file', /^\[Image #\d+\]$/, () => key('ctrl+v')); await clear();
    // the tag: normal text color, and a click opens the picture
    clip('picture'); await key('ctrl+v'); await until(() => /^\[Image #\d+\]$/.test(draft(s)), 2500); await sleep(500);
    const tag = async () => {
      const l = tmux('capture-pane', '-p', '-t', `=${s}:`).split('\n'), y = l.findLastIndex(x => x.includes('[Image #')), x = l[y].indexOf('[Image #');
      // the window can hold more than the chat: a pinned header is a tmux pane above it
      const [w, h, top] = tmux('display', '-p', '-t', `=${s}:`, '#{window_width} #{window_height} #{pane_top}').trim().split(' ').map(Number);
      const b = JSON.parse(await js(`(() => { const g = [...document.querySelectorAll('.part.editor .tab')].find(t => t.textContent.includes('${s}')).closest('.editor-group-container').getBoundingClientRect();
        const r = [...document.querySelectorAll('.xterm-screen')].map(e => e.getBoundingClientRect()).find(r => r.width && r.x >= g.x - 20 && r.x < g.right && r.y >= g.y - 5 && r.y < g.bottom); return JSON.stringify([r.x, r.y, r.width, r.height]); })()`));
      const cw = b[2] / w, ch = b[3] / h; return { x: b[0] + x * cw, y: b[1] + (top + y) * ch, w: 10 * cw, h: ch };
    };
    const t = await tag(), png = (await send('Page.captureScreenshot', { format: 'png', clip: { x: t.x, y: t.y, width: t.w, height: t.h, scale: 1 } })).data;
    const color = (await send('Runtime.evaluate', { awaitPromise: true, returnByValue: true, expression: `(async () => { const i = await createImageBitmap(new Blob([Uint8Array.from(atob('${png}'), c => c.charCodeAt(0))]));
      const c = new OffscreenCanvas(i.width, i.height).getContext('2d'); c.drawImage(i, 0, 0); const d = c.getImageData(0, 0, i.width, i.height).data; let best = [0, 0, 0]; for (let k = 0; k < d.length; k += 4) if (d[k] + d[k + 1] + d[k + 2] > best[0] + best[1] + best[2]) best = [d[k], d[k + 1], d[k + 2]]; return best; })()` }))?.result?.value;
    same('the tag has the normal text color', Array.isArray(color) && color[0] > 120 && Math.max(...color) - Math.min(...color) < 40, color);
    await shot(`${s}-tag.png`);
    const card = () => js(`document.querySelector('.agent-file-card .afc-title')?.textContent.trim()`);
    const opens = async name => {
      const c = await tag(), at = { x: c.x + c.w / 2, y: c.y + c.h / 2, modifiers: 2 };
      // from elsewhere: a mouse that does not move to another cell finds no link
      await send('Input.dispatchMouseEvent', { type: 'mouseMoved', ...at, x: at.x + 90, y: at.y - 2 * c.h }); await sleep(200);
      await send('Input.dispatchMouseEvent', { type: 'mouseMoved', ...at }); await sleep(700);
      for (const k of ['mousePressed', 'mouseReleased']) await send('Input.dispatchMouseEvent', { type: k, ...at, button: 'left', clickCount: 1 });
      const got = await until(card, 6000); await sleep(500); await shot(`${s}-${name.includes('sent') ? 'sent-' : ''}card.png`); same(name, /picture-\d+\.png/.test(got ?? ''), got ?? 'no card');
      await js(`[...document.querySelectorAll('.agent-file-card .afc-acts span')].at(-1)?.click()`); await until(async () => !await card(), 2000);
    };
    await opens('a click on the tag opens the picture');
    if (s === 'zz-keys-cx') { await click(); await key('End'); await type(' reply with just: ok'); await sleep(300); await key('Enter'); await until(() => /Worked for/.test(tmux('capture-pane', '-p', '-t', `=${s}:`).split('reply with just: ok').at(-1)), 25000); await sleep(1500);   // the reply moves the text
      await opens('and in the sent message'); }
    else await clear();
  }
}
ws.close(); console.log(bad ? `${bad} failed` : 'all ok'); process.exit(bad ? 1 : 0);

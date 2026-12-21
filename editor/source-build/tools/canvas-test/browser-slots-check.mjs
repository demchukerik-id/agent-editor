// Browser slots, driven with real mouse input over the debugging port on a test editor in browser mode (hidden desktop,
// test LOCALAPPDATA; see tools/fast). node browser-slots-check.mjs <port> <folder for pictures> [part...]
// Parts: basic (slot, click, park, drag in, drag out) · tabs (two browsers, tab to slot) · windows (tab pulled out) · carry · join · resize · review · edge · all
import { writeFileSync } from 'node:fs';
const [port, out, ...parts] = process.argv.slice(2), want = p => !parts.length || parts.includes(p);
const page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page' && /workbench/.test(t.url));
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let n = 0; const wait = new Map(), errors = [];
ws.onmessage = m => { const d = JSON.parse(m.data); if (wait.has(d.id)) { wait.get(d.id)(d); wait.delete(d.id); } if (d.method === 'Runtime.exceptionThrown') { errors.push(d.params.exceptionDetails.exception?.description ?? d.params.exceptionDetails.text); } if (d.method === 'Input.dragIntercepted') { dragData = d.params.data; } };
let dragData;
const send = (method, params = {}) => new Promise((r, j) => { const id = ++n; wait.set(id, d => d.error ? j(new Error(method + ' ' + d.error.message)) : r(d.result)); ws.send(JSON.stringify({ id, method, params })); setTimeout(() => wait.delete(id) && j(new Error(`${method} ${params.type ?? ''} got no answer in 8 s`)), 8000).unref(); });
const ev = async js => { const r = await send('Runtime.evaluate', { expression: js, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) { throw new Error(r.exceptionDetails.exception?.description); } return r.result.value; };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const until = async (js, ms = 15000) => { for (const t = Date.now(); Date.now() - t < ms; await sleep(60)) { if (await ev(js)) { return true; } } return false; };
const mouse = (type, [x, y], buttons = 1) => send('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' && !buttons ? 'none' : 'left', buttons: type === 'mouseReleased' ? 0 : buttons, clickCount: 1 });
const click = async p => { await mouse('mouseMoved', p, 0); await mouse('mousePressed', p); await mouse('mouseReleased', p); };
const path = async (a, b, steps, each) => { for (let i = 1; i <= steps; i++) { await each([a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps]); await sleep(16); } };
const drag = async (a, b, { hold } = {}) => { await mouse('mouseMoved', a, 0); await mouse('mousePressed', a); await path(a, b, 24, p => mouse('mouseMoved', p)); if (hold) { await sleep(450); await hold(); } await mouse('mouseReleased', b); };
const tabDrag = async (a, b, opts) => drag(a.slice(0, 2), b, opts);   // a tab carries its browser with the pointer
const shot = async name => writeFileSync(`${out}/${name}.png`, Buffer.from((await send('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
const center = async (sel, k = 0) => { const r = await ev(`(() => { const e = document.querySelectorAll(${JSON.stringify(sel)})[${k}]; if (!e) return null; const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, r.left, r.top, r.width, r.height]; })()`); if (!r) { throw new Error('nothing at ' + sel + ' ' + k); } return r; };
const state = () => ev(`(() => ({ slots: [...document.querySelectorAll('.agent-slot')].map(e => e.classList.contains('in') ? (e.querySelector('img') ? 'in' : 'in-nopic') : e.classList.contains('out') ? 'out' : '-').join(' '),
  windows: [...document.querySelectorAll('.monaco-modal-editor-block.row-actions')].map(b => { const n = b.querySelector('.modal-editor-resizable'), r = n.getBoundingClientRect(); return b.querySelectorAll('.tabs-container > .tab').length + ' tab @' + [r.left, r.top, r.width, r.height].map(Math.round) + (n.style.transform || n.style.clipPath || n.classList.contains('agent-slot-away') ? ' UNFINISHED' : '') + (b.querySelector('.agent-browser-tile.live') ? ' live' : ' hidden'); }),
  leftovers: document.querySelectorAll('.agent-slot-still, .agent-slot-card, .agent-slot-opening, .agent-slot-keep').length }))()`);
let bad = 0;
const check = async (name, test) => { const s = await state(), ok = test(s) && !s.leftovers && !s.windows.some(w => w.includes('UNFINISHED')); if (!ok) { bad++; } console.log(`${ok ? 'PASS' : 'FAIL'} ${name}  ${JSON.stringify(s)}`); return s; };
const live = `document.querySelector('.agent-browser-tile.live')`, row = '.monaco-modal-editor-block.row-actions .title';
const emptyRow = async (k = 0) => { const t = await center(row, k); const last = await ev(`(() => { const t = document.querySelectorAll('${row}')[${k}].querySelectorAll('.tab'); return t[t.length - 1].getBoundingClientRect().right; })()`); return [Math.min(t[2] + t[4] - 40, last + 120), t[3] + t[5] / 2]; };
const settle = () => sleep(1100);
// closes every browser: a parked one by its x, an open one by its tab
const clean = async () => {
for (let i = 0; i < 14 && !/^(- ?)+$/.test((await state()).slots); i++) {
  if (/in/.test((await state()).slots)) { await ev(`document.querySelector('.agent-slot.in .agent-slot-close').dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, button: 0 }))`);   // a window may lie over it on this small screen
  } else { const p = await center('.monaco-modal-editor-block.row-actions .tab'); await mouse('mouseMoved', p, 0); await ev(`document.querySelector('.monaco-modal-editor-block.row-actions .tab .tab-actions .action-label').click()`); }
  await sleep(700);
}
};
await send('Runtime.enable');
// the side bar with the slots
if (!await ev(`!!document.querySelector('.agent-slots')?.offsetWidth`)) { await ev(`document.querySelector('.activitybar a[aria-label^="Agent Sessions"]')?.click()`); }
await sleep(300); await ev(`[...document.querySelectorAll('.part.sidebar .pane-header:not(.expanded)')].find(h => /^Browsers/i.test(h.textContent.trim()))?.click()`);   // folded by an earlier run
if (!await until(`!!document.querySelector('.agent-slots')?.offsetWidth`, 8000)) { console.log('FAIL no Browsers section'); await shot('no-section'); process.exit(1); }
console.log('sections: ' + await ev(`[...document.querySelectorAll('.part.sidebar .pane-header')].map(h => h.textContent.trim()).join(' | ')`));
await shot('0-empty');
if (want('basic')) {
  await click(await center('.agent-slot', 0)); const opened = await until(live, 40000); await sleep(3500);
  await check('empty slot opens a new browser from it', s => opened && s.slots === 'out -' && s.windows.length === 1); await shot('1-open');
  const before = (await state()).windows[0];
  await click(await center('.agent-slot', 0)); await sleep(150); await shot('2-parking'); await settle();
  await check('click on its slot puts it back', s => s.slots === 'in -' && !s.windows.length); await shot('3-parked');
  await click(await center('.agent-slot', 0)); await sleep(180); await shot('4-expanding'); await settle();
  await check('click opens it where it was, live', s => s.slots === 'out -' && s.windows[0] === before);
  await drag(await emptyRow(), await center('.agent-slot', 1), { hold: () => shot('5-carried') }); await settle();
  await check('window dragged onto slot 2', s => s.slots.startsWith('- in') && !s.windows.length); await shot('6-dragged-in');
  await click(await center('.agent-slot', 1)); await settle();
  await check('opens at its place from before the drag', s => s.windows[0] === before);
  const t = await emptyRow(); await drag(t, [t[0] - 90, t[1] - 40]); await settle();
  await check('a plain move still only moves it', s => s.windows.length === 1 && s.windows[0] !== before && s.windows[0].endsWith('live'));
  await click(await center('.agent-slot', 1)); await settle();
  await drag(await center('.agent-slot', 1), [700, 260], { hold: () => shot('7-carried-out') }); await sleep(200); await shot('8-landing'); await settle();
  await check('dragged out: opens where it was let go', s => s.windows.length === 1 && s.windows[0].endsWith('live') && s.slots.includes('out')); await shot('9-dragged-out');
}
if (want('tabs') || want('windows')) {
  if (!(await state()).windows.length) { await click(await center('.agent-slot', 0)); await until(live, 40000); await sleep(2500); }
  if ((await state()).slots.split(' ').filter(s => s === 'out').length < 2) { const k = await ev(`[...document.querySelectorAll('.agent-slot')].findIndex(e => e.classList.contains('empty'))`); await click(await center('.agent-slot', k)); await sleep(4000); }
  await check('second browser joins as a tab', s => s.windows.length === 1 && s.windows[0].startsWith('2 tab')); await shot('10-two-tabs');
}
if (want('tabs')) {
  await tabDrag(await center('.monaco-modal-editor-block.row-actions .tab', 0), await center('.agent-slot', 0)); await sleep(150); await shot('11-tab-parking'); await settle();
  await check('one tab parked, the window stays with the other', s => s.windows.length === 1 && s.windows[0].startsWith('1 tab') && s.windows[0].endsWith('live') && s.slots.split(' ').filter(x => x === 'in').length === 1);
  { const slot = await center('.agent-slot', (await state()).slots.split(' ').indexOf('in')); await click(slot); await settle(); }
  await check('and comes back as a tab', s => s.windows.length === 1 && s.windows[0].startsWith('2 tab') && s.windows[0].endsWith('live'));
}
if (want('carry')) {   // the user, 2026-12-20: the browser itself goes with the pointer; the empty row takes all of them and is see-through
  await clean(); await click(await center('.agent-slot', 0)); await until(live, 40000); await sleep(2500);
  const tab = '.monaco-modal-editor-block.row-actions .tab', at = async () => ev(`(() => { const n = document.querySelector('.agent-slot-away'), r = n?.getBoundingClientRect(), c = document.querySelector('.agent-slot-shot').getBoundingClientRect(); return n ? { x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), slot: Math.round(c.width), label: !!document.querySelector('.monaco-drag-image') } : null; })()`);
  let seen, before = (await state()).windows[0].split('@')[1].split(',').map(parseFloat), t = await center(tab);
  const way = before[0] > 280 ? -100 : 100;   // this screen is small
  await tabDrag(t, [t[0] + way, t[1] + 60], { hold: async () => { seen = await at(); await shot('c1-tab-moving'); } }); await settle();
  await check(`a tab carries the whole window (${JSON.stringify(seen)})`, s => seen && Math.abs(seen.x - before[0] - way) < 6 && seen.w > 900 && s.windows.length === 1 && Math.abs(parseFloat(s.windows[0].split('@')[1]) - before[0] - way) < 6 && s.windows[0].endsWith('live'));
  await tabDrag(await center(tab), await center('.agent-slot', 0), { hold: async () => { seen = await at(); await shot('c2-card'); } }); await settle();
  await check(`over a slot it is as small as the slot (${JSON.stringify(seen)})`, s => seen && seen.w < seen.slot * 1.4 && s.slots === 'in -' && !s.windows.length);
  await click(await center('.agent-slot', 0)); await settle(); const k = (await state()).slots.split(' ').indexOf('-'); await click(await center('.agent-slot', k)); await sleep(4000);
  { const n = (await state()).windows[0][0], plus = await center('.monaco-modal-editor-block.row-actions .tabs-bar-add-tab'); await click(plus); await sleep(4000); await check('a real click on the plus opens one more browser in this window', s => s.windows.length === 1 && Number(s.windows[0][0]) === Number(n) + 1); await ev(`document.querySelector('.monaco-modal-editor-block.row-actions .tab.active .tab-actions .action-label').click()`); await settle(); }
  const names = () => ev(`[...document.querySelectorAll('${tab}')].map(t => t.style.getPropertyValue('--edge')).join()`), order = await names();
  { const a = await center(tab, 0), b = await center(tab, 1); await tabDrag(a, [b[0] + 30, b[1]]); await settle(); }
  if (!await ev(`!!${live}`)) { console.log('     over the page: ' + await ev(`[...document.querySelectorAll('.monaco-hover')].filter(h => h.offsetWidth).map(h => 'tooltip "' + h.textContent + '"').join()`)); await mouse('mouseMoved', [1100, 700], 0); await settle(); }
  const turned = await names(); await check(`a tab let go in its row changes place (${order} -> ${turned})`, s => s.windows.length === 1 && s.windows[0].startsWith('2 tab') && s.windows[0].endsWith('live') && turned === order.split(',').reverse().join());
  const bg = await ev(`(() => { const t = document.querySelector('${row}'); return [t, t.querySelector('.tabs-and-actions-container'), t.querySelector('.tabs-container')].map(e => getComputedStyle(e).backgroundColor).join(' '); })()`); await shot('c3-row');
  await check(`the empty row is see-through (${bg})`, () => bg.split(') ').every(c => /, 0\)?$/.test(c)));
  await drag(await emptyRow(), await center('.agent-slot', 0), { hold: () => shot('c4-all') }); await sleep(120); await shot('c5-all-landing'); await settle();
  await check('the empty row puts all its browsers into slots', s => !s.windows.length && s.slots === 'in in -'); await shot('c6-all-in');
  await click(await center('.agent-slot', 0)); await settle(); await click(await center('.agent-slot', 1)); await settle();
  await check('and each comes back', s => s.windows.length === 1 && s.windows[0].startsWith('2 tab') && s.windows[0].endsWith('live'));
}
if (want('windows')) {
  await tabDrag(await center('.monaco-modal-editor-block.row-actions .tab', 1), [560, 560]); await settle(); await settle();
  await check('a tab pulled out is a window of its own', s => s.windows.length === 2 && s.windows.every(w => w.startsWith('1 tab'))); await shot('12-two-windows');
  await drag(await emptyRow(1), await center('.agent-slot', 0)); await settle();
  await check('the second window goes into a slot', s => s.windows.length === 1 && s.slots.includes('in')); await shot('13-second-parked');
}
if (want('join')) {   // the user, 2026-12-20: two separate browser windows are put together again, by a tab or by the empty row
  await clean(); await click(await center('.agent-slot', 0)); await until(live, 40000); await sleep(2500); await click(await center('.agent-slot', 1)); await sleep(4000);
  const block = '.monaco-modal-editor-block.row-actions', tab = block + ' .tab', apart = async () => { await tabDrag(await center(tab, 1), [760, 420]); await settle(); await settle(); };
  for (const how of ['tab', 'empty row']) {
    await apart(); await check(`apart (${how})`, s => s.windows.length === 2);
    const other = await center(tab, 0), from = how === 'tab' ? await center(tab, 1) : await emptyRow(1); let mark;
    await drag(from.slice(0, 2), [other[0] + 40, other[1]], { hold: async () => { mark = await ev(`!!document.querySelectorAll('.agent-join').length === 2 && !!document.querySelector('.agent-slot-joining')`); await shot('j-' + how.replace(' ', '-')); } }); await settle();
    await check(`put together by its ${how}, marked while over the row: ${mark}`, s => mark && s.windows.length === 1 && s.windows[0].startsWith('2 tab') && !s.slots.includes('in'));
  }
}
if (want('resize')) {   // the user, 2026-12-20: no blurry picture while resizing, no second colour on the edges
  if (!(await state()).windows.length) { await click(await center('.agent-slot', 0)); await until(live, 40000); await sleep(2500); }
  const { execFileSync } = await import('node:child_process'), native = () => { try { const l = execFileSync(process.env.TEMP + '\\ae-canvas-test\\DeskRun.exe', ['list', 'aetest']).toString().split('\n').filter(l => /owner [1-9]\d* Chrome_WidgetWin_1/.test(l)).map(l => l.trim().split(' ').pop().split(',').map(Number)).sort((a, b) => b[2] - a[2])[0]; return l ?? null; } catch { return null; } };
  const r = await center('.row-actions .modal-editor-resizable'), edge = [r[2] + r[4] - 1, r[1]], w0 = native(); let kept = 0, seen = 0; const sizes = [];
  await mouse('mouseMoved', edge, 0); await sleep(500); const hover = await ev(`[...document.querySelectorAll('.row-actions .modal-editor-resizable > .monaco-sash')].map(s => getComputedStyle(s, '::before').backgroundColor).join('|')`);
  await mouse('mousePressed', edge); for (let i = 1; i <= 24; i++) { await mouse('mouseMoved', [edge[0] - i * 8, edge[1]]); await sleep(16); seen++; if (await ev(`!!${live}`)) { kept++; } if (i % 8 === 0) { sizes.push(native()?.[2]); } } await mouse('mouseReleased', [edge[0] - 192, edge[1]]); await settle();
  await check(`resizing keeps the real page: live in ${kept} of ${seen} frames, its width ${w0?.[2]} -> ${sizes.join(' -> ')}`, s => kept === seen && (!w0 || sizes[0] < w0[2] && sizes[2] < sizes[0]) && s.windows[0].endsWith('live'));
  await check(`the edges do not light up (${hover})`, () => hover.split('|').every(c => /, 0\)$/.test(c)));
}
if (want('review')) {
  await clean();   // the findings of the review of 2026-12-20
  const kinds = s => s.slots.split(' ').filter(x => x !== '-').sort().join(' '), escape = async () => { for (const type of ['rawKeyDown', 'keyUp']) { await send('Input.dispatchKeyEvent', { type, key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 }); } await settle(); };
  const fresh = async () => { const k = await ev(`[...document.querySelectorAll('.agent-slot')].findIndex(e => e.classList.contains('empty'))`); await click(await center('.agent-slot', k)); await sleep(3500); return k; };
  while ((await state()).slots.split(' ').filter(s => s !== '-').length < 2) { await fresh(); }
  for (let k; (k = (await state()).slots.split(' ').indexOf('in')) >= 0;) { await click(await center('.agent-slot', k)); await settle(); }
  if ((await state()).windows.length < 2) { await tabDrag(await center('.monaco-modal-editor-block.row-actions .tab', 1), [760, 420]); await settle(); await settle(); }
  const first = (await state()).windows[0].split(' @')[1].split(' ')[0];
  await ev(`document.querySelectorAll('.monaco-modal-editor-block.row-actions .tab')[1].focus()`); await sleep(300); await escape();
  await check('Escape closes no browser window', s => s.windows.length === 2);
  { const slotsBox = await center('.agent-slots'), r = await emptyRow(1); await drag(r, [slotsBox[0], slotsBox[3] + slotsBox[5] + 160]); await settle(); }
  await check('let go over the side bar beside the slots: it stays a window', s => s.windows.length === 2 && !s.slots.includes('in'));
  await ev(`document.querySelectorAll('.monaco-modal-editor-block.row-actions .tab .tab-actions .action-label')[1].click()`); await settle();
  // a parked browser joins a maximized window: it stays maximized
  const k = await fresh(); await click(await center('.agent-slot', k)); await settle();
  for (let i = 0; i < 2 && Number((await state()).windows[0].split(',')[2]) < 1100; i++) { const m = await emptyRow(); for (const clickCount of [1, 2]) { for (const type of ['mousePressed', 'mouseReleased']) { await send('Input.dispatchMouseEvent', { type, x: m[0], y: m[1], button: 'left', buttons: 1, clickCount }); } } await settle(); }
  const big = (await state()).windows[0]; await ev(`document.querySelectorAll('.agent-slot')[${k}].dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, button: 0, buttons: 1, clientX: 60, clientY: 60 })), document.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, clientX: 60, clientY: 60 }))`); await settle();
  await check('joining a maximized window keeps it maximized', s => s.windows.length === 1 && s.windows[0].startsWith('2 tab') && Number(big.split(',')[2]) > 1100 && s.windows[0].split('@')[1] === big.split('@')[1]);
  { const m = await emptyRow(); for (const clickCount of [1, 2]) { for (const type of ['mousePressed', 'mouseReleased']) { await send('Input.dispatchMouseEvent', { type, x: m[0], y: m[1], button: 'left', buttons: 1, clickCount }); } } await settle(); }
  // dragged into a slot by its row: the next new window does not open over the side bar
  for (let i = 0; i < 3 && (await state()).windows.length; i++) { const n = (await state()).slots.split(' ').indexOf('out'); await drag(await emptyRow(), await center('.agent-slot', n)); await settle(); }
  await fresh();
  await check('a new window after a drag into a slot opens clear of the side bar', s => s.windows.length === 1 && Number(s.windows[0].split('@')[1].split(',')[0]) > 60);
}
if (want('edge')) {
  await clean();
  const run = id => ev(`document.querySelector('a.action-label[aria-label^="${id}"]')?.click() ?? 'no button'`), out = s => s.slots.split(' ').filter(x => x === 'out').length;
  if (!(await state()).windows.length) { await click(await center('.agent-slot', 0)); await until(live, 40000); await sleep(2500); }
  let k = (await state()).slots.split(' ').indexOf('out');
  await click(await center('.agent-slot', k)); await settle();
  await run('Open Browser Window'); await settle();
  await check('globe button brings the parked browser back, no second one', s => s.windows.length === 1 && out(s) === 1);
  // a drag taken back: over the side bar and out again
  const t = await emptyRow(), at = await center('.agent-slot', k);
  await mouse('mouseMoved', t, 0); await mouse('mousePressed', t); await path(t, at, 12, p => mouse('mouseMoved', p)); await sleep(300); await path(at, t, 12, p => mouse('mouseMoved', p)); await sleep(700); await mouse('mouseReleased', t); await settle();
  await check('dragged over the side bar and back: a whole live window', s => s.windows.length === 1 && s.windows[0].endsWith('live') && out(s) === 1);
  // two quick clicks on a slot, and a click in mid-flight
  const slot = await center('.agent-slot', k); await click(slot); await sleep(90); await click(slot); await sleep(60); await click(slot); await settle(); await settle();
  await check('fast clicks leave one clean state', s => s.windows.length + s.slots.split(' ').filter(x => x === 'in').length === 1);
  if (!(await state()).windows.length) { await click(await center('.agent-slot', k)); await settle(); }
  // maximized: a double-click on the row, into the slot and back
  const twice = async () => { const m = await emptyRow(); for (const clickCount of [1, 2]) { for (const type of ['mousePressed', 'mouseReleased']) { await send('Input.dispatchMouseEvent', { type, x: m[0], y: m[1], button: 'left', buttons: 1, clickCount }); } } await settle(); };
  for (let i = 0; i < 2 && Number((await state()).windows[0].split(',')[2]) < 1100; i++) { await twice(); }   // a moved window goes back to its own size first
  const big = (await state()).windows[0];
  await click(await center('.agent-slot', k).catch(() => slot)); await settle();
  const parkedBig = await state(); if (!parkedBig.windows.length) { await click(await center('.agent-slot', k)); await settle(); }
  await check(`a maximized window comes back maximized (${big})`, s => s.windows[0] === big && Number(big.split(',')[2]) > 1100);
  await twice();
  // the side bar closes while the window is open: nothing to fly to, everything still works
  const key = async (k, code, modifiers) => { for (const type of ['rawKeyDown', 'keyUp']) { await send('Input.dispatchKeyEvent', { type, key: k, code, windowsVirtualKeyCode: k.toUpperCase().charCodeAt(0), modifiers }); } };
  await key('b', 'KeyB', 2); await sleep(600);
  const hidden = !await ev(`!!document.querySelector('.agent-slots')?.offsetWidth`); await run('Open Browser Window'); await sleep(600);
  await key('b', 'KeyB', 2); await until(`!!document.querySelector('.agent-slots')?.offsetWidth`, 4000); await settle();
  await check(`side bar ${hidden ? 'hidden' : 'NOT hidden'} and shown again: slots kept`, s => hidden && s.windows.length === 1 && out(s) === 1);
  // the section folded and unfolded
  await ev(`[...document.querySelectorAll('.part.sidebar .pane-header')].find(h => /^Browsers/i.test(h.textContent.trim())).click()`); await sleep(500); await ev(`[...document.querySelectorAll('.part.sidebar .pane-header')].find(h => /^Browsers/i.test(h.textContent.trim())).click()`); await sleep(500);
  await check('section folded and unfolded', s => out(s) === 1 && s.windows.length === 1);
  await click(await center('.agent-slot', k)); await settle(); await shot('14-edge-parked');
  await check('still parks after all that', s => s.slots.includes('in') && !s.windows.length);
}
await clean();
await check('closing them frees the slots', s => s.slots === '- -' && !s.windows.length);
if (errors.length) { bad++; console.log('ERRORS ' + errors.slice(0, 5).join('\n').slice(0, 1200)); }
console.log(bad ? `RESULT ${bad} failed` : 'RESULT all passed'); process.exit(bad ? 1 : 0);

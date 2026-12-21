// Drive the throwaway Agent Editor over CDP: open an editor terminal, toggle the canvas, check DOM, screenshot.
import { writeFileSync } from 'node:fs';
const [, , step] = process.argv;
const targets = await (await fetch('http://127.0.0.1:9399/json')).json();
const ws = new WebSocket(targets.find(t => t.type === 'page').webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let n = 0; const pending = new Map();
ws.onmessage = m => { const d = JSON.parse(m.data); if (pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); } };
const send = (method, params = {}) => new Promise(r => { const id = ++n; pending.set(id, r); ws.send(JSON.stringify({ id, method, params })); setTimeout(() => { if (pending.has(id)) { console.log('TIMEOUT', method, JSON.stringify(params).slice(0, 80)); pending.delete(id); r({}); } }, 8000); });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const evalJs = async e => (await send('Runtime.evaluate', { expression: e, returnByValue: true })).result?.result?.value;
const key = async (k, code, vk, mods) => { for (const type of ['rawKeyDown', 'keyUp']) await send('Input.dispatchKeyEvent', { type, key: k, code, windowsVirtualKeyCode: vk, modifiers: mods }); };
const palette = async cmd => { await key('P', 'KeyP', 80, 2 | 8); await sleep(600); await send('Input.insertText', { text: cmd }); await sleep(800); await key('Enter', 'Enter', 13, 0); await sleep(1500); };
const shot = async name => { const r = await send('Page.captureScreenshot', { format: 'png' }); writeFileSync(name, Buffer.from(r.result.data, 'base64')); };
const state = () => evalJs(`JSON.stringify({button: !!document.querySelector('.codicon-agent-canvas'), canvas: !!document.querySelector('.agent-canvas'), cards: document.querySelectorAll('.agent-canvas .ac-card').length, xtermInCard: document.querySelectorAll('.agent-canvas .ac-body .xterm').length, xtermInEditor: document.querySelectorAll('.part.editor .terminal-overflow-guard .xterm').length, lib: typeof AgentCanvas})`);
await send('Page.enable');
if (step === 'term') { await palette('Terminal: Create New Terminal in Editor Area'); await sleep(2500); }
if (step === 'toggle') { await palette('Toggle Agent Canvas'); await sleep(1500); }
if (step === 'type') { for (const ch of 'echo focus-ok') await send('Input.dispatchKeyEvent', { type: 'char', text: ch }); await key('Enter', 'Enter', 13, 0); await sleep(1500); }
const mouse = async (type, x, y, buttons = 1) => send('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' && !buttons ? 'none' : 'left', buttons, clickCount: 1 });
if (step === 'click') { await mouse('mouseMoved', 1150, 750, 0); await mouse('mousePressed', 1150, 750); await mouse('mouseReleased', 1150, 750); await sleep(500); for (const ch of 'echo canvas-ok') await send('Input.dispatchKeyEvent', { type: 'char', text: ch }); await key('Enter', 'Enter', 13, 0); await sleep(1500); }
if (step === 'blankdrag') { await mouse('mouseMoved', 900, 600, 0); await mouse('mousePressed', 900, 600); for (let i = 1; i <= 10; i++) await mouse('mouseMoved', 900 - i * 20, 600 - i * 10); await mouse('mouseReleased', 700, 500); await sleep(800); }
if (step === 'textdrag') { await mouse('mouseMoved', 627, 170, 0); await mouse('mousePressed', 627, 170); for (let i = 1; i <= 10; i++) await mouse('mouseMoved', 627 + i * 15, 170); await mouse('mouseReleased', 777, 170); await sleep(800); }
const typeKeys = async s => { for (const ch of s) { if (ch === ' ') { await send('Input.dispatchKeyEvent', { type: 'keyDown', key: ' ', code: 'Space', windowsVirtualKeyCode: 32, text: ' ' }); await send('Input.dispatchKeyEvent', { type: 'keyUp', key: ' ', code: 'Space', windowsVirtualKeyCode: 32 }); } else { await send('Input.dispatchKeyEvent', { type: 'keyDown', key: ch, text: ch, windowsVirtualKeyCode: ch.toUpperCase().charCodeAt(0) }); await send('Input.dispatchKeyEvent', { type: 'keyUp', key: ch, windowsVirtualKeyCode: ch.toUpperCase().charCodeAt(0) }); } } };
if (step === 'spaces') { await typeKeys('echo a b c'); await sleep(400); await key('Enter', 'Enter', 13, 0); await sleep(1500); }
if (step === 'mouseon') { await key('c', 'KeyC', 67, 2); await sleep(300); for (const ch of 'Write-Host -NoNewline ([char]27+"[?1000h")') await send('Input.dispatchKeyEvent', { type: 'char', text: ch }); await key('Enter', 'Enter', 13, 0); await sleep(1500); }
if (step === 'spacepan') { const before = await evalJs(`document.querySelector('.ac-plane').style.cssText`); await send('Input.dispatchKeyEvent', { type: 'keyDown', key: ' ', code: 'Space', windowsVirtualKeyCode: 32, text: ' ' }); await sleep(300); await mouse('mouseMoved', 800, 400, 0); await mouse('mousePressed', 800, 400); for (let i = 1; i <= 10; i++) await mouse('mouseMoved', 800 + i * 10, 400 + i * 5); await mouse('mouseReleased', 900, 450); await send('Input.dispatchKeyEvent', { type: 'keyUp', key: ' ', code: 'Space', windowsVirtualKeyCode: 32 }); await sleep(800); console.log('plane before', before, 'after', await evalJs(`document.querySelector('.ac-plane').style.cssText`)); }
const chars = async s => { for (const ch of s) await send('Input.dispatchKeyEvent', { type: 'char', text: ch }); };
const card = async () => JSON.parse(await evalJs(`JSON.stringify((() => { const b = document.querySelector('.agent-canvas .ac-card.ac-focus .ac-body').getBoundingClientRect(); return { x: b.left, y: b.top, w: b.width, h: b.height }; })())`));
if (step === 'erase') { await chars('echo x'); const b = await card(); const sx = b.x + b.w / 2, sy = b.y + b.h - 60;
  await send('Input.dispatchKeyEvent', { type: 'keyDown', key: ' ', code: 'Space', windowsVirtualKeyCode: 32, text: ' ' }); await sleep(150);
  await mouse('mouseMoved', sx, sy, 0); await mouse('mousePressed', sx, sy); for (let i = 1; i <= 8; i++) await mouse('mouseMoved', sx - i * 10, sy - i * 5); await mouse('mouseReleased', sx - 80, sy - 40);
  await send('Input.dispatchKeyEvent', { type: 'keyUp', key: ' ', code: 'Space', windowsVirtualKeyCode: 32 }); await sleep(400);
  const b2 = await card(); await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'y', code: 'KeyY', windowsVirtualKeyCode: 89, text: 'y' }); await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'y', code: 'KeyY', windowsVirtualKeyCode: 89 }); await key('Enter', 'Enter', 13, 0); await sleep(1500);
  console.log('card moved on screen by', Math.round(b2.x - b.x), Math.round(b2.y - b.y)); }
if (step === 'altdraw') { const n0 = await evalJs(`document.querySelectorAll('.agent-canvas .ac-card').length`);
  await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: 'Alt', code: 'AltLeft', windowsVirtualKeyCode: 18, modifiers: 1 });
  await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: 420, y: 80, modifiers: 1, button: 'none' }); await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: 420, y: 80, modifiers: 1, button: 'left', buttons: 1, clickCount: 1 });
  for (let i = 1; i <= 8; i++) await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: 420 + i * 50, y: 80 + i * 20, modifiers: 1, button: 'left', buttons: 1 });
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: 820, y: 240, modifiers: 1, button: 'left', buttons: 1, clickCount: 1 });
  await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Alt', code: 'AltLeft', windowsVirtualKeyCode: 18 }); await sleep(2500);
  console.log('cards', n0, '->', await evalJs(`document.querySelectorAll('.agent-canvas .ac-card').length`), 'active', await evalJs(`document.activeElement.className + ' | menubar focused: ' + !!document.activeElement.closest('.menubar')`)); }
if (step === 'altonly') { await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: 'Alt', code: 'AltLeft', windowsVirtualKeyCode: 18, modifiers: 1 }); await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Alt', code: 'AltLeft', windowsVirtualKeyCode: 18 }); await sleep(500); console.log('after plain Alt tap: active', await evalJs(`document.activeElement.className + ' | menubar: ' + !!document.activeElement.closest('.menubar')`)); }
const pos = async () => JSON.parse(await evalJs(`JSON.stringify([...document.querySelectorAll('.agent-canvas .ac-card')].map(c => c.style.left + ',' + c.style.top))`));
const dragFrom = async (x, y, dx, dy, mods = 0) => { await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y, modifiers: mods, button: 'none' }); await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, modifiers: mods, button: 'left', buttons: 1, clickCount: 1 }); for (let i = 1; i <= 20; i++) { await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: x + dx * i / 20, y: y + dy * i / 20, modifiers: mods, button: 'left', buttons: 1 }); await sleep(16); } await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: x + dx, y: y + dy, modifiers: mods, button: 'left', buttons: 1, clickCount: 1 }); await sleep(900); };
if (step === 'snap') { console.log('start', await pos()); await dragFrom(900, 600, 120, 0); console.log('away', await pos()); await dragFrom(1020, 600, -112, 0); console.log('back', await pos(), 'audio', await evalJs(`JSON.stringify({n: __ac.length, state: __ac[0]?.state, errs: __errs})`)); }
if (step === 'group') { console.log('before', await pos()); await dragFrom(900, 600, 0, 120, 2); console.log('after ctrl-drag', await pos(), 'errs', await evalJs(`JSON.stringify(__errs)`)); }
const audio = () => evalJs(`JSON.stringify({ctx: __ctx.map(c => c.state), started: __started, live: __live.size, errs: __errs})`);
if (step === 'hum') { await dragFrom(900, 600, 200, 0); console.log('moved away, released:', await audio());
  const x = 1100, y = 600; await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y, button: 'none' }); await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1 });
  for (let i = 1; i <= 20; i++) { await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: x - 190 * i / 20, y, button: 'left', buttons: 1 }); await sleep(30); if (i === 15) console.log('approaching, held:', await audio()); }
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: x - 190, y, button: 'left', buttons: 1, clickCount: 1 }); await sleep(300); console.log('0.3 s after release:', await audio());
  await sleep(2500); console.log('2.8 s after release:', await audio(), 'cards', await pos(), 'linked', await evalJs(`document.querySelectorAll('.ac-card.ac-linked').length`)); }
if (step === 'rename') { await palette('Terminal: Rename'); await sleep(800); await send('Input.insertText', { text: '3' }); await key('Enter', 'Enter', 13, 0); await sleep(1000); }
if (step === 'peek') { await dragFrom(900, 600, -500, 60); const b = await card(); await mouse('mouseMoved', b.x + 200, b.y + 100, 0); await sleep(150); await mouse('mouseMoved', b.x + 210, b.y + 110, 0); await sleep(900);
  console.log('peek', await evalJs(`JSON.stringify({cards: [...document.querySelectorAll('.ac-card')].map(c => c.style.left + ',' + c.style.top + ' z' + c.style.zIndex), on: !!document.querySelector('.ac-peek.ac-on'), chips: [...document.querySelectorAll('.ac-peek > *')].map(c => ({text: c.textContent, canvas: !!c.querySelector('canvas'), html: c.outerHTML.slice(0, 160)}))})`)); }
if (step === 'overlap') { const r = JSON.parse(await evalJs(`JSON.stringify([...document.querySelectorAll('.agent-canvas .ac-card')].map(c => { const b = c.querySelector('.ac-body').getBoundingClientRect(); return { f: c.classList.contains('ac-focus'), x: b.left, y: b.top, w: b.width, h: b.height, t: c.querySelector('.ac-title,.name')?.textContent }; }))`));
  const top = r.find(c => c.f), other = r.find(c => !c.f && c.x > 0 && c.y > 0 && c.x + c.w < 1500 && c.y + c.h < 940) || r.find(c => !c.f);
  console.log('cards', JSON.stringify(r)); const sx = top.x + top.w / 2, sy = top.y + top.h - 30;
  await dragFrom(sx, sy, other.x + 120 - top.x, other.y + 80 - top.y);
  const b = await card(); await mouse('mouseMoved', b.x + 300, b.y + 150, 0); await sleep(100); await mouse('mouseMoved', b.x + 310, b.y + 160, 0); await sleep(900);
  console.log('peek', await evalJs(`JSON.stringify({on: !!document.querySelector('.ac-peek.ac-on'), chips: [...document.querySelectorAll('.ac-peek > *')].map(c => ({text: c.textContent, canvas: !!c.querySelector('canvas'), work: c.className}))})`)); }
if (step === 'busy') { await chars('echo esc to interrupt'); await key('Enter', 'Enter', 13, 0); await sleep(1800);
  const b = await card(); await mouse('mouseMoved', b.x + 300, b.y + 150, 0); await sleep(100); await mouse('mouseMoved', b.x + 310, b.y + 160, 0); await sleep(700);
  const chip = JSON.parse(await evalJs(`JSON.stringify((() => { const c = document.querySelector('.ac-peek > *'); const r = c.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })())`));
  await mouse('mouseMoved', chip.x, chip.y, 0); await mouse('mousePressed', chip.x, chip.y); await mouse('mouseReleased', chip.x, chip.y); await sleep(1200);
  const b2 = await card(); await mouse('mouseMoved', b2.x + 100, b2.y + 100, 0); await sleep(100); await mouse('mouseMoved', b2.x + 110, b2.y + 110, 0); await sleep(900);
  console.log('peek', await evalJs(`JSON.stringify([...document.querySelectorAll('.ac-peek > *')].map(c => ({text: c.textContent, cls: c.className, spores: c.querySelectorAll('.ac-work i').length})))`)); }
if (step === 'busy2') { await chars('echo esc to interrupt'); await sleep(1800);
  const r = JSON.parse(await evalJs(`JSON.stringify([...document.querySelectorAll('.agent-canvas .ac-card')].map(c => { const b = c.querySelector('.ac-body').getBoundingClientRect(); return { f: c.classList.contains('ac-focus'), x: b.left, y: b.top, w: b.width, h: b.height }; }))`));
  const busyCard = r.find(c => c.f), other = r.find(c => !c.f);
  const ox = other.x + other.w - 60, oy = other.y + other.h - 30; await dragFrom(ox, oy, busyCard.x + 120 - other.x, busyCard.y + 80 - other.y);
  const b = await card(); await mouse('mouseMoved', b.x + 300, b.y + 150, 0); await sleep(100); await mouse('mouseMoved', b.x + 310, b.y + 160, 0); await sleep(900);
  console.log('peek', await evalJs(`JSON.stringify([...document.querySelectorAll('.ac-peek > *')].map(c => ({text: c.textContent, cls: c.className, spores: c.querySelectorAll('.ac-work i').length})))`)); }
if (step === 'idle') { const r = JSON.parse(await evalJs(`JSON.stringify((() => { const c = [...document.querySelectorAll('.agent-canvas .ac-card')].find(c => !c.classList.contains('ac-focus')); const b = c.getBoundingClientRect(); return { x: b.left + 40, y: b.bottom - 40 }; })())`));
  await mouse('mouseMoved', r.x, r.y, 0); await mouse('mousePressed', r.x, r.y); await mouse('mouseReleased', r.x, r.y); await sleep(500);
  await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 }); await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 }); await sleep(1800);
  for (const sel of ['.ac-card.ac-focus', '.ac-card:not(.ac-focus)']) { const h = JSON.parse(await evalJs(`JSON.stringify((() => { const b = document.querySelector('.agent-canvas ${sel}').getBoundingClientRect(); return { x: b.left + 60, y: b.top + 60 }; })())`));
    await mouse('mouseMoved', h.x, h.y, 0); await sleep(100); await mouse('mouseMoved', h.x + 5, h.y + 5, 0); await sleep(800);
    console.log('hover', sel, await evalJs(`JSON.stringify([...document.querySelectorAll('.ac-peek.ac-on > *')].map(c => ({text: c.textContent, cls: c.className, spores: c.querySelectorAll('.ac-work i').length})))`)); } }
if (step === 'long') { await mouse('mouseMoved', 900, 500, 0); await mouse('mousePressed', 900, 500); await mouse('mouseReleased', 900, 500); await sleep(300);
  for (const ch of "1..12 | % { 'line ' + \$_ + ' ' + ('abcdefghij ' * 14) }") await send('Input.dispatchKeyEvent', { type: 'char', text: ch }); await key('Enter', 'Enter', 13, 0); await sleep(1500); }
if (step === 'title7') { await mouse('mouseMoved', 900, 500, 0); await mouse('mousePressed', 900, 500); await mouse('mouseReleased', 900, 500); await sleep(300);
  for (const ch of '[Console]::Title = "7"') await send('Input.dispatchKeyEvent', { type: 'char', text: ch }); await key('Enter', 'Enter', 13, 0); await sleep(35000); }
if (step === 'draw') { await mouse('mouseMoved', 420, 80, 0); await mouse('mousePressed', 420, 80); for (let i = 1; i <= 10; i++) await mouse('mouseMoved', 420 + i * 40, 80 + i * 15); await mouse('mouseReleased', 820, 230); await sleep(3000); }
if (step === 'close') { const r = JSON.parse(await evalJs(`(() => { const c = [...document.querySelectorAll('.agent-canvas .ac-card')].pop(); const b = c.getBoundingClientRect(); return JSON.stringify({x: b.right - 10, y: b.top + 10, sel: c.querySelector('.ac-x')?.className}); })()`)); console.log('close at', r); await mouse('mouseMoved', r.x, r.y, 0); await sleep(300); const b = JSON.parse(await evalJs(`(() => { const e = [...document.querySelectorAll('.agent-canvas .ac-card')].pop().querySelector('.ac-x'); const b = e.getBoundingClientRect(); return JSON.stringify({x: b.left + b.width / 2, y: b.top + b.height / 2}); })()`)); await mouse('mouseMoved', b.x, b.y, 0); await mouse('mousePressed', b.x, b.y); await mouse('mouseReleased', b.x, b.y); await sleep(2000); }
console.log(step, await state(), await evalJs(`JSON.stringify({tabs: document.querySelectorAll('.part.editor .tab').length})`));
await shot(`${step}.png`);
ws.close();

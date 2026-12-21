// Windows node: Ctrl+click file names in the throwaway's zz-filepopup agent tab and check the floating window.
//   node click-test.mjs <windows path printed on row 4> <screenshot prefix>     (PORT env, default 9399)
// Rows printed by click-test.sh: 1 "● Read(sub/rel.ts)"  2 "see notes.md for more"  3 "  ⎿  pic.png"  4 <C:\ path>  5 </mnt/c path>
import { writeFileSync } from 'node:fs';
const port = process.env.PORT || 9399, [, , WINF, SHOT] = process.argv;
const page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page' && t.url.includes('workbench'));
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let n = 0; const pending = new Map();
ws.onmessage = m => { const d = JSON.parse(m.data); pending.get(d.id)?.(d.result); pending.delete(d.id); };
const send = (method, params = {}) => new Promise(r => { const id = ++n; pending.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const js = async e => (await send('Runtime.evaluate', { expression: e, returnByValue: true, awaitPromise: true }))?.result?.value;
const until = async (f, ms = 10000) => { const t = Date.now(); while (Date.now() - t < ms) { const v = await f(); if (v) return v; await sleep(200); } return null; };
const shot = async name => writeFileSync(`${SHOT}-${name}.png`, Buffer.from((await send('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
const results = []; const check = (id, ok, what) => { results.push(`${ok ? 'PASS' : 'FAIL'} ${id} ${what}`); };

const mouse = (type, x, y, modifiers = 0, buttons = 0) => send('Input.dispatchMouseEvent', { type, x, y, modifiers, button: type === 'mouseMoved' ? 'none' : 'left', buttons, clickCount: type === 'mouseMoved' ? 0 : 1 });
async function ctrlClick(x, y) {   // hover first: the terminal finds links for the line under the mouse
  await mouse('mouseMoved', x - 3, y); await sleep(150); await mouse('mouseMoved', x, y, 2); await sleep(700);
  await mouse('mousePressed', x, y, 2, 1); await mouse('mouseReleased', x, y, 2, 0);
}
async function click(x, y) { await mouse('mouseMoved', x, y); await mouse('mousePressed', x, y, 0, 1); await mouse('mouseReleased', x, y, 0, 0); }
async function key(k, code, modifiers = 0) {
  for (const type of ['rawKeyDown', 'keyUp']) await send('Input.dispatchKeyEvent', { type, key: k, code: k, windowsVirtualKeyCode: code, modifiers });
}

const floating = () => js(`(() => { const b = document.querySelector('.monaco-modal-editor-block'); if (!b) return null;
  const r = b.querySelector('.modal-editor-resizable').getBoundingClientRect(), cs = getComputedStyle(b);
  return { floating: b.classList.contains('floating'), bg: cs.backgroundColor, pe: cs.pointerEvents,
    title: b.querySelector('.modal-editor-title')?.textContent.trim(), tabs: [...b.querySelectorAll('.tab .label-name')].map(t => t.textContent.trim()),
    image: [...document.querySelectorAll('.webview-overlay-modal iframe.webview')].some(i => { const q = i.getBoundingClientRect(), p = b.querySelector('.modal-editor-resizable').getBoundingClientRect();
      return getComputedStyle(i).visibility === 'visible' && q.width > 50 && q.left >= p.left && q.right <= p.right && q.top >= p.top && q.bottom <= p.bottom; }), radius: getComputedStyle(b.querySelector('.modal-editor-part')).borderTopLeftRadius,
    x: r.left, y: r.top, w: r.width, h: r.height, win: [innerWidth, innerHeight] }; })()`);
const mainTabs = () => js(`[...document.querySelectorAll('.part.editor .tabs-container .tab')].filter(t => !t.closest('.modal-editor-part')).length`);

// The agent tab: wait for it, focus it, and find where row r of the terminal is on screen.
const term = await until(() => js(`(() => { const t = [...document.querySelectorAll('.part.editor .tab')].find(t => t.textContent.includes('zz-filepopup'));
  if (!t) return null; t.click(); const s = [...document.querySelectorAll('.xterm-screen')].find(e => e.offsetParent); if (!s) return null;
  const r = s.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height }; })()`), 30000);
if (!term) { console.log('FAIL setup: no zz-filepopup tab'); process.exit(1); }
await sleep(1500);
// Cell size: the terminal's pixel size over the tmux client's size in cells (tmux status is off, one pane).
const { execFileSync } = await import('node:child_process');
const [cols, rows] = String(execFileSync('wsl.exe', ['-e', 'tmux', 'list-clients', '-t', '=zz-filepopup', '-F', '#{client_width} #{client_height}'])).trim().split('\n')[0].split(' ').map(Number);
const cell = { w: term.w / cols, h: term.h / rows };
const at = (col, row) => [term.x + (col + 0.5) * cell.w, term.y + (row - 0.5) * cell.h];
const mainBefore = await mainTabs();
await shot('0-before');

// B1: relative path in a tool line
await ctrlClick(...at(9, 1));
let f = await until(async () => { const v = await floating(); return v?.title && v; });
check('B1', f?.floating && /rel\.ts/.test(f.title + f.tabs), `Read(sub/rel.ts) -> floating window ${JSON.stringify(f && { title: f.title, tabs: f.tabs })}`);
check('B3', f && f.bg === 'rgba(0, 0, 0, 0)' && f.pe === 'none' && Math.abs(f.w - f.win[0] * 0.5) < 40, `medium, no dim: ${f && `${Math.round(f.w)}x${Math.round(f.h)} of ${f.win}, bg ${f.bg}`}`);
check('B13', f?.radius === '0px', `square corners: radius ${f?.radius}`);
await shot('1-open');

// B3: a click on the chat behind reaches it and the window stays
await click(term.x + 20, term.y + term.h - 20); await sleep(400);
check('B3b', !!(await floating()), 'click on the terminal behind: floating window stays');

// B8: a bare name opens as a second tab in the same window
await ctrlClick(...at(6, 2));
f = await until(async () => { const v = await floating(); return v?.tabs.length >= 2 && v; });
check('B8', f?.tabs.length === 2, `notes.md -> second tab ${JSON.stringify(f?.tabs)}`);

// B4: image
await ctrlClick(...at(7, 3));
const t4 = Date.now();
f = await until(async () => { const v = await floating(); return v?.tabs.some(t => t.includes('pic.png')) && v?.image && v; }, 20000);
check('B4', !!f, `pic.png -> floating tab with image preview after ${Date.now() - t4} ms ${JSON.stringify(f?.tabs)}`);
await sleep(800); await shot('2-image');

// B7: a Windows path (the editor's own link) opens floating too, and no main-area tab is added
await ctrlClick(...at(10, 4));
f = await until(async () => { const v = await floating(); return v?.tabs.some(t => t.includes('win.txt')) && v; });
check('B7', !!f && (await mainTabs()) === mainBefore, `${WINF} -> floating ${JSON.stringify(f?.tabs)}, main tabs ${mainBefore} -> ${await mainTabs()}`);

// B6: a WSL path (/mnt/c/...) goes through the extension and opens floating
await ctrlClick(...at(12, 5));
f = await until(async () => { const v = await floating(); return v?.tabs.some(t => t.includes('wsl.txt')) && v; });
check('B6', !!f, `/mnt/c/.../wsl.txt -> floating ${JSON.stringify(f?.tabs)}`);

// B2: drag the header
f = await floating();
const hx = f.x + f.w / 2, hy = f.y + 12, dx = f.x + f.w / 2 < f.win[0] / 2 ? 120 : -120, dy = f.y + f.h / 2 < f.win[1] / 2 ? 80 : -80;
await mouse('mouseMoved', hx, hy); await mouse('mousePressed', hx, hy, 0, 1);
for (let i = 1; i <= 10; i++) { await mouse('mouseMoved', hx + dx * i / 10, hy + dy * i / 10, 0, 1); await sleep(16); }
await mouse('mouseReleased', hx + dx, hy + dy, 0, 0); await sleep(300);
const moved = await floating();
check('B2', Math.abs(moved.x - (f.x + dx)) < 3 && Math.abs(moved.y - (f.y + dy)) < 3, `drag: (${Math.round(f.x)},${Math.round(f.y)}) -> (${Math.round(moved.x)},${Math.round(moved.y)})`);

// B9: opening an editor in the main area keeps the floating window
await js(`document.querySelector('.part.editor .tab:not(.modal-editor-part .tab)')?.click()`);
await click(term.x + 20, term.y + 20); await sleep(300);
check('B9', !!(await floating()), 'main-area activity: floating window stays');

// B2b: Esc closes it (focus inside it), B10: reopening restores the moved position
await click(moved.x + moved.w / 2, moved.y + moved.h / 2); await sleep(200);
await key('Escape', 27); await sleep(500);
check('B2b', !(await floating()), 'Esc closes the floating window');
await shot('3-closed');
await ctrlClick(...at(6, 2));
f = await until(floating);
check('B10', f && Math.abs(f.x - moved.x) < 3 && Math.abs(f.y - moved.y) < 3, `reopened at (${f && Math.round(f.x)},${f && Math.round(f.y)}), moved to (${Math.round(moved.x)},${Math.round(moved.y)})`);
const quickOpen = () => js(`(() => { const q = document.querySelector('.quick-input-widget'); return !!q && getComputedStyle(q).display !== 'none'; })()`);

// B20: shortcuts work with focus inside the floating window (Ctrl+P opens Quick Open)
await click(f.x + f.w / 2, f.y + f.h / 2); await sleep(300);
await key('p', 80, 2);
check('B20', !!(await until(quickOpen, 3000)), 'Ctrl+P inside the floating window opens Quick Open');
await key('Escape', 27); await sleep(400);

// B21: Ctrl+W in a main-area editor closes that editor, not the floating file
const titleBefore = await js(`document.querySelector('.monaco-modal-editor-block .modal-editor-title')?.textContent.trim()`);
await click(term.x + 20, term.y + 20); await sleep(300);
await key('P', 80, 2 | 8); await until(quickOpen, 3000);
await send('Input.insertText', { text: 'New Untitled Text File' }); await sleep(800);
await key('Enter', 13);
const opened = await until(async () => (await mainTabs()) === mainBefore + 1, 5000);
await sleep(500); await key('w', 87, 2); await sleep(800);
const titleAfter = await js(`document.querySelector('.monaco-modal-editor-block .modal-editor-title')?.textContent.trim()`);
check('B21', opened && (await mainTabs()) === mainBefore && titleAfter === titleBefore, `untitled opened in main (${!!opened}), Ctrl+W there: main tabs back to ${await mainTabs()}, floating still "${titleAfter}"`);

// B12: Settings opened while the floating window is open: the floating window closes, Settings blocks and dims as before
await key(',', 188, 2); await sleep(1500);
const s = await floating();
check('B12', s && !s.floating && s.bg !== 'rgba(0, 0, 0, 0)', `Settings modal: floating=${s?.floating} bg ${s?.bg}`);
await shot('4-settings');
await key('Escape', 27);

console.log(results.join('\n'));
ws.close();
process.exit(results.some(r => r.startsWith('FAIL')) ? 1 : 0);

// The page's gestures, checked in the throwaway editor over the Chrome DevTools Protocol (Windows
// node 22+): node gestures.js [port]. Mouse input goes to the workbench page, like a real pointer;
// the editor's own drags are intercepted, so no system drag starts. Prints one line per check and
// exits 1 when one fails. Run it through run.sh, which starts the throwaway on a copy of voices.json.
const port = process.argv[2] || 9398;
const sleep = ms => new Promise(r => setTimeout(r, ms));
function session(url) {
  const ws = new WebSocket(url);
  let id = 0;
  const waiting = new Map(), events = {};
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); }
    else if (m.method && events[m.method]) events[m.method](m.params);
  };
  const send = (method, params = {}) => new Promise(r => { const n = ++id; waiting.set(n, r); ws.send(JSON.stringify({ id: n, method, params })); });
  return new Promise(r => { ws.onopen = () => r({ send, events }); });
}
setTimeout(() => { console.log('FAIL timeout'); process.exit(1); }, 150000);

(async () => {
  const all = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
  const wb = await session(all.find(t => t.type === 'page' && /workbench/.test(t.url)).webSocketDebuggerUrl);
  // The page's own script scope (its top-level names: audio, hush, data) is one execution context of a webview frame.
  let page;
  for (const f of all.filter(t => t.type === 'iframe')) {
    const c = await session(f.webSocketDebuggerUrl), ctx = [];
    c.events['Runtime.executionContextCreated'] = p => ctx.push(p.context.id);
    await c.send('Runtime.enable');
    await sleep(300);
    for (const contextId of ctx) {
      const run = async expression => {
        const r = await c.send('Runtime.evaluate', { expression, contextId, awaitPromise: true, returnByValue: true });
        if (r.result.exceptionDetails) throw new Error((r.result.exceptionDetails.exception || {}).description || 'page error');
        return r.result.result.value;
      };
      if (await run(`typeof audio !== 'undefined' && typeof render === 'function'`).catch(() => false) === true) page = run;
    }
    if (page) break;
  }
  if (!page) throw new Error('the Voice Library page is not open');
  const host = (await wb.send('Runtime.evaluate', { returnByValue: true, expression: `(() => { const f = [...document.querySelectorAll('iframe.webview')].filter(f => f.offsetWidth).sort((a, b) => b.offsetWidth - a.offsetWidth)[0].getBoundingClientRect(); return [f.x, f.y]; })()` })).result.result.value;
  const CARD = `const card = (n, box = 'grid') => [...document.querySelectorAll('#' + box + ' .card')].find(c => c.querySelector('.nm').textContent === n);`;
  const p = js => page(`(() => { ${CARD} return (${js}); })()`);
  const rect = async el => { const r = await p(`(r => [r.x, r.y, r.width, r.height])((${el}).getBoundingClientRect())`); return [host[0] + r[0], host[1] + r[1], r[2], r[3]]; };
  const mouse = (type, x, y) => wb.send('Input.dispatchMouseEvent', { type, x, y, button: 'left', buttons: type === 'mouseReleased' || type === 'mouseMoved0' ? 0 : 1, clickCount: 1 });
  const click = async el => { const [x, y, w, h] = await rect(el); await mouse('mousePressed', x + w / 2, y + h / 2); await mouse('mouseReleased', x + w / 2, y + h / 2); };
  // Press at a point of the element, wait, move by the steps, release (unless told not to); returns the last point.
  const drag = async (el, fx, steps, { hold = 0, release = true } = {}) => {
    const [x, y, w, h] = await rect(el);
    let px = x + w * fx, py = y + h / 2;
    await mouse('mousePressed', px, py);
    if (hold) await sleep(hold);
    for (const [dx, dy] of steps) { px += dx; py += dy; await mouse('mouseMoved', px, py); await sleep(22); }
    if (release) await mouse('mouseReleased', px, py);
    return [px, py];
  };
  const SWIPE = [3, 6, 9, 12, 12, 12, 12];
  await wb.send('Input.setInterceptDrags', { enabled: true });
  let native = false;
  wb.events['Input.dragIntercepted'] = () => { native = true; };
  let failed = 0;
  const check = (name, ok, detail = '') => { console.log((ok ? 'PASS ' : 'FAIL ') + name + (detail ? '  ' + detail : '')); if (!ok) failed++; };
  const names = (box = 'grid') => p(`[...document.querySelectorAll('#${box} .nm')].map(n => n.textContent)`);

  const lib = await names();
  check('your voices are listed', lib.length > 3, lib.length + ' cards');
  const [a, b, c] = lib;

  // a sample starts at its first sound, after the wake tone
  const started = await p(`new Promise(done => { const t0 = performance.now(); audio.addEventListener('playing', () => done([Math.round(performance.now() - t0), audio.currentTime, !!hush]), { once: true }); setTimeout(() => done(null), 8000); document.querySelector('#grid .play:not(:disabled)').click(); })`);
  check('a sample starts at 0 with the output awake', !!started && started[1] === 0 && started[2] && started[0] >= 240, JSON.stringify(started));
  await p(`(stop(), 1)`);

  // swipe left opens the trash, a click on the card closes it
  await drag(`card(${JSON.stringify(a)})`, .6, SWIPE.map(s => [-s, 0])); await sleep(550);
  check('swipe left opens the trash on the right', await p(`(c => c.classList.contains('open') && Math.round(new DOMMatrix(getComputedStyle(c.querySelector('.face')).transform).m41) === -56)(card(${JSON.stringify(a)}))`) && !native);
  await click(`card(${JSON.stringify(a)}).querySelector('.who')`); await sleep(550);
  check('a click on the card closes it', await p(`!card(${JSON.stringify(a)}).classList.contains('open')`));

  // hold, then slide: volume
  const end = await drag(`card(${JSON.stringify(b)}).querySelector('.who')`, .5, [[-10, 0], [-20, 0], [-20, 0], [-14, 0]], { hold: 500, release: false });
  check('hold and slide shows the volume track', await p(`(c => c.classList.contains('voluming') && c.querySelector('.lvl').textContent === '60%')(card(${JSON.stringify(b)}))`) && !native);
  await mouse('mouseReleased', end[0], end[1]); await sleep(2500);
  check('the volume is kept', await p(`(c => !c.classList.contains('voluming') && c.querySelector('.lvl').textContent === '60%' && data.voices.find(v => v.name === ${JSON.stringify(b)}).vol === .6)(card(${JSON.stringify(b)}))`));

  // a swipe that leaves the card carries it to another place
  const far = await drag(`card(${JSON.stringify(a)})`, .5, [[-3, 0], [-6, 0], [-10, 0], [-30, 0], [-40, 0], [-40, 0], [-40, 0], [-30, 0]], { release: false });
  check('a swipe that leaves the card carries it', await p(`document.body.classList.contains('carrying') && !!document.querySelector('.drag-ghost.carry') && document.querySelectorAll('.card.dragging').length === 1`) && !native);
  const [tx, ty, tw, th] = await rect(`card(${JSON.stringify(c)})`);
  for (let i = 1; i <= 8; i++) { await mouse('mouseMoved', far[0] + (tx + tw / 2 - far[0]) * i / 8, far[1] + (ty + th / 2 - far[1]) * i / 8); await sleep(40); }
  await sleep(500); await mouse('mouseMoved', tx + tw / 2 + 2, ty + th / 2); await sleep(200); await mouse('mouseReleased', tx + tw / 2 + 2, ty + th / 2); await sleep(2500);
  const moved = await names();
  check('the carried card took the other place', moved.indexOf(a) === 2 && moved.length === lib.length, moved.slice(0, 4).join(', '));

  // the find screen: opens from the button, lists only voices that are not yours, more as it scrolls
  await click(`$('add')`);
  for (let i = 0; i < 200 && await p(`$('sheet').hidden`); i++) await sleep(50);
  await sleep(1200);
  check('the find screen opens and names the tab', await p(`!$('sheet').hidden && document.body.classList.contains('sheet-on')`) && /Find Voices/.test((await wb.send('Runtime.evaluate', { returnByValue: true, expression: `[...document.querySelectorAll('.tab')].map(t => t.textContent).join('|')` })).result.result.value));
  check('it lists no voice that is yours', await p(`![...$('rows').children].some(c => data.voices.some(v => v.id === c.dataset.id))`));
  const n0 = await p(`$('rows').children.length`);
  for (let i = 0; i < 4; i++) { await p(`($('sheet').scrollTop = 1e7, 1)`); await sleep(250); }
  check('scrolling draws more voices', await p(`$('rows').children.length`) > n0, n0 + ' -> ' + await p(`$('rows').children.length`));
  await p(`($('sheet').scrollTop = 0, 1)`); await sleep(200);

  // swipe right opens the add button; adding takes the card off the list and puts the voice with yours
  const pick = await p(`document.querySelector('#rows .nm').textContent`), pickId = await p(`document.querySelector('#rows .card').dataset.id`);
  native = false;
  await drag(`document.querySelector('#rows .card')`, .5, SWIPE.map(s => [s, 0])); await sleep(550);
  check('swipe right opens the add button on the left', await p(`document.querySelector('#rows .card').classList.contains('open')`) && !native);
  await click(`document.querySelector('#rows .card .act')`); await sleep(300);
  check('the add button turns into a check', await p(`!!document.querySelector('#rows .card .act path[d^="M3.2 8.6"]')`));
  await sleep(700);
  check('the added card leaves and the rest glide up', await p(`document.querySelector('#rows .card').dataset.id !== ${JSON.stringify(pickId)} && [...$('rows').children].some(c => c.getAnimations().length)`));
  await sleep(6000);

  // back: the screen folds into the button, your voices come back with the new one
  await p(`($('sheet').scrollTop = 500, 1)`);
  await click(`$('add')`); await sleep(200);
  check('the strip behind the button stays while the screen closes', await p(`document.body.classList.contains('sheet-closing') && getComputedStyle($('tools'), '::before').opacity === '1'`));
  await sleep(700);
  check('back on your voices at full strength', await p(`$('sheet').hidden && getComputedStyle($('lib')).opacity === '1' && !$('rows').children.length`));
  const mine = await p(`(data.voices.find(v => v.id === ${JSON.stringify(pickId)}) || {}).name`);
  check('the added voice is yours, under a short name', !!mine && mine.length <= pick.length, pick + ' -> ' + mine);

  // delete it again: swipe left, trash; the others close the gap
  if (mine) {
    await drag(`card(${JSON.stringify(mine)})`, .6, SWIPE.map(s => [-s, 0])); await sleep(550);
    await click(`card(${JSON.stringify(mine)}).querySelector('.act')`); await sleep(450);
    const gliding = await p(`[...$('grid').children].filter(c => c.getAnimations().length).length`);
    await sleep(4000);
    check('the trash deletes the voice', !(await names()).includes(mine) && await p(`!data.voices.some(v => v.id === ${JSON.stringify(pickId)})`), 'gliding cards: ' + gliding);
  }
  // a double-click on the empty tab strip moves the page into a window of its own, not an empty file
  const w = async expression => (await wb.send('Runtime.evaluate', { expression, returnByValue: true })).result.result.value;
  const pages = async () => (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).filter(t => t.type === 'page');
  const had = (await pages()).map(t => t.id);
  const [sx, sy] = await w(`(r => [r.right - 200, r.top + r.height / 2])(document.querySelector('.part.editor .title').getBoundingClientRect())`);
  for (const clickCount of [1, 2]) { await wb.send('Input.dispatchMouseEvent', { type: 'mousePressed', x: sx, y: sy, button: 'left', clickCount }); await wb.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: sx, y: sy, button: 'left', clickCount }); }
  await sleep(3500);
  const own = (await pages()).find(t => !had.includes(t.id));
  const win = own && await session(own.webSocketDebuggerUrl);
  const o = async expression => (await win.send('Runtime.evaluate', { expression, returnByValue: true })).result.result.value;
  check('a double-click on the tab strip moves the page into its own window', !!win && await o(`[...document.querySelectorAll('.tab .label-name')].map(t => t.textContent).join() === 'Voice Library' && !!document.querySelector('iframe.webview, .webview')`)
    && await w(`!document.querySelector('.part.editor .tab') && !document.querySelector('.monaco-modal-editor-block')`));
  check('that window has no title bar, window buttons or status bar', !!win && await o(`document.body.classList.contains('agent-page-window') && getComputedStyle(document.querySelector('.part.titlebar')).display === 'none' && getComputedStyle(document.querySelector('.part.statusbar')).display === 'none' && document.querySelector('.part.editor').getBoundingClientRect().top === 0`));
  // the snap back in: agent-pop.js sends this key chord when the window stops on the main window's corner
  if (win) { await o(`(document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'F10', code: 'F10', keyCode: 121, ctrlKey: true, altKey: true, shiftKey: true, bubbles: true })), 1)`); await sleep(2500); }
  check('it goes back into the main window as a tab', !!win && !(await pages()).some(t => t.id === own.id) && await w(`[...document.querySelectorAll('.part.editor .tab .label-name')].map(t => t.textContent).join() === 'Voice Library'`));
  await wb.send('Input.setInterceptDrags', { enabled: false });
  console.log(failed ? `${failed} FAILED` : 'ALL PASS');
  process.exit(failed ? 1 : 0);
})().catch(e => { console.log('FAIL ' + e.message); process.exit(1); });

// Drives a throwaway Agent Editor over the Chrome DevTools Protocol (Windows node 22+):
//   node drive.js <port> <step> [arg]
// steps: wait (until the workbench page is up), cmd "<palette text>", shot <file.png>,
//        eval "<js in the workbench page>", webview "<js in the Voice Library webview's document>"
const [port, step, raw] = process.argv.slice(2);
// An argument starting with @ is read from that file (cmd.exe mangles some quoting).
const arg = raw && raw.startsWith('@') ? require('fs').readFileSync(raw.slice(1), 'utf8') : raw;
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function targets() {
  return (await fetch(`http://127.0.0.1:${port}/json`)).json();
}

async function connect(match) {
  for (let i = 0; i < 60; i++) {
    try {
      const t = (await targets()).find(match);
      if (t) return session(t.webSocketDebuggerUrl);
    } catch {}
    await sleep(500);
  }
  throw new Error('no target');
}

function session(url) {
  const ws = new WebSocket(url);
  let id = 0;
  const waiting = new Map();
  const events = {};
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); }
    else if (m.method && events[m.method]) events[m.method](m.params);
  };
  const send = (method, params = {}) => new Promise(r => { const n = ++id; waiting.set(n, r); ws.send(JSON.stringify({ id: n, method, params })); });
  return new Promise(r => { ws.onopen = () => r({ send, events, close: () => ws.close() }); });
}

const workbench = t => t.type === 'page' && /workbench/.test(t.url);

async function evaluate(s, expr) {
  const r = await s.send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
  return r.result.exceptionDetails ? 'ERROR ' + JSON.stringify(r.result.exceptionDetails) : r.result.result.value;
}

async function key(s, k, code, vk, modifiers = 0) {
  for (const type of ['keyDown', 'keyUp']) await s.send('Input.dispatchKeyEvent', { type, key: k, code, windowsVirtualKeyCode: vk, modifiers });
}

setTimeout(() => { console.error('timeout'); process.exit(2); }, 60000);

(async () => {
  const s = await connect(workbench);
  if (step === 'wait') {
    for (let i = 0; i < 60; i++) {
      if (await evaluate(s, `!!document.querySelector('.monaco-workbench .part.editor')`)) break;
      await sleep(500);
    }
    console.log('workbench up');
  } else if (step === 'cmd') {
    await key(s, 'F1', 'F1', 112);
    await sleep(600);
    await s.send('Input.insertText', { text: arg });
    await sleep(800);
    await key(s, 'Enter', 'Enter', 13);
    console.log('ran', arg);
  } else if (step === 'shot') {
    await s.send('Page.bringToFront');
    const r = await s.send('Page.captureScreenshot', { format: 'png', fromSurface: true });
    require('fs').writeFileSync(arg, Buffer.from(r.result.data, 'base64'));
    console.log('saved', arg);
  } else if (step === 'type') {
    await key(s, 'a', 'KeyA', 65, 2);
    await s.send('Input.insertText', { text: arg });
    await sleep(300);
    await key(s, 'Enter', 'Enter', 13);
    console.log('typed', arg);
  } else if (step === 'click') {
    const [x, y] = arg.split(',').map(Number);
    for (const type of ['mousePressed', 'mouseReleased']) await s.send('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1 });
    console.log('clicked', arg);
  } else if (step === 'eval') {
    console.log(JSON.stringify(await evaluate(s, arg)));
  } else if (step === 'drag') {
    // drag "<card name>#x,y": pick the card up (the drag intercepted at the page, so no system
    // drag starts) and drop it on the workbench at x,y.
    const [name, xy] = arg.split('#');
    const [x, y] = xy.split(',').map(Number);
    const host = await evaluate(s, `(() => { const f = [...document.querySelectorAll('iframe.webview')].filter(f => f.offsetWidth).sort((a, b) => b.offsetWidth - a.offsetWidth)[0]; if (!f) return null; const r = f.getBoundingClientRect(); return [r.x, r.y]; })()`);
    let pos;
    for (const f of (await targets()).filter(t => t.type === 'iframe')) {
      const c = await session(f.webSocketDebuggerUrl);
      const v = await evaluate(c, `(() => { const d = [document, ...[...document.querySelectorAll('iframe')].map(i => { try { return i.contentDocument } catch { return null } })].find(d => d && d.getElementById('sheet')); if (!d) return null; const card = [...d.querySelectorAll('.card')].find(c => c.querySelector('.nm').textContent === ${JSON.stringify(name)}); if (!card) return 'no card'; const r = card.getBoundingClientRect(); const fr = d === document ? {x:0,y:0} : d.defaultView.frameElement.getBoundingClientRect(); return [fr.x + r.x + r.width / 2, fr.y + r.y + r.height / 2]; })()`);
      c.close();
      if (Array.isArray(v)) { pos = [host[0] + v[0], host[1] + v[1]]; break; }
    }
    if (!pos) { console.log('no card'); process.exit(1); }
    await s.send('Input.setInterceptDrags', { enabled: true });
    const got = new Promise(r => { s.events['Input.dragIntercepted'] = p => r(p.data); });
    await s.send('Input.dispatchMouseEvent', { type: 'mousePressed', x: pos[0], y: pos[1], button: 'left', clickCount: 1 });
    for (let i = 1; i <= 10; i++) { await s.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: pos[0] + i * 6, y: pos[1] + i * 3, button: 'left', buttons: 1 }); await sleep(30); }
    const data = await Promise.race([got, sleep(3000).then(() => null)]);
    console.log('drag data', JSON.stringify(data && data.items));
    if (data) {
      for (const type of ['dragEnter', 'dragOver', 'drop']) {
        const r = await s.send('Input.dispatchDragEvent', { type, x, y, data });
        if (r.error) console.log(type, JSON.stringify(r.error));
        await sleep(150);
      }
      console.log('dropped at', xy);
    }
    await s.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', clickCount: 1 });
    await s.send('Input.setInterceptDrags', { enabled: false });
  } else if (step === 'webview') {
    // The webview's own document is a separate target (an iframe inside the webview host frame).
    const all = await targets();
    const frames = all.filter(t => t.type === 'iframe' || t.type === 'webview' || /vscode-webview/.test(t.url));
    let out = 'no webview target: ' + all.map(t => t.type + ' ' + t.url.slice(0, 80)).join(' | ');
    for (const f of frames) {
      const w = await session(f.webSocketDebuggerUrl);
      const v = await evaluate(w, `(() => { const d = [document, ...[...document.querySelectorAll('iframe')].map(i => { try { return i.contentDocument } catch { return null } })].find(d => d && d.getElementById('sheet')); if (!d) return null; return (${arg})(d); })()`);
      w.close();
      if (v !== null && v !== undefined && !(typeof v === "string" && v.startsWith("ERROR"))) { out = v; break; }
    }
    console.log(JSON.stringify(out));
  }
  s.close();
  setTimeout(() => process.exit(0), 100);
})().catch(e => { console.error(e.message); process.exit(1); });

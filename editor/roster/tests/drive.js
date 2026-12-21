// Drives a throwaway Agent Editor over the Chrome DevTools Protocol (Windows node 22+):
//   node drive.js <port> <step> [arg]
// steps: wait (until the workbench page is up), cmd "<palette text>", shot <file.png>,
//        click x,y, type "<text>", eval "<js in the workbench page>",
//        webview "<js in the Agents webview's document>"; @file reads the argument from a file.
// No system drag step: a synthetic drag froze the throwaway twice. Drag tests dispatch
// DragEvents inside the webview instead (dropbar.js).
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
  } else if (step === 'webview') {
    // The webview's own document is a separate target (an iframe inside the webview host frame).
    const all = await targets();
    const frames = all.filter(t => t.type === 'iframe' || t.type === 'webview' || /vscode-webview/.test(t.url));
    let out = 'no webview target: ' + all.map(t => t.type + ' ' + t.url.slice(0, 80)).join(' | ');
    for (const f of frames) {
      const w = await session(f.webSocketDebuggerUrl);
      const v = await evaluate(w, `(() => { const d = [document, ...[...document.querySelectorAll('iframe')].map(i => { try { return i.contentDocument } catch { return null } })].find(d => d && d.getElementById('cols')); if (!d) return null; return (${arg})(d); })()`);
      w.close();
      if (v !== null && v !== undefined) { out = v; break; }
    }
    console.log(JSON.stringify(out));
  }
  s.close();
  setTimeout(() => process.exit(0), 100);
})().catch(e => { console.error(e.message); process.exit(1); });

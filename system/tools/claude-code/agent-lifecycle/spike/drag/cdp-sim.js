// Spike: without a mouse, make editor group N (0-based) active the way agent-drop.js does, then
// post the panel's drop message for a row from inside the Agent Sessions webview.
const [, , groupIndex, rowName] = process.argv;

function evaluate(target, expression, everyContext) {
  return new Promise(res => {
    const ws = new WebSocket(target.webSocketDebuggerUrl);
    const ctxs = [];
    ws.onopen = () => ws.send(JSON.stringify({ id: 1, method: 'Runtime.enable' }));
    ws.onmessage = m => {
      const d = JSON.parse(m.data);
      if (d.method === 'Runtime.executionContextCreated') ctxs.push(d.params.context.id);
      if (d.id === 1) setTimeout(() => {
        (everyContext ? ctxs : [undefined]).forEach((cid, i) =>
          ws.send(JSON.stringify({ id: 10 + i, method: 'Runtime.evaluate', params: { expression, ...(cid ? { contextId: cid } : {}) } })));
        setTimeout(() => { ws.close(); res('no context'); }, 2000);
      }, 300);
      if (d.id >= 10 && d.result && d.result.result && d.result.result.type !== 'undefined' && !d.result.exceptionDetails) {
        ws.close();
        res(JSON.stringify(d.result.result.value));
      }
    };
  });
}

(async () => {
  const list = await (await fetch('http://127.0.0.1:9411/json/list')).json();
  const page = list.find(t => t.type === 'page');
  console.log('focus:', await evaluate(page, `(() => {
    const g = document.querySelectorAll('.editor-group-container')[${groupIndex}];
    const t = g.querySelector('.title');
    for (const k of ['mousedown', 'mouseup']) t.dispatchEvent(new MouseEvent(k, { bubbles: true }));
    const i = g.querySelector('.xterm-helper-textarea, .monaco-editor textarea');
    if (i) i.focus();
    return 'group ${groupIndex}';
  })()`));
  const frame = list.find(t => t.type === 'iframe' && t.url.includes('extensionId=local.agent-files'));
  console.log('drop:', await evaluate(frame, `(() => {
    const r = [...document.querySelectorAll('.row')].find(r => r.dataset.name === '${rowName}');
    vscode.postMessage({ type: 'drop', id: r.dataset.id, name: r.dataset.name });
    return r.dataset.id;
  })()`, true));
  process.exit(0);
})();

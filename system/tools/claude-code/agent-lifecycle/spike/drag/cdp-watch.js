// Spike: log every drag event the workbench page sees (capture phase), for N seconds.
const secs = +process.argv[2] || 120;
(async () => {
  const list = await (await fetch('http://127.0.0.1:9411/json/list')).json();
  const page = list.find(t => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let id = 0;
  const send = (method, params = {}) => ws.send(JSON.stringify({ id: ++id, method, params }));
  ws.onopen = () => {
    send('Runtime.enable');
    send('Runtime.evaluate', { expression: `(() => {
      let last = '';
      for (const t of ['dragenter','dragover','dragleave','drop','dragend']) window.addEventListener(t, e => {
        const el = e.target, cls = (el && el.className && String(el.className).slice(0, 60)) || (el && el.tagName);
        const line = t + ' types=' + JSON.stringify(e.dataTransfer && [...e.dataTransfer.types]) + ' on=' + cls + ' prevented=' + e.defaultPrevented;
        if (t === 'dragover' && line === last) return; last = line;
        console.log('DRAGLOG ' + line + (t === 'drop' ? ' data=' + JSON.stringify(e.dataTransfer.getData('ResourceURLs')) : ''));
      }, true);
      return 'armed';
    })()` });
  };
  ws.onmessage = m => {
    const d = JSON.parse(m.data);
    if (d.result && d.result.result) console.log('eval:', d.result.result.value);
    if (d.method === 'Runtime.consoleAPICalled') {
      const s = d.params.args.map(a => a.value).join(' ');
      if (s.startsWith('DRAGLOG')) console.log(new Date().toISOString().slice(11, 23), s);
    }
  };
  setTimeout(() => process.exit(0), secs * 1000);
})();

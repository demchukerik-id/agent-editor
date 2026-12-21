// Spike: does the webview host set pointer-events:none on the panel's iframe during a drag?
(async () => {
  const page = (await (await fetch('http://127.0.0.1:9411/json/list')).json()).find(t => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  ws.onopen = () => { ws.send(JSON.stringify({ id: 1, method: 'Runtime.enable' })); ws.send(JSON.stringify({ id: 2, method: 'Runtime.evaluate', params: { expression: `(() => {
    const fr = [...document.querySelectorAll('iframe')];
    const mo = new MutationObserver(ms => ms.forEach(m => console.log('DRAGLOG iframe style ' + m.target.className + ' pe=' + m.target.style.pointerEvents)));
    fr.forEach(f => mo.observe(f, { attributes: true, attributeFilter: ['style'] }));
    window.addEventListener('mousemove', e => { if (!window.__mm) { window.__mm = 1; console.log('DRAGLOG mousemove workbench ' + e.clientX + ',' + e.clientY); setTimeout(() => window.__mm = 0, 500); } }, true);
    return 'iframes ' + fr.length + ' ' + fr.map(f => f.className).join('|');
  })()` } })); };
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.result && d.result.result) console.log('eval:', d.result.result.value); if (d.method === 'Runtime.consoleAPICalled') { const s = d.params.args.map(a => a.value).join(' '); if (s.startsWith('DRAGLOG')) console.log(new Date().toISOString().slice(11, 23), s); } };
  setTimeout(() => process.exit(0), 600000);
})();

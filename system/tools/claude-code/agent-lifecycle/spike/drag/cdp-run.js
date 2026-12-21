// Spike: evaluate a file in the workbench page and print its DRAGLOG console lines.
const fs = require('fs');
(async () => {
  const page = (await (await fetch('http://127.0.0.1:9411/json/list')).json()).find(t => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  ws.onopen = () => { ws.send(JSON.stringify({ id: 1, method: 'Runtime.enable' })); ws.send(JSON.stringify({ id: 2, method: 'Runtime.evaluate', params: { expression: fs.readFileSync(process.argv[2], 'utf8') } })); };
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id === 2) console.log('eval:', JSON.stringify(d.result.result.value || d.result.exceptionDetails)); if (d.method === 'Runtime.consoleAPICalled') { const s = d.params.args.map(a => a.value).join(' '); if (s.startsWith('DRAGLOG')) console.log(new Date().toISOString().slice(11, 23), s); } };
  setTimeout(() => process.exit(0), +process.argv[3] * 1000);
})();

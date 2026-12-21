// Windows node: wait until the throwaway's workbench is up (CDP answers and the status bar is drawn), max 60 s.
const port = process.argv[2] || 9399, t0 = Date.now();
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function ready() {
  const page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page' && t.url.includes('workbench'));
  if (!page) return false;
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  const v = await new Promise(r => { ws.onmessage = m => r(JSON.parse(m.data).result?.result?.value);
    ws.send(JSON.stringify({ id: 1, method: 'Runtime.evaluate', params: { returnByValue: true,
      expression: "!!document.querySelector('.monaco-workbench .part.statusbar .statusbar-item') && !document.querySelector('.monaco-workbench .monaco-progress-container.active')" } })); });
  ws.close();
  return v === true;
}
while (Date.now() - t0 < 60_000) {
  try { if (await ready()) { console.log(`[throwaway] workbench ready after ${Date.now() - t0} ms`); process.exit(0); } } catch {}
  await sleep(250);
}
process.exit(1);

// cdp.mjs: small CDP helper for ap-dev, run with Windows node (the browser's debugging port listens on Windows only).
//   node cdp.mjs alive  <port>          -> "up" or "down"
//   node cdp.mjs worker <port> <extId>  -> "worker" or "no-worker"
//   node cdp.mjs reload <port> <extId>  -> reloads the extension from its service worker, waits up to 15 s for the
//                                          worker to come back: "reloaded <ms>" or "gone" (exit 1)
const [cmd, port = '9412', ext = ''] = process.argv.slice(2);
const base = `http://127.0.0.1:${port}`;
const list = async () => (await fetch(`${base}/json/list`, { signal: AbortSignal.timeout(2000) })).json();
const worker = async () => (await list()).find(t => t.type === 'service_worker' && t.url.startsWith(`chrome-extension://${ext}/`));
const sleep = ms => new Promise(r => setTimeout(r, ms));

try {
  if (cmd === 'alive') {
    await fetch(`${base}/json/version`, { signal: AbortSignal.timeout(1500) });
    console.log('up');
  } else if (cmd === 'worker') {
    console.log((await worker()) ? 'worker' : 'no-worker');
  } else if (cmd === 'reload') {
    const w = await worker();
    if (!w) { console.log('no-worker'); process.exit(1); }
    const t0 = Date.now();
    const ws = new WebSocket(w.webSocketDebuggerUrl);
    await new Promise((ok, bad) => { ws.onopen = ok; ws.onerror = bad; });
    ws.send(JSON.stringify({ id: 1, method: 'Runtime.evaluate', params: { expression: 'chrome.runtime.reload()' } }));
    await sleep(600);
    try { ws.close(); } catch {}
    for (let i = 0; i < 30; i++) {
      const n = await worker().catch(() => null);
      if (n && n.id !== w.id) { console.log(`reloaded ${Date.now() - t0}`); process.exit(0); }
      await sleep(500);
    }
    console.log('gone'); process.exit(1);
  } else {
    console.log('usage: cdp.mjs alive|worker|reload <port> [extId]'); process.exit(2);
  }
} catch (e) {
  console.log(cmd === 'alive' ? 'down' : 'error ' + (e.cause?.code || e.message)); process.exit(cmd === 'alive' ? 0 : 1);
}

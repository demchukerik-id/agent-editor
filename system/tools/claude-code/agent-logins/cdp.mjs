// Thin CDP pipe for agent-login. Runs under Windows node (reaches 127.0.0.1 directly).
// stdin: one JSON request per line  {id, op: "version"|"cdp"|"link", ...}
// stdout: one JSON reply per line   {id, result} | {id, error}
// Never prints request params: they can hold a password.
import fs from "node:fs";
import path from "node:path";
import readline from "node:readline";

const port = Number(process.argv[2] || 9411);
const base = `http://127.0.0.1:${port}`;
let ws = null, next = 1;
const waiting = new Map();
const out = (o) => process.stdout.write(JSON.stringify(o) + "\n");

async function version() {
  const r = await fetch(`${base}/json/version`, { signal: AbortSignal.timeout(1500) });
  return r.json();
}

async function connect() {
  if (ws && ws.readyState === 1) return;
  const v = await version();
  ws = new WebSocket(v.webSocketDebuggerUrl);
  await new Promise((ok, bad) => { ws.onopen = ok; ws.onerror = () => bad(new Error("cdp socket failed")); });
  ws.onmessage = (m) => {
    const d = JSON.parse(m.data);
    if (d.id && waiting.has(d.id)) {
      const w = waiting.get(d.id); waiting.delete(d.id);
      d.error ? w.bad(new Error(`${d.error.message}`)) : w.ok(d.result);
    }
  };
  ws.onclose = () => { for (const w of waiting.values()) w.bad(new Error("cdp closed")); waiting.clear(); ws = null; };
}

async function cdp(method, params, sessionId, timeout = 15000) {
  await connect();
  const id = next++;
  const msg = { id, method, params: params || {} };
  if (sessionId) msg.sessionId = sessionId;
  return new Promise((ok, bad) => {
    const t = setTimeout(() => { waiting.delete(id); bad(new Error(`${method} timed out`)); }, timeout);
    waiting.set(id, { ok: (r) => { clearTimeout(t); ok(r); }, bad: (e) => { clearTimeout(t); bad(e); } });
    ws.send(JSON.stringify(msg));
  });
}

// Mirror a Tern version folder with hard links (no extra disk), so the editor's browser helper,
// which claims every chrome.exe below AgentBrowser\chromium, never adopts agent windows.
function link(src, dst) {
  fs.mkdirSync(dst, { recursive: true });
  for (const e of fs.readdirSync(src, { withFileTypes: true })) {
    const s = path.join(src, e.name), d = path.join(dst, e.name);
    if (e.isDirectory()) link(s, d);
    else if (!fs.existsSync(d)) fs.linkSync(s, d);
  }
  return true;
}

readline.createInterface({ input: process.stdin }).on("line", async (line) => {
  let req;
  try { req = JSON.parse(line); } catch { return out({ error: "bad request" }); }
  try {
    let result;
    if (req.op === "version") result = await version();
    else if (req.op === "cdp") result = await cdp(req.method, req.params, req.sessionId, req.timeout);
    else if (req.op === "link") result = link(req.src, req.dst);
    else throw new Error("unknown op");
    out({ id: req.id, result });
  } catch (e) {
    out({ id: req.id, error: String(e && e.message || e).slice(0, 200) });
  }
}).on("close", () => process.exit(0));

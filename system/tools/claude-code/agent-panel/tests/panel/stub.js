// stub.js: runs the real side panel (sidepanel.html + .js + .css) outside the browser extension, for ap-dev panel-shot.
// Stands in for the chrome.* APIs and the hub's WebSocket, feeds the fixture's events (window.__FIXTURE, put in by
// ap-dev), then runs its actions and checks and writes the result into document.title:
//   "PASS 6/6"  or  "FAIL 4/6: <first failed check>"
// Fixture: { agent: {...}, events: [...], actions: [{click: sel, index: n} | {type: text} | {wait: ms}],
//            checks: [{sel, count | min} | {text} | {sel, text} | {sent: type}] }
(() => {
  const F = window.__FIXTURE || { events: [] };
  const errors = [];
  addEventListener('error', (e) => errors.push(e.message));
  addEventListener('unhandledrejection', (e) => errors.push(String(e.reason?.message || e.reason)));
  const store = { token: 't', profile: 'Default', ...(F.storage || {}) };
  const ev = () => ({ addListener() {}, removeListener() {} });
  window.chrome = {
    storage: { local: {
      async get(k) { if (typeof k === 'string') return { [k]: store[k] }; if (Array.isArray(k)) return Object.fromEntries(k.map((x) => [x, store[x]])); return { ...store }; },
      async set(o) { Object.assign(store, o); },
    } },
    runtime: { getManifest: () => ({ version: '0.1.0' }), getURL: (u) => u, sendMessage: async () => ({}), onMessage: ev(), id: 'test' },
    tabs: { create() {}, query: async () => [{ id: 1, url: 'https://example.com/' }], onUpdated: ev(), get: async () => ({ id: 1 }) },
    scripting: { executeScript: async () => [] },
    sidePanel: { open: async () => {}, setOptions: async () => {} },
    windows: { getCurrent: async () => ({ id: 1 }) },
  };
  window.__sent = [];
  window.WebSocket = class {
    constructor() {
      this.readyState = 1;
      setTimeout(() => {
        this.onopen?.();
        this.onmessage?.({ data: JSON.stringify({ type: 'history', events: F.events,
          agent: { model: 'opus', effort: 'high', mode: 'auto', from_pane: '%1', ...(F.agent || {}) } }) });
      }, 30);
    }
    send(d) { window.__sent.push(JSON.parse(d)); }
    close() {}
  };

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  async function act(a) {
    if (a.wait) return sleep(a.wait);
    if (a.click) { const el = document.querySelectorAll(a.click)[a.index || 0]; if (!el) throw new Error(`no element to click: ${a.click}[${a.index || 0}]`); el.click(); }
    if (a.type != null) {
      const i = document.getElementById('input');
      i.value = a.type; i.dispatchEvent(new Event('input', { bubbles: true }));
      i.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
    }
    await sleep(120);
  }
  function check(c) {
    const els = c.sel ? [...document.querySelectorAll(c.sel)] : [];
    const name = JSON.stringify(c);
    if (c.sent) return [window.__sent.some((m) => m.type === c.sent), name];
    if (c.sel && c.count != null) return [els.length === c.count, `${name} (found ${els.length})`];
    if (c.sel && c.min != null) return [els.length >= c.min, `${name} (found ${els.length})`];
    if (c.sel && c.text) return [els.some((e) => e.textContent.includes(c.text)), name];
    if (c.sel) return [els.length > 0, name];
    if (c.text) return [document.body.innerText.includes(c.text), name];
    return [false, `bad check ${name}`];
  }
  addEventListener('load', async () => {
    await sleep(400);   // the module loads, connects and renders the history
    let failed = null;
    try { for (const a of F.actions || []) await act(a); } catch (e) { failed = e.message; }
    const all = [[document.querySelectorAll('#log > *').length > 0, 'the log shows events'],
      ...(F.checks || []).map(check)];
    const bad = all.filter(([ok]) => !ok).map(([, n]) => n);
    if (failed) bad.unshift(failed);
    if (errors.length) bad.unshift('page error: ' + errors[0]);
    const pass = all.length - all.filter(([ok]) => !ok).length;
    document.title = bad.length ? `FAIL ${pass}/${all.length}: ${bad[0]}` : `PASS ${all.length}/${all.length}`;
  });
})();

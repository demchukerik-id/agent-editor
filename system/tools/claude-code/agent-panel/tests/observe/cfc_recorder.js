// Injected into Claude for Chrome's service worker over CDP for one observed run (gone when the
// worker restarts). Wraps the Chrome APIs it acts with and logs each call, without changing them.
(() => {
  if (self.__vegaRec) return 'already recording';
  const log = [];
  self.__vegaRec = log;
  const t0 = Date.now();
  const short = (v) => {
    try {
      const s = JSON.stringify(v, (k, x) => (typeof x === 'string' && x.length > 300 ? x.slice(0, 300) + '…' : x));
      return s && s.length > 600 ? s.slice(0, 600) + '…' : s;
    } catch { return String(v); }
  };
  const wrap = (obj, name, label, summarize) => {
    const orig = obj[name];
    if (typeof orig !== 'function') return;
    obj[name] = function (...args) {
      const entry = { t: Date.now() - t0, api: label, args: summarize ? summarize(args) : short(args) };
      log.push(entry);
      const r = orig.apply(this, args);
      if (r && typeof r.then === 'function') {
        r.then((v) => { entry.ms = Date.now() - t0 - entry.t; entry.ok = true; if (label.endsWith('captureScreenshot')) entry.result = 'image'; },
               (e) => { entry.ms = Date.now() - t0 - entry.t; entry.error = String(e?.message || e); });
      }
      return r;
    };
  };
  wrap(chrome.debugger, 'sendCommand', 'debugger', (a) => {
    const [target, method, params] = a;
    const p = params ? { ...params } : {};
    if (p.data) p.data = '[image]';
    return short({ tab: target?.tabId, method, params: p });
  });
  wrap(chrome.debugger, 'attach', 'debugger.attach');
  wrap(chrome.debugger, 'detach', 'debugger.detach');
  wrap(chrome.tabs, 'create', 'tabs.create');
  wrap(chrome.tabs, 'update', 'tabs.update');
  wrap(chrome.tabs, 'goBack', 'tabs.goBack');
  wrap(chrome.tabs, 'remove', 'tabs.remove');
  wrap(chrome.tabs, 'captureVisibleTab', 'tabs.captureVisibleTab');
  wrap(chrome.tabs, 'group', 'tabs.group');
  wrap(chrome.tabGroups, 'update', 'tabGroups.update');
  wrap(chrome.scripting, 'executeScript', 'scripting.executeScript', (a) => short({ target: a[0]?.target, files: a[0]?.files, func: a[0]?.func?.name || (a[0]?.func ? String(a[0].func).slice(0, 120) : undefined), args: a[0]?.args }));
  wrap(chrome.downloads, 'download', 'downloads.download');
  return 'recording';
})()

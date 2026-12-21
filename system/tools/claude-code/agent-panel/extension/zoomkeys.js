// Ctrl +/-, Ctrl 0 and Ctrl + wheel on a page: handed to fitzoom.js, which moves the real page zoom there in small eased
// steps (the browser's own zoom jumps). Where this does not run (the browser's own pages, focus in the address bar) the
// browser zooms as always. The wheel is listened to only while Ctrl is held: such a listener slows normal scrolling.
(() => {
  if (globalThis.zoomKeysOn) return;   // put in twice (fitzoom.js adds it to pages that were open first)
  globalThis.zoomKeysOn = true;
  // fitzoom.js answers every step; until it has answered once, and after an update of the extension, the browser's own zoom is left alone
  let there = false;
  const alive = () => there && !!chrome.runtime?.id;
  const send = (zoom) => { try { chrome.runtime.sendMessage({ zoom }).then((r) => { there = r === true; }, () => { there = false; }); } catch { there = false; } };
  send('ask');
  const KEYS = { '+': 'in', '=': 'in', '-': 'out', '_': 'out', '0': 'fit' };
  let turned = 0, on = false;
  const wheel = (e) => {
    if (!e.ctrlKey || !alive()) return off();
    e.preventDefault(); e.stopImmediatePropagation();
    if (Math.sign(e.deltaY) !== Math.sign(turned)) turned = 0;
    turned += e.deltaMode ? e.deltaY * 40 : e.deltaY;
    if (Math.abs(turned) >= 60) { send(turned < 0 ? 'in' : 'out'); turned = 0; }   // one notch of a wheel, or that much of a touchpad
  };
  const off = () => { if (on) { on = false; turned = 0; removeEventListener('wheel', wheel, { capture: true }); } };
  addEventListener('keydown', (e) => {
    if (!e.isTrusted) return;
    if (e.key === 'Control' && !e.repeat && !there) send('ask');   // the extension can start after the page
    if (e.key === 'Control' && !on) { on = true; addEventListener('wheel', wheel, { capture: true, passive: false }); }
    const what = e.ctrlKey && !e.altKey && !e.metaKey && KEYS[e.key];
    if (what && alive()) { e.preventDefault(); e.stopImmediatePropagation(); send(what); }
  }, true);
  addEventListener('keyup', (e) => { if (e.key === 'Control') off(); }, true);
  addEventListener('blur', off);
})();

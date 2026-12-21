// Spike renderer side (later: injected next to workbench.html like borders.js). When a webview
// drag ends (the host turns the iframe's pointer-events back on), the next mouse position is the
// drop point: focus the editor group under it, so the extension can read it as the active group.
(() => {
  let armedUntil = 0;
  const mo = new MutationObserver(ms => {
    for (const m of ms) if (m.target.style.pointerEvents === 'auto' && m.oldValue && m.oldValue.includes('none')) armedUntil = Date.now() + 400;
  });
  const watch = () => document.querySelectorAll('iframe.webview').forEach(f => mo.observe(f, { attributes: true, attributeFilter: ['style'], attributeOldValue: true }));
  watch(); setInterval(watch, 2000);
  window.addEventListener('mousemove', e => {
    if (Date.now() > armedUntil) return;
    armedUntil = 0;
    const el = document.elementFromPoint(e.clientX, e.clientY);
    const group = el && el.closest('.editor-group-container');
    console.log('DRAGLOG drop at ' + e.clientX + ',' + e.clientY + ' group=' + !!group);
    if (!group) return;
    const target = group.querySelector('.xterm-helper-textarea, .monaco-editor textarea') || group;
    for (const t of ['mousedown', 'mouseup']) group.querySelector('.title') && group.querySelector('.title').dispatchEvent(new MouseEvent(t, { bubbles: true, clientX: e.clientX, clientY: e.clientY }));
    target.focus && target.focus();
  }, true);
  return 'renderer armed';
})();

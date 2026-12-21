// agent-pop.js: a page tab (Voice Library, Dictations, Agents) as a window of its own, and back.
// 1. Double-clicking the empty part of the tab strip opens an empty file. Beside a Voice Library tab
//    or another page tab it moves that page into its own window instead (voiceLibrary.popOut moves the active page).
// 2. That window shows only the tab strip and the page: no title bar, no window buttons, no status
//    bar. The empty part of its tab strip moves it; the tab's × closes it. (The window buttons can
//    be hidden only when the editor draws them itself: window.controlsStyle "custom".)
// 3. Moved with its corner near the corner of the main window's editor area, it snaps back in as a
//    tab (voiceLibrary.dock). The editor area shows an outline while the window is within reach.
// A page script has no way to run a command, so it sends the command's key chord. The editor opens
// its windows through window.open of this window, which is how the script gets hold of them.
(() => {
  const PAGES = /^(Voice Library|Find Voices|Dictations|Agents)$/, REACH = 90, TICK = 100;
  const chord = (el, key, keyCode) => el.dispatchEvent(new KeyboardEvent('keydown', { key, code: key, keyCode, ctrlKey: true, altKey: true, shiftKey: true, bubbles: true }));
  const label = doc => { const n = doc.querySelector('.part.editor .tab.active .label-name'); return n ? n.textContent.trim() : ''; };

  document.addEventListener('dblclick', e => {
    const strip = e.target.closest && e.target.closest('.part.editor .title');
    if (!strip || e.target.closest('.tab, .action-item') || !PAGES.test(label(document))) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    chord(strip, 'F9', 120);
  }, true);

  const style = document.createElement('style');
  style.textContent = `
    body.agent-page-window .part.titlebar, body.agent-page-window .part.statusbar { display: none !important; }
    body.agent-page-window .monaco-workbench { background: var(--vscode-editor-background); }
    body.agent-page-window .part.editor .title .tabs-and-actions-container { -webkit-app-region: drag; }
    body.agent-page-window .part.editor .title .tab { -webkit-app-region: no-drag; }
    .part.editor.agent-dock-hint { box-shadow: inset 0 0 0 2px var(--vscode-focusBorder); }`;
  document.head.appendChild(style);

  // Where a window's page starts on the screen (its frame is as wide left as right, and as thick below).
  const origin = w => { const side = (w.outerWidth - w.innerWidth) / 2; return [w.screenX + side, w.screenY + w.outerHeight - w.innerHeight - side]; };
  function near(w) {
    const area = document.querySelector('.part.editor');
    if (!area) return false;
    const r = area.getBoundingClientRect(), zoom = window.outerWidth / window.innerWidth || 1, [mx, my] = origin(window), [x, y] = origin(w);
    return Math.abs(x - (mx + r.left * zoom)) < REACH && Math.abs(y - (my + r.top * zoom)) < REACH;
  }
  const hint = on => { const a = document.querySelector('.part.editor'); if (a) a.classList.toggle('agent-dock-hint', on); };

  function adopt(w) {
    let at = null, moved = false, still = 0, styled = false;
    const timer = setInterval(() => {
      let doc;
      try { doc = !w.closed && w.document; } catch { doc = null; }
      if (!doc) { clearInterval(timer); return hint(false); }
      if (!doc.body) return;
      const page = PAGES.test(label(doc));
      if (page && !styled) { doc.head.appendChild(style.cloneNode(true)); styled = true; }
      doc.body.classList.toggle('agent-page-window', page);
      if (!page) return;
      const now = w.screenX + ',' + w.screenY;
      if (at === null) at = now;                       // where it opened is not a move
      else if (now !== at) { at = now; moved = true; still = 0; hint(near(w)); }
      else if (moved && ++still === 3) {               // it stopped: in reach of the corner, it goes back in
        moved = false;
        hint(false);
        if (near(w)) chord(doc.body, 'F10', 121);
      }
    }, TICK);
  }
  const open = window.open;
  window.open = function (...args) {
    const w = open.apply(this, args);
    if (w) adopt(w);
    return w;
  };
})();

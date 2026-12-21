// agent-zoom.js: double-clicking a tab makes the editor resize the groups at once (that group grows, the others
// shrink, and back). This slides each group from where it was to where it lands instead, with the same 260 ms
// curve as Roster's zoom (Erik, 2026-11-07: "I want this action to be smooth").
// How: note every group's box on the double-click's second press (capture phase, before the editor acts); when the
// editor has laid them out (ResizeObserver), draw each moved group at its old box with a transform and let the transform run out. Only the
// transform animates, so nothing re-lays out or redraws while it runs; terminals take their new size once.
(() => {
  const MS = 260, EASE = 'cubic-bezier(.2, .7, .2, 1)';
  const groups = () => [...document.querySelectorAll('.part.editor .editor-group-container')];
  const same = (a, b) => Math.abs(a.left - b.left) < 1 && Math.abs(a.top - b.top) < 1 &&
    Math.abs(a.width - b.width) < 1 && Math.abs(a.height - b.height) < 1;

  function play(before) {
    let moved = 0;
    for (const g of groups()) {
      const a = before.get(g), b = g.getBoundingClientRect();
      if (!a || !b.width || !b.height || same(a, b)) continue;
      moved++;
      g.style.transition = 'none';
      g.style.transformOrigin = '0 0';
      g.style.transform = `translate(${a.left - b.left}px, ${a.top - b.top}px) scale(${a.width / b.width}, ${a.height / b.height})`;
      g.getBoundingClientRect();                     // start from the old box in this frame
      g.style.transition = `transform ${MS}ms ${EASE}`;
      g.style.transform = '';
      const done = () => {
        g.removeEventListener('transitionend', done);
        g.style.transition = g.style.transformOrigin = '';
      };
      g.addEventListener('transitionend', done);
      setTimeout(done, MS + 100);
    }
    return moved;
  }

  // The editor acts on the second press of a double-click (mousedown with detail 2), and lays the groups out a
  // frame or more later (about 30 ms with terminals). A ResizeObserver fires right after that layout and before
  // it is painted, so the groups never show at their new size without the slide.
  document.addEventListener('mousedown', e => {
    if (e.detail !== 2 || !e.target.closest || !e.target.closest('.part.editor .title')) return;
    const before = new Map(groups().map(g => [g, g.getBoundingClientRect()]));
    const ro = new ResizeObserver(() => { if (play(before)) ro.disconnect(); });
    before.forEach((_, g) => ro.observe(g));
    setTimeout(() => ro.disconnect(), 1000);
  }, true);
})();

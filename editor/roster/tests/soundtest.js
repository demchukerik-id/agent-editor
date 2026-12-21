d => new Promise(r => {
  // Hover the first card twice through the page's own code; report the round-robin and whether
  // audio played. The test code runs in its own scope, so it can run more than once.
  const s = d.createElement('script');
  d.body.dataset.r = '';
  s.textContent = "(() => { const c = document.querySelector('.card'); const before = sound; let played = 0; for (const a of SOUNDS) a.onplaying = () => played++; c.dispatchEvent(new MouseEvent('mouseenter')); c.dispatchEvent(new MouseEvent('mouseenter')); setTimeout(() => { document.body.dataset.r = JSON.stringify({ unlocked, rr: before + '->' + sound, played }); }, 500); })();";
  d.body.appendChild(s);
  setTimeout(() => r(d.body.dataset.r || 'no result'), 900);
})

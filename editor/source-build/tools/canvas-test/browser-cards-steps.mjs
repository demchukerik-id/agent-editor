// Drift: with our own browser set, the Browser icon shows the browser canvas: the browser's windows as canvas cards
// (Alt+drag draws a window, x in the corner closes it, zoom shows pictures), and the icon again goes back to the agents.
// Run with EXTRA_SETTINGS='"agentEditor.browser.humanBrowser":"chromium"' and a test LOCALAPPDATA (FAST_PS_ENV).
export default async p => {
  const state = () => p.eval(`JSON.stringify((h => ({ shown: !!h && h.style.visibility !== 'hidden', cards: h ? h.querySelectorAll('.ac-card').length : -1,
    thumbs: h ? h.querySelectorAll('.ac-thumb').length : -1, blackhole: !!h && !!h.querySelector('canvas'), wall: h ? h.style.backgroundImage : '',
    float: !!document.querySelector('.monaco-modal-editor-block.floating:not(.agent-browser-min)'), rim: !!document.querySelector('.agent-browser-rim'),
    bodies: h ? [...h.querySelectorAll('.ac-body')].map(b => { const r = b.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map(Math.round).join(','); }) : [] }))(document.querySelector('.agent-browser-cards')))`);
  const icon = '.activitybar .action-item a[aria-label="Browser"]';
  await p.wait(600);
  console.log('CARDS start ' + await state());
  await p.mark('enter'); await p.click(icon); await p.wait(9000);   // the browser starts and restores its windows
  console.log('CARDS entered ' + await state());
  // Alt + drag on empty ground, bottom right: a second window
  await p.eval(`(() => { const h = document.querySelector('.agent-browser-cards'), r = h.getBoundingClientRect();
    const ev = (t, x, y) => h.dispatchEvent(new PointerEvent(t, { bubbles: true, button: 0, buttons: t === 'pointerup' ? 0 : 1, altKey: true, pointerId: 1, clientX: x, clientY: y }));
    ev('pointerdown', r.right - 380, r.bottom - 260); ev('pointermove', r.right - 200, r.bottom - 140); ev('pointermove', r.right - 30, r.bottom - 30); ev('pointerup', r.right - 30, r.bottom - 30); })()`);
  await p.wait(5000);
  console.log('CARDS drawn ' + await state());
  await p.mark('leave'); await p.click(icon); await p.wait(1500);
  console.log('CARDS left ' + await state());
  await p.mark('enter again'); await p.click(icon); await p.wait(2500);
  console.log('CARDS entered again ' + await state());
  await p.eval(`document.querySelector('.agent-browser-cards .ac-card:last-child > .ac-x').click()`); await p.wait(4000);
  console.log('CARDS closed one ' + await state());
  // zoom out with Ctrl + wheel: the cards show pictures; Ctrl+0 brings 100% and the live windows back
  await p.eval(`(() => { const h = document.querySelector('.agent-browser-cards'), r = h.getBoundingClientRect(); h.dispatchEvent(new WheelEvent('wheel', { bubbles: true, cancelable: true, ctrlKey: true, deltaY: 300, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2 })); })()`);
  await p.wait(1500);
  console.log('CARDS zoomed ' + await p.eval(`document.querySelector('.agent-browser-cards .ac-hud')?.textContent`) + ' ' + await state());
};

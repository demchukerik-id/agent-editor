// Meadow: with our own browser set, the Browser icon shows the browser's window alone on the canvas ground, as a
// canvas card (rim, drag to move, x to close), and the icon again goes back to the agents.
// Run with EXTRA_SETTINGS='"agentEditor.browser.humanBrowser":"chromium"'.
export default async p => {
  const state = () => p.eval(`JSON.stringify({ ground: !!document.querySelector('.agent-browser-canvas'), float: !!document.querySelector('.monaco-modal-editor-block.floating:not(.agent-browser-min)'), rim: !!document.querySelector('.agent-browser-rim'), x: !!document.querySelector('.agent-browser-x'), blackhole: !!document.querySelector('.agent-browser-canvas canvas'), box: (b => b ? [b.style.left, b.style.top] : null)(document.querySelector('.monaco-modal-editor-block.floating .modal-editor-resizable')) })`);
  const icon = '.activitybar .action-item a[aria-label="Browser"]';
  await p.wait(600);
  console.log('SWITCH start ' + await state());
  await p.mark('enter'); await p.click(icon); await p.wait(2500);
  console.log('SWITCH entered ' + await state());
  // drag the rim (3 px outside the window's top edge) by 60, 40
  await p.eval(`(() => { const rim = document.querySelector('.agent-browser-rim'), r = rim.getBoundingClientRect(), x = r.left + 200, y = r.top + 3; const ev = (t, dx, dy) => rim.dispatchEvent(new PointerEvent(t, { bubbles: true, button: 0, buttons: 1, pointerId: 1, clientX: x + dx, clientY: y + dy })); ev('pointerdown', 0, 0); ev('pointermove', 30, 20); ev('pointermove', 60, 40); ev('pointerup', 60, 40); })()`);
  await p.wait(300);
  console.log('SWITCH dragged ' + await state());
  await p.mark('leave'); await p.click(icon); await p.wait(1200);
  console.log('SWITCH left ' + await state());
  await p.mark('enter again'); await p.click(icon); await p.wait(2000);
  await p.eval(`document.querySelector('.agent-browser-x').click()`); await p.wait(1200);
  console.log('SWITCH closed by x ' + await state());
  await p.click(icon); await p.wait(2000);
  console.log('SWITCH entered third ' + await state());
};

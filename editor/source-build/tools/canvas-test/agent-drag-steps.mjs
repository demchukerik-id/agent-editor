// Finch: drag an agent row from Agent Sessions onto a window (driven like the panel: window.AgentCarry start/move/drop),
// then its tab appears 2.5 s later in that window (a resumed session), like the user's recording of 2026-12-01.
// Needs: the Agent Sessions panel open, one editor window holding two terminal tabs.
const PX = [[null, "#7fa08a", "#7fa08a", "#7fa08a", null, null, null, "#7fa08a", "#7fa08a", "#7fa08a", null, null, null, "#7fa08a", "#7fa08a", "#7fa08a", null], ["#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a"], [null, null, null, "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#000000", "#7fa08a", "#000000", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", null, null, null], [null, null, null, null, null, "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", "#7fa08a", null, null, null, null, null], [null, null, null, null, null, null, null, "#7fa08a", "#7fa08a", "#7fa08a", null, null, null, null, null, null, null], [null, null, null, null, null, null, null, null, "#7fa08a", null, null, null, null, null, null, null, null]];
export default async p => {
  await p.eval(`(() => { if ([...document.querySelectorAll('iframe')].some(f => { const r = f.getBoundingClientRect(); return r.width > 0 && r.left < 400; })) return 1;
    const a = [...document.querySelectorAll('.activitybar .action-item a')].find(a => /Agent Sessions/.test(a.getAttribute('aria-label') || '')); a && a.click(); return 0; })()`);
  await p.wait(1500);
  await p.eval(`(() => { window.__F = [...document.querySelectorAll('iframe')].map(f => f.getBoundingClientRect()).filter(r => r.width > 0 && r.left < 400)[0];
    const tabs = [...document.querySelectorAll('.part.editor .tab')]; const last = tabs[tabs.length - 1]; window.__late = last && last.querySelector('.label-name');
    window.__lateText = window.__late && window.__late.textContent; return tabs.length; })()`);
  const send = (phase, x, y, extra = '') => p.eval(`window.AgentCarry(Object.assign({ phase: '${phase}', x: ${x}, y: ${y}, w: window.__F.width, h: window.__F.height }, ${extra || '{}'}))`);
  await p.mark('drag');
  await send('start', 60, 80, `{ name: 'Probe', px: ${JSON.stringify(PX)} }`);
  for (let i = 1; i <= 40; i++) { await send('move', 60 + i * 12, 80 + i * 8); await p.wait(30); }
  for (let i = 0; i < 20; i++) { await send('move', 480 + Math.sin(i / 3) * 12, 400 + Math.cos(i / 3) * 8); await p.wait(40); }
  await p.mark('drop');
  await send('drop', 480, 400);
  // a new tab with another name (a resumed session's tab is titled "claude" at first): a helper script (split-on-signal.mjs)
  // splits the active window through the palette ~2.5 s after this signal, which makes one
  await p.eval(`window.__wantSplit = Date.now()`);
  await p.wait(2500);
  await p.mark('tab appears');
  await p.wait(3500);
};

// The empty editor area's right-click menu has one entry, "New Window" (2026-12-09). Closes every tab, opens the
// menu on the empty group and writes its labels to emptymenu-result.txt; the menu stays open for the loop's screenshot.
import { writeFileSync } from 'node:fs';
export default async p => {
  const empty = () => p.eval(`!!document.querySelector('.editor-group-container.empty')`);
  for (let k = 0; k < 3 && !(await empty()); k++) {   // Ctrl+K Ctrl+W: close all editors
    await p.key('k', { code: 'KeyK', vk: 75, mods: 2 }); await p.key('w', { code: 'KeyW', vk: 87, mods: 2 }); await p.wait(1500);
  }
  const was = await empty();
  await p.eval(`(() => { const g = document.querySelector('.editor-group-container.empty'); if (!g) return; const r = g.getBoundingClientRect();
    const o = { bubbles: true, cancelable: true, button: 2, clientX: r.left + r.width / 2, clientY: r.top + r.height / 3 };
    g.dispatchEvent(new MouseEvent('contextmenu', o)); })()`);
  await p.wait(1200);
  const labels = await p.eval(`JSON.stringify([...document.querySelectorAll('.shadow-root-host')].flatMap(h => [...(h.shadowRoot?.querySelectorAll('.action-label') || [])]).map(a => a.textContent.trim()).filter(Boolean))`);
  writeFileSync('emptymenu-result.txt', `empty group ${was}; menu ${labels} (want ["New Window"])\n`);
};

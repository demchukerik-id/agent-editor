// No activity bar tab for Explorer, Extensions, Colony and Claude Code (2026-12-12). Lists the bar's tabs at start,
// after the Explorer shortcut (Ctrl+Shift+E) and after the Extensions shortcut (Ctrl+Shift+X), and the tabs the bar's
// right-click menu offers, into notabs-result.txt.
import { writeFileSync } from 'node:fs';
export default async p => {
  const tabs = () => p.eval(`JSON.stringify([...document.querySelectorAll('.part.activitybar .composite-bar .action-item .action-label')].map(a => a.getAttribute('aria-label')))`);
  const side = () => p.eval(`(() => { const s = document.querySelector('.part.sidebar'); return s && s.offsetWidth ? (s.querySelector('.composite.title h2')?.textContent || '?') : 'closed'; })()`);
  await p.wait(1500);
  const start = await tabs();
  await p.key('e', { code: 'KeyE', vk: 69, mods: 10 }); await p.wait(1500);
  const afterE = await tabs(), sideE = await side();
  await p.key('x', { code: 'KeyX', vk: 88, mods: 10 }); await p.wait(1500);
  const afterX = await tabs(), sideX = await side();
  writeFileSync('notabs-result.txt', `tabs at start ${start}; after Ctrl+Shift+E ${afterE} (side bar: ${sideE}); after Ctrl+Shift+X ${afterX} (side bar: ${sideX}) (want no Explorer, Extensions, Colony or Claude Code tab in any list)\n`);
};

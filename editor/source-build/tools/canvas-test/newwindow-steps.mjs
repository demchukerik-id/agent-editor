// A plus after the last tab opens a new window (2026-12-11): a terminal tab in the same group. Opens a file tab first
// (Ctrl+N) so the tab bar shows, checks where the plus sits, clicks it, and writes what happened to newwindow-result.txt.
import { writeFileSync } from 'node:fs';
export default async p => {
  const tabs = () => p.eval(`JSON.stringify([...document.querySelectorAll('.part.editor .tabs-container > .tab')].map(t => t.querySelector('.label-name')?.textContent.trim() || '?'))`);
  await p.key('n', { code: 'KeyN', vk: 78, mods: 2 }); await p.wait(1500);
  const before = await tabs();
  const where = await p.eval(`(() => { const add = document.querySelector('.tabs-bar-add-tab.agent-new-window .codicon-add'), all = [...document.querySelectorAll('.part.editor .tabs-container > .tab')], last = all[all.length - 1];
    if (!add || !last) return 'no plus or no tab'; const a = add.getBoundingClientRect(), l = last.getBoundingClientRect();
    return 'plus ' + Math.round(a.width) + 'x' + Math.round(a.height) + ', ' + Math.round(a.left - l.right) + ' px after the last tab, title ' + add.title; })()`);
  const look = () => p.eval(`(() => { const a = document.querySelector('.tabs-bar-add-tab.agent-new-window .codicon-add'), c = getComputedStyle(a), t = getComputedStyle(a.parentElement);
    return 'opacity ' + c.opacity + ', icon ' + c.fontSize + ', drag ' + t.webkitAppRegion; })()`);
  await p.move([900, 600]); await p.wait(400); const away = await look();
  const tab = JSON.parse(await p.eval(`(() => { const r = document.querySelector('.part.editor .tabs-container > .tab').getBoundingClientRect(); return JSON.stringify([r.left + 20, r.top + r.height / 2]); })()`));
  await p.move(tab); await p.wait(400); const over = await look();
  await p.eval(`(() => { window.__names = []; const row = document.querySelector('.part.editor .tabs-container'); const note = () => { const t = [...row.querySelectorAll(':scope > .tab .label-name')].map(l => l.textContent.trim()); const n = t[t.length - 1]; if (t.length > 1 && window.__names[window.__names.length - 1] !== n) window.__names.push(n); };
    new MutationObserver(note).observe(row, { subtree: true, childList: true, characterData: true, attributes: true }); })()`);
  await p.click('.tabs-bar-add-tab.agent-new-window .codicon-add');
  await p.wait(4000);
  const names = new Set(JSON.parse(await p.eval('JSON.stringify(window.__names)')));
  // the new tab's name from its first moment: it must never read "powershell"
  // watched from inside the page on every change of the tab row, so a name that shows for a few milliseconds is caught
  const cross = await p.eval(`(() => { const t = document.querySelector('.part.editor .tabs-container > .tab.active') || document.querySelector('.part.editor .tabs-container > .tab'), r = t.getBoundingClientRect(), b = t.querySelector('.tab-actions .action-label').getBoundingClientRect();
    const l = t.querySelector('.label-name').getBoundingClientRect(), add = document.querySelector('.tabs-bar-add-tab.agent-new-window');
    add.dispatchEvent(new MouseEvent('mouseover', { bubbles: true }));
    return 'close button centre ' + (Math.round(((b.top + b.height / 2) - (r.top + r.height / 2)) * 10) / 10) + ' px below the tab centre, name centre ' + (Math.round(((l.top + l.height / 2) - (r.top + r.height / 2)) * 10) / 10) + ' px below it'; })()`);
  const plus = JSON.parse(await p.eval(`(() => { const r = document.querySelector('.tabs-bar-add-tab.agent-new-window').getBoundingClientRect(); return JSON.stringify([r.left + r.width / 2, r.top + r.height / 2]); })()`));
  await p.move(plus); await p.wait(400);
  const glow = await p.eval(`getComputedStyle(document.querySelector('.tabs-bar-add-tab.agent-new-window .action-label')).backgroundColor`);
  const after = await tabs();
  const terminal = await p.eval(`!!document.querySelector('.part.editor .terminal-wrapper, .part.editor .xterm')`);
  writeFileSync('newwindow-result.txt', `${where}; pointer away: ${away}; pointer on a tab: ${over}; tabs before ${before}, after the click ${after}; names the new tab showed: ${JSON.stringify([...names])}; ${cross}; plus highlight under the pointer: ${glow}; a terminal shows: ${terminal} (want one more tab and a terminal)\n`);
};

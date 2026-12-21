// Agent Editor has no bottom panel (2026-12-11): the keys that used to open it (Ctrl+J toggle panel, Ctrl+` toggle
// terminal) leave it hidden. Writes the panel's drawn size after each key to nopanel-result.txt.
import { writeFileSync } from 'node:fs';
export default async p => {
  const size = () => p.eval(`(() => { const e = document.querySelector('.part.panel'); const r = e?.getBoundingClientRect();
    return (e ? Math.round(r.width) + 'x' + Math.round(r.height) : 'none') + ' nopanel=' + !!document.querySelector('.monaco-workbench.nopanel, .nopanel'); })()`);
  const out = ['start ' + await size()];
  await p.key('j', { code: 'KeyJ', vk: 74, mods: 2 }); await p.wait(1200); out.push('after Ctrl+J ' + await size());
  await p.key('`', { code: 'Backquote', vk: 192, mods: 2 }); await p.wait(1500); out.push('after Ctrl+` ' + await size());
  writeFileSync('nopanel-result.txt', out.join('; ') + ' (want 0 height or none every time)\n');
};

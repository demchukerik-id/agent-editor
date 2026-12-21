// The browser's own interface (tabs, bubbles, menus, tooltips) takes its font family from the language file: the
// entry that says "default", followed by the size in percent. This sets that family in every language file of a folder.
//   node uifont.mjs <locales folder> [family]
import { readdirSync } from 'node:fs';
import { join } from 'node:path';
import { read, write, text, pack } from './pak.mjs';
// Gendered variants (xx_FEMININE.pak ...) hold only the strings that differ by gender: no font entry, nothing to set.
const base = f => !/_(FEMININE|MASCULINE|NEUTER)\.pak$/.test(f);
const [, , dir, family = 'Consolas'] = process.argv; let changed = 0, files = 0; const without = [];
for (const f of readdirSync(dir).filter(f => f.endsWith('.pak'))) {
  const pak = read(join(dir, f)); files++; let found = false;
  for (let i = 0; i + 1 < pak.res.length; i++) {
    let a, b; try { a = text(pak.res[i].data); b = text(pak.res[i + 1].data); } catch { continue; }
    if ((a.s === 'default' || a.s === family) && /^\d{2,3}$/.test(b.s)) { if (a.s !== family) { pak.res[i].data = pack(a.kind, family); write(join(dir, f), pak); } changed++; found = true; break; }
  }
  if (!found) without.push(f);
}
console.log(`uifont: ${changed} of ${files} language files use ${family}` + (without.length ? `; own font kept in: ${without.filter(base).join(', ') || 'none'} (gendered variant files skipped: ${without.length - without.filter(base).length})` : ''));
// A language with its own interface font (not "default") keeps it. Only English missing the entry, or most files
// missing it, means this Chromium version moved the entry: stop then, so a release without the font is never packed.
const baseFiles = readdirSync(dir).filter(f => f.endsWith('.pak') && base(f)).length, baseWithout = without.filter(base).length;
if (without.includes('en-US.pak') || baseWithout > baseFiles / 2) { console.error('uifont: the interface font entry was not found; this Chromium version moved it'); process.exit(1); }

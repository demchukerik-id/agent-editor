// Columns view, a new agent tab opening in its own column: it unfolds (agent-canvas.js watchNewColumns), the
// opening twin of the × fold. The first tab fills the empty group; the second makes a new column, which unfolds.
import { writeFileSync } from 'node:fs';
const Q = process.env.TEMP + '\\ae-canvas-test\\fast-queue';
export default async p => {
  const has = s => p.eval(`[...document.querySelectorAll('.tab .label-name')].some(l => l.textContent.trim() === '${s}')`);
  const open = async (s, column) => {
    for (let k = 0; k < 80 && !(await has(s)); k++) { if (k % 20 === 0) writeFileSync(`${Q}\\${s}.json`, JSON.stringify({ session: s, column })); await p.wait(250); }
  };
  await p.wait(9000);   // past the 8 s the watcher leaves a starting window alone
  await open('zz-tabtest-1', 1);
  await p.wait(1500);
  await p.mark('open');
  await open('zz-tabtest-2', 2);
  await p.wait(2500);
  const hidden = await p.eval(`[...document.querySelectorAll('.part.editor .editor-group-container')].filter(g => g.style.visibility === 'hidden').length`);
  const cols = await p.eval(`document.querySelectorAll('.part.editor .editor-group-container').length`);
  writeFileSync('tabopen-result.txt', `columns ${cols}, still hidden ${hidden}\n`);
};

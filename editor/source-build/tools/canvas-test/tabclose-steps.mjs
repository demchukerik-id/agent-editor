// Columns view: a terminal tab's × folds its column away, then the tab closes and its tmux session ends.
// Opens tabs for zz-tabtest-1 and zz-tabtest-2 (detached sessions) through the agent-tabs queue, closes the second.
import { writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
const Q = process.env.TEMP + '\\ae-canvas-test\\fast-queue', S = 'zz-tabtest-2';
const live = s => { try { execFileSync('wsl.exe', ['-e', 'tmux', 'has-session', '-t', '=' + s], { stdio: 'ignore' }); return true; } catch { return false; } };
export default async p => {
  const has = s => p.eval(`[...document.querySelectorAll('.tab .label-name')].some(l => l.textContent.trim() === '${s}')`);
  for (const [i, s] of ['zz-tabtest-1', S].entries()) {
    for (let k = 0; k < 80 && !(await has(s)); k++) { if (k % 20 === 0) writeFileSync(`${Q}\\${s}.json`, JSON.stringify({ session: s, column: i + 1 })); await p.wait(250); }
  }
  await p.wait(1500);
  const cols = () => p.eval(`document.querySelectorAll('.part.editor .editor-group-container').length`);
  const before = await cols(), was = live(S);
  const xy = JSON.parse(await p.eval(`(() => { const t = [...document.querySelectorAll('.tab')].find(t => t.querySelector('.label-name')?.textContent.trim() === '${S}'); const b = t.querySelector('.tab-actions .action-label'); const r = b.getBoundingClientRect(); return JSON.stringify([r.left + r.width / 2, r.top + r.height / 2]); })()`));
  await p.move(xy); await p.wait(300);
  await p.mark('close'); await p.click(xy); await p.wait(2500);
  const after = await cols(), tabs = await p.eval(`JSON.stringify([...document.querySelectorAll('.tab .label-name')].map(l => l.textContent.trim()))`);
  await p.wait(2500);
  writeFileSync('tabclose-result.txt', `columns ${before} -> ${after}, tabs ${tabs}, session ${S} live before ${was}, after ${live(S)}, zz-tabtest-1 live ${live('zz-tabtest-1')}\n`);
};

// Columns view, closed from outside: {"action":"tab-close","name":"zz-tabtest-2"} in the agent-tabs queue runs the tab × path.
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
  await p.mark('close'); writeFileSync(`${Q}\\close-${S}.json`, JSON.stringify({ action: 'tab-close', name: S })); await p.wait(3500);
  const after = await cols(), tabs = await p.eval(`JSON.stringify([...document.querySelectorAll('.tab .label-name')].map(l => l.textContent.trim()))`);
  await p.wait(2500);
  writeFileSync('tabclose-q-result.txt', `columns ${before} -> ${after}, tabs ${tabs}, session ${S} live before ${was}, after ${live(S)}, zz-tabtest-1 live ${live('zz-tabtest-1')}\n`);
};

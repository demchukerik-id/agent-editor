// The 2026-11-29 bug: after a work-group switch two agent windows had drawn nothing; the user closed them as empty
// and × ended both agents. Now × ends an agent only when its window shows something; a blank window just closes.
// zz-blank: a detached session that draws nothing (status bar off, a silent sleep). Its × must leave it running.
import { writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
const Q = process.env.TEMP + '\\ae-canvas-test\\fast-queue', B = 'zz-blank';
const sh = (c) => { try { return execFileSync('wsl.exe', ['-e', 'bash', '-c', c], { encoding: 'utf8' }); } catch { return ''; } };
const live = s => sh(`tmux has-session -t '=${s}' 2>/dev/null && echo yes`).trim() === 'yes';
export default async p => {
  sh(`tmux kill-session -t '=${B}' 2>/dev/null; tmux new-session -d -s ${B} -x 100 -y 30 'sleep 900' && tmux set -t ${B} status off`);
  const has = s => p.eval(`[...document.querySelectorAll('.tab .label-name')].some(l => l.textContent.trim() === '${s}')`);
  for (let k = 0; k < 80 && !(await has(B)); k++) { if (k % 20 === 0) writeFileSync(`${Q}\\${B}.json`, JSON.stringify({ session: B, column: 1 })); await p.wait(250); }
  await p.wait(2000);
  const xy = JSON.parse(await p.eval(`(() => { const t = [...document.querySelectorAll('.tab')].find(t => t.querySelector('.label-name')?.textContent.trim() === '${B}'); const b = t.querySelector('.tab-actions .action-label'); const r = b.getBoundingClientRect(); return JSON.stringify([r.left + r.width / 2, r.top + r.height / 2]); })()`));
  const was = live(B);
  await p.move(xy); await p.wait(300); await p.click(xy); await p.wait(4000);
  const tab = await has(B), after = live(B);
  writeFileSync('blankclose-result.txt', `blank tab before ${was}; after ×: tab shown ${tab}, session live ${after} (want false, true)\n`);
  sh(`tmux kill-session -t '=${B}' 2>/dev/null`);
};

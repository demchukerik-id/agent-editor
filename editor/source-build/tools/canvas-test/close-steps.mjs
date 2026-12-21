// Canvas card × in a throwaway Agent Editor: the card is sucked into its centre, then the terminal and its tmux
// session end. Opens a tab for zz-tabtest-2 (a detached session the fast loop starts) through the agent-tabs queue.
import { writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
const S = 'zz-tabtest-2', Q = process.env.TEMP + '\\ae-canvas-test\\fast-queue';
const live = () => { try { execFileSync('wsl.exe', ['-e', 'tmux', 'has-session', '-t', '=' + S], { stdio: 'ignore' }); return true; } catch { return false; } };
export default async p => {
  const cards = () => p.eval(`document.querySelectorAll('.ac-card').length`);
  // agent-tabs can miss a request in its first seconds after start: ask again every 5 s until the tab is there
  for (let i = 0; i < 80 && !(await p.eval(`[...document.querySelectorAll('.tab .label-name')].some(l => l.textContent.trim() === '${S}')`)); i++) {
    if (i % 20 === 0) writeFileSync(`${Q}\\${S}.json`, JSON.stringify({ session: S }));
    await p.wait(250);
  }
  await p.wait(800);
  const was = live();
  await p.mark('to canvas'); await p.click('.codicon-agent-canvas'); await p.wait(2400);
  const before = await cards();
  const xy = JSON.parse(await p.eval(`(() => { const r = document.querySelector('.ac-card').getBoundingClientRect(); return JSON.stringify([r.left + r.width / 2, r.top + r.height / 2]); })()`));
  await p.move(xy); await p.wait(300);
  await p.mark('close'); await p.click('.ac-card .ac-x'); await p.wait(2500);
  const after = await cards(), left = await p.eval(`document.querySelectorAll('.ac-plane > canvas').length`);
  await p.wait(2500);
  writeFileSync('close-result.txt', `cards ${before} -> ${after}, debris canvases left ${left}, session ${S} live before ${was}, after ${live()}\n`);
};

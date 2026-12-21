// Columns view, camera grip: six columns (more than the four that fit), then hold the middle button and drag.
// Default settings: the columns follow the hand 1:1 and glide on a little after a fast release; no edge pan.
// Opens zz-tabtest-1..6 through the agent-tabs queue (3..6 are made here and killed at the end).
import { writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
const Q = process.env.TEMP + '\\ae-canvas-test\\fast-queue', N = [1, 2, 3, 4, 5, 6].map(i => 'zz-tabtest-' + i);
const tmux = (...a) => { try { execFileSync('wsl.exe', ['-e', 'tmux', ...a], { stdio: 'ignore' }); } catch { } };
export default async p => {
  for (const s of N.slice(2)) tmux('new-session', '-d', '-s', s);
  const has = s => p.eval(`[...document.querySelectorAll('.tab .label-name')].some(l => l.textContent.trim() === '${s}')`);
  for (const [i, s] of N.entries()) {
    for (let k = 0; k < 80 && !(await has(s)); k++) { if (k % 20 === 0) writeFileSync(`${Q}\\${s}.json`, JSON.stringify({ session: s, column: i + 1 })); await p.wait(250); }
  }
  await p.wait(2500);
  const pan = async () => Number(await p.eval(`(() => { const part = document.querySelector('.part.editor > .content'), g = part.querySelector('.editor-group-container'); return Math.round(part.getBoundingClientRect().left - g.getBoundingClientRect().left); })()`));
  const cols = await p.eval(`document.querySelectorAll('.part.editor .editor-group-container').length`);
  const mid = JSON.parse(await p.eval(`(() => { const r = document.querySelector('.part.editor').getBoundingClientRect(); return JSON.stringify([Math.round(r.left + r.width * .7), Math.round(r.top + r.height / 2)]); })()`));
  const out = [`columns ${cols}`, `pan start ${await pan()}`];
  await p.mark('grip slow -500'); await p.drag(mid, [-500, 0], { ms: 1200, button: 'middle' }); await p.wait(200); out.push(`slow drag -500 then stop: pan ${await pan()}`);
  await p.wait(800); out.push(`after 1s: pan ${await pan()} (no glide expected if the hand had stopped)`);
  await p.mark('grip fast throw +300'); await p.drag(mid, [300, 0], { ms: 120, button: 'middle' }); const t = await pan(); await p.wait(1000);
  out.push(`fast throw +300: pan at release ${t}, after glide ${await pan()}`);
  await p.mark('grip to the end'); await p.drag(mid, [-3000, 0], { ms: 600, button: 'middle' }); await p.wait(1000); out.push(`drag -3000: pan ${await pan()} (clamped at the last column)`);
  out.push(`selection "${await p.eval('String(getSelection())')}"`, `dragging class left on: ${await p.eval(`!!document.querySelector('.agent-columns-dragging')`)}`);
  writeFileSync('grip-result.txt', out.join('\n') + '\n');
  for (const s of N.slice(2)) tmux('kill-session', '-t', '=' + s);
};

// The file panel (agentEditor/browser/filePanel.ts): a pin-note button's open.json opens a page, a Markdown file and a
// picture as cards over the editor; the bar moves a card, expand fills the editor area. Result: filepanel-result.txt.
import { writeFileSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
const HOME = process.env.TEMP + '\\ae-canvas-test\\fast-home', DIR = HOME + '\\.claude\\agent-files';
const Q = process.env.TEMP + '\\ae-canvas-test\\fast-queue', S = 'zz-fp';
// agent-files opens a pin note's file only in the window holding that agent's tab (or a focused one): a detached
// session zz-fp gets a tab first, and its window is where the page docks.
const ask = (path) => { mkdirSync(DIR, { recursive: true }); writeFileSync(DIR + '\\open.json', JSON.stringify({ path, tmux: S, at: Date.now() })); };
const FILES = ['C:\\Users\\demch\\OneDrive\\Desktop\\mascots-gpt-image-2.6\\index.html',
  'C:\\Users\\demch\\OneDrive\\Desktop\\claude code\\agent-browser-chromium\\PROJECT.md',
  'C:\\Users\\demch\\OneDrive\\Desktop\\mascots-gpt-image-2.6\\01.png',
  '/mnt/c/Users/demch/OneDrive/Desktop/claude code/agent-browser-chromium/repo/README.md'];   // a WSL path, as agents print them
export default async p => {
  const out = [];
  const cards = () => p.eval(`JSON.stringify([...document.querySelectorAll('.agent-file-card')].map(c => { const r = c.getBoundingClientRect(); return [c.querySelector('.afc-title').textContent, Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height), !!c.querySelector('iframe')]; }))`);
  try { execFileSync('wsl.exe', ['-e', 'bash', '-c', `tmux kill-session -t '=${S}' 2>/dev/null; tmux new-session -d -s ${S} -x 160 -y 40`]); } catch {}
  const hasTab = () => p.eval(`[...document.querySelectorAll('.tab .label-name')].some(l => l.textContent.trim() === '${S}')`);
  for (let k = 0; k < 60 && !(await hasTab()); k++) { if (k % 20 === 0) writeFileSync(`${Q}\\${S}.json`, JSON.stringify({ session: S, column: 1 })); await p.wait(250); }
  await p.wait(1500);
  out.push('tab ' + await hasTab());
  for (const f of FILES) {
    await p.mark('open ' + f.split('\\').pop()); ask(f);
    for (let k = 0; k < 20; k++) { await p.wait(300); if (JSON.parse(await cards()).some(c => f.split(/[\\/]/).pop() === c[0])) break; }
    await p.wait(900);
  }
  out.push('cards ' + await cards());
  if (!JSON.parse(await cards()).length) { writeFileSync('filepanel-result.txt', out.join('\n') + '\nno cards\n'); return; }
  const bar = JSON.parse(await p.eval(`(() => { const c = [...document.querySelectorAll('.agent-file-card')].find(c => c.querySelector('.afc-title').textContent === 'PROJECT.md'); const r = c.querySelector('.afc-title').getBoundingClientRect(); return JSON.stringify([r.left + 30, r.top + r.height / 2]); })()`));
  // drag the plan's card and let go over another card's page: it must stay where it was let go
  const over = JSON.parse(await p.eval(`(() => { const c = [...document.querySelectorAll('.agent-file-card')].find(c => c.querySelector('.afc-title').textContent === 'index.html'); const r = c.querySelector('.afc-body').getBoundingClientRect(); return JSON.stringify([r.left + 60, r.top + 200]); })()`));
  await p.mark('move'); await p.drag(bar, [over[0] - bar[0], over[1] - bar[1]]); await p.wait(400);
  const let1 = await cards(); await p.move([200, 300]); await p.wait(300); await p.move([600, 700]); await p.wait(300);
  out.push('after move ' + let1);
  out.push('stays after release ' + (let1 === await cards()));
  const ex = JSON.parse(await p.eval(`(() => { const c = [...document.querySelectorAll('.agent-file-card')].find(c => c.querySelector('.afc-title').textContent === 'index.html'); const r = c.querySelector('[data-act=expand]').getBoundingClientRect(); return JSON.stringify([r.left + r.width / 2, r.top + r.height / 2]); })()`));
  await p.mark('expand'); await p.click(ex); await p.wait(600);
  out.push('after expand ' + await cards());
  out.push('editor part ' + await p.eval(`JSON.stringify((() => { const r = document.querySelector('.part.editor').getBoundingClientRect(); return [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]; })())`));
  writeFileSync('filepanel-result.txt', out.join('\n') + '\n');
  try { execFileSync('wsl.exe', ['-e', 'bash', '-c', `tmux kill-session -t '=${S}' 2>/dev/null`]); } catch {}
};

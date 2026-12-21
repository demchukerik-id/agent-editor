// File windows (filePanel.ts): a Markdown file opens next to the click at the remembered size (800 x 520 at first),
// a video gets the editor's own player, and a double-click on the bar expands and restores with a glide.
// Result: filewindow-result.txt (sizes). The recording checks the glide for pops.
import { writeFileSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
const HOME = process.env.TEMP + '\\ae-canvas-test\\fast-home', DIR = HOME + '\\.claude\\agent-files';
const Q = process.env.TEMP + '\\ae-canvas-test\\fast-queue', S = 'zz-fw';
const SAMPLES = process.env.LOCALAPPDATA + '\\AgentEditor\\file-samples\\';
export default async p => {
  const out = [];
  try { execFileSync('wsl.exe', ['-e', 'bash', '-c', `tmux kill-session -t '=${S}' 2>/dev/null; tmux new-session -d -s ${S} -x 160 -y 40`]); } catch {}
  const hasTab = () => p.eval(`[...document.querySelectorAll('.tab .label-name')].some(l => l.textContent.trim() === '${S}')`);
  for (let k = 0; k < 60 && !(await hasTab()); k++) { if (k % 20 === 0) writeFileSync(`${Q}\\${S}.json`, JSON.stringify({ session: S, column: 1 })); await p.wait(250); }
  await p.wait(800);
  const cards = () => p.eval(`JSON.stringify([...document.querySelectorAll('.agent-file-card')].map(c => [c.querySelector('.afc-title').textContent, Math.round(c.offsetLeft), Math.round(c.offsetTop), c.offsetWidth, c.offsetHeight]))`);
  mkdirSync(DIR, { recursive: true });
  for (const f of ['sample.mp4', 'sample.md']) {
    writeFileSync(DIR + '\\open.json', JSON.stringify({ path: SAMPLES + f, tmux: S, at: Date.now() }));
    for (let k = 0; k < 20; k++) { await p.wait(300); if (JSON.parse(await cards()).some(c => c[0] === f)) break; }
    await p.wait(1200);
  }
  out.push('opened ' + await cards());
  const dbl = `(() => { const c = [...document.querySelectorAll('.agent-file-card')].find(c => c.querySelector('.afc-title').textContent === 'sample.md'); c.querySelector('.afc-bar').dispatchEvent(new MouseEvent('dblclick', { bubbles: true })); })()`;
  await p.mark('expand'); await p.eval(dbl); await p.wait(700);
  out.push('expanded ' + await cards());
  await p.mark('restore'); await p.eval(dbl); await p.wait(700);
  out.push('restored ' + await cards());
  writeFileSync('filewindow-result.txt', out.join('\n') + '\n');
};

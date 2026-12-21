// The picture viewer in the file panel (filePanel.ts PIC_JS): open a picture as a card for agent tab zz-pic, so
// picture-check.mjs can zoom it with the wheel and open the tool ring with Alt. Result: picture-result.txt.
import { writeFileSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
const HOME = process.env.TEMP + '\\ae-canvas-test\\fast-home', DIR = HOME + '\\.claude\\agent-files';
const Q = process.env.TEMP + '\\ae-canvas-test\\fast-queue', S = 'zz-pic';
const PIC = process.env.LOCALAPPDATA + '\\AgentEditor\\captures\\test\\final.png';
export default async p => {
  const out = [];
  try { execFileSync('wsl.exe', ['-e', 'bash', '-c', `tmux kill-session -t '=${S}' 2>/dev/null; tmux new-session -d -s ${S} -x 160 -y 40`]); } catch {}
  const hasTab = () => p.eval(`[...document.querySelectorAll('.tab .label-name')].some(l => l.textContent.trim() === '${S}')`);
  for (let k = 0; k < 60 && !(await hasTab()); k++) { if (k % 20 === 0) writeFileSync(`${Q}\\${S}.json`, JSON.stringify({ session: S, column: 1 })); await p.wait(250); }
  await p.wait(1000);
  out.push('tab ' + await hasTab());
  // open the picture the way a click in that tab does (session = the tab's tmux session)
  mkdirSync(DIR, { recursive: true }); writeFileSync(DIR + '\\open.json', JSON.stringify({ path: PIC, tmux: S, at: Date.now() }));
  for (let k = 0; k < 20; k++) { await p.wait(300); if (await p.eval(`!!document.querySelector('.agent-file-card iframe')`)) break; }
  await p.wait(1500);
  out.push('card ' + await p.eval(`JSON.stringify([...document.querySelectorAll('.agent-file-card')].map(c => { const r = c.getBoundingClientRect(); return [c.querySelector('.afc-title').textContent, Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]; }))`));
  writeFileSync('picture-result.txt', out.join('\n') + '\n');
};

// A new chat's start card (2026-12-12): while an agent's chat has no message, a card at the top of the chat says
// what it runs on. zz-card is a tmux session shaped like an agent's (a strip pane, a chat pane) whose chat stays
// empty for 14 s and then prints a line. Its entry goes into start.json; the card must show, and go with the line.
// Writes startcard-result.txt.
import { writeFileSync, readFileSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
const Q = process.env.TEMP + '\\ae-canvas-test\\fast-queue', S = 'zz-card', DIR = process.env.USERPROFILE + '\\.claude\\agent-files', FILE = DIR + '\\start.json';
const sh = (c) => { try { return execFileSync('wsl.exe', ['-e', 'bash', '-c', c], { encoding: 'utf8' }); } catch (e) { return 'ERR ' + e.message; } };
const entries = () => { try { return JSON.parse(readFileSync(FILE, 'utf8')); } catch { return {}; } };
export default async p => {
  sh(`tmux kill-session -t '=${S}' 2>/dev/null; tmux new-session -d -s ${S} -x 120 -y 40 'printf "  strip\\n  Testbird v1.0\\n"; sleep 900' && tmux set -w -t ${S} pane-border-style hidden && tmux set -w -t ${S} pane-active-border-style hidden && tmux split-window -t ${S} -v -l 33 'sleep 16; echo "> the first message"; sleep 900'`);
  mkdirSync(DIR, { recursive: true });
  writeFileSync(FILE, JSON.stringify({ ...entries(), [S]: { tool: 'claude', ver: '2.1.346', model: 'fable 5.2', ctx: '1m context', effort: 'medium', account: 'alex@example.com', fresh: '', at: Date.now() / 1000 } }));
  const has = () => p.eval(`[...document.querySelectorAll('.tab .label-name')].some(l => l.textContent.trim() === '${S}')`);
  for (let k = 0; k < 60 && !(await has()); k++) { if (k % 20 === 0) writeFileSync(`${Q}\\${S}.json`, JSON.stringify({ session: S, column: 1 })); await p.wait(250); }
  sh(`tmux resize-pane -t ${S}:0.0 -y 4`);
  const card = () => p.eval(`(() => { const c = document.querySelector('.agent-start-card'); if (!c) return 'no card';
    const s = c.parentElement.getBoundingClientRect(), b = c.querySelector('.box').getBoundingClientRect(), row = s.height / ${40};
    return 'card at row ' + (Math.round((c.getBoundingClientRect().top - s.top) / (s.height / Math.round(s.height / (c.offsetHeight / 9))) * 10) / 10) + ', box ' + Math.round(b.width) + 'x' + Math.round(b.height) + ' px inside ' + c.offsetWidth + 'x' + c.offsetHeight + (b.bottom > c.getBoundingClientRect().bottom ? ' (BOX CUT OFF)' : '') + ', text: ' + c.textContent.replace(/\\s+/g, ' '); })()`);
  const out = ['tab shown ' + await has()];
  let first = 'no card'; for (let k = 0; k < 24 && first === 'no card'; k++) { await p.wait(250); first = await card(); }
  out.push('empty chat: ' + first);
  await p.wait(14000); out.push('after the first message: ' + await card() + ' (want no card)');
  const left = entries(); delete left[S]; writeFileSync(FILE, JSON.stringify(left));
  writeFileSync('startcard-result.txt', out.join('\n') + '\n');
  sh(`tmux kill-session -t '=${S}' 2>/dev/null`);
};

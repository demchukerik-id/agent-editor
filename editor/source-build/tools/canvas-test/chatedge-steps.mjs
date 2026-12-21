// The chat edge (2026-12-11; 2026-12-19 the layer starts one row higher, 3 rows tall): where an agent's chat runs in under its strip, letters lift off while the chat moves.
// zz-edge is a tmux session shaped like an agent's: a top pane (the strip) and a pane below that prints lines for
// 8 s and then rests. Measures the effect's layer while the chat moves and at rest; writes chatedge-result.txt.
import { writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
const Q = process.env.TEMP + '\\ae-canvas-test\\fast-queue', S = 'zz-edge';
const sh = (c) => { try { return execFileSync('wsl.exe', ['-e', 'bash', '-c', c], { encoding: 'utf8' }); } catch (e) { return 'ERR ' + e.message; } };
export default async p => {
  sh(`tmux kill-session -t '=${S}' 2>/dev/null; tmux new-session -d -s ${S} -x 120 -y 40 'printf "  strip\\n  Testbird v1.0\\n"; sleep 900' && tmux set -w -t ${S} pane-border-style hidden && tmux set -w -t ${S} pane-active-border-style hidden && tmux split-window -t ${S} -v -l 33 'sleep 7; for i in $(seq 1 60); do echo "line $i: the quick brown fox jumps over the lazy dog and keeps on running through the chat"; sleep 0.13; done; sleep 900'`);
  const has = () => p.eval(`[...document.querySelectorAll('.tab .label-name')].some(l => l.textContent.trim() === '${S}')`);
  for (let k = 0; k < 60 && !(await has()); k++) { if (k % 20 === 0) writeFileSync(`${Q}\\${S}.json`, JSON.stringify({ session: S, column: 1 })); await p.wait(250); }
  const layer = () => p.eval(`(() => { const c = document.querySelector('canvas.agent-chat-edge'); if (!c) return 'no layer';
    const s = c.parentElement, rows = Math.round(s.clientHeight / (c.offsetHeight / 3)), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
    let ink = 0, strong = 0; for (let i = 3; i < d.length; i += 4) { ink += d[i]; if (d[i] > 40 && (Math.abs(d[i - 3] - d[i - 2]) > 12 || d[i - 3] > 120)) strong++; }
    return 'row ' + Math.round(c.offsetTop / (c.offsetHeight / 3)) + ' of ' + rows + ', ' + c.offsetWidth + 'x' + c.offsetHeight + ' px, ink ' + Math.round(ink / 255) + ', letter pixels ' + strong; })()`);
  const out = ['tab shown ' + await has()];
  const dbg = () => p.eval(`JSON.stringify([...document.querySelectorAll('.xterm')].map(x => x.dataset.agentChatEdge))`);
  sh(`tmux resize-pane -t ${S}:0.0 -y 4`);   // the strip is 4 rows high once the tab's size is known
  await p.wait(2500); out.push('before the chat moves: ' + await layer());
  // the lines fill the pane first; the chat's first rows move once it is full. Watch for 14 s and keep the strongest sample.
  let most = 0, when = 0, seen = 0;
  for (let k = 0; k < 56; k++) { await p.wait(250); const n = +(/letter pixels (\d+)/.exec(await layer()) || [0, 0])[1]; if (n) seen++; if (n > most) { most = n; when = k * 250; } }
  out.push(`while the chat moves: most letter pixels ${most} (at ${when} ms), samples with letters ${seen} of 56`);
  await p.wait(3000); const a = await layer(); await p.wait(1200); const b = await layer();
  out.push('at rest: ' + a, 'at rest 1.2 s later: ' + b + (a === b ? ' (still)' : ' (CHANGED)'));
  out.push('first chat row per terminal: ' + await dbg());
  writeFileSync('chatedge-result.txt', out.join('\n') + '\n');
  sh(`tmux kill-session -t '=${S}' 2>/dev/null`);
};

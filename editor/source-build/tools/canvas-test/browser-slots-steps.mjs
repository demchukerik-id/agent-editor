// Browser slots: park and expand, for motion-check (test editor in browser mode, see browser-slots-check.mjs)
export default async p => {
  const slot = k => `.agent-slot:nth-child(${k})`;
  await p.wait(400); await p.click(slot(1)); await p.wait(7000);
  for (const n of [1, 2]) { await p.mark('park' + n); await p.click(slot(1)); await p.wait(1000); await p.mark('expand' + n); await p.click(slot(1)); await p.wait(1200); }
  const t = JSON.parse(await p.eval(`(() => { const r = document.querySelector('.row-actions .title').getBoundingClientRect(), s = document.querySelector('.agent-slot').getBoundingClientRect(); return JSON.stringify([r.left + 420, r.top + 14, s.left + 30, s.top + 20]); })()`));
  await p.mark('dragin'); await p.drag([t[0], t[1]], [t[2] - t[0], t[3] - t[1]], { ms: 900 }); await p.wait(1000);
  await p.click(slot(1)); await p.wait(1200);
  await p.eval(`document.querySelector('.row-actions .tab .tab-actions .action-label').click()`); await p.wait(500);
};

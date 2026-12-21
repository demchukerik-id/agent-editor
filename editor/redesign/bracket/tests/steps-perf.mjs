// Times the first page switch and the dialog open, split into script and layout.
export default async p => {
  await p.wait(3000);
  const t = async (name, js) => console.log(name, await p.eval(`(() => { const t0 = performance.now(); ${js}; const t1 = performance.now(); document.body.offsetHeight; const t2 = performance.now(); return 'script ' + (t1 - t0).toFixed(1) + ' ms, layout ' + (t2 - t1).toFixed(1) + ' ms'; })()`));
  await t('voices tab', `document.querySelector('.tab[data-tab=voices]').click()`); await p.wait(800);
  await t('agents tab', `document.querySelector('.tab[data-tab=agents]').click()`); await p.wait(800);
  await t('dict tab', `document.querySelector('.tab[data-tab=dict]').click()`); await p.wait(800);
  await t('dialog', `document.querySelector('#gear').click()`); await p.wait(800);
  console.log('counts', await p.eval(`document.querySelectorAll('*').length + ' nodes, ' + document.querySelectorAll('canvas').length + ' canvases'`));
};

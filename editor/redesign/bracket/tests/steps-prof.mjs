// Splits the voices tab switch into its steps to find the slow one.
export default async p => {
  await p.wait(1600);
  console.log(await p.eval(`(() => {
    const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)], out = [];
    let t = performance.now(); const lap = n => { document.body.offsetHeight; const x = performance.now(); out.push(n + ' ' + (x - t).toFixed(1)); t = x; };
    lap('idle');
    const tab = $('.tab[data-tab=voices]'); $$('.tab').forEach(x => x.classList.toggle('on', x === tab)); lap('tab classes');
    const pg = $('.page[data-page=voices]'); $$('.page').forEach(q => { if (q === pg) { q.hidden = false; q.classList.remove('off'); } else q.classList.add('off'); }); lap('show page');
    pg.classList.remove('enter'); void pg.offsetWidth; pg.classList.add('enter'); lap('replay enter');
    $$('.page[data-page=voices] .ticks').forEach(k => { k.classList.remove('draw'); void k.offsetWidth; k.classList.add('draw'); }); lap('ticks');
    return out.join(' | ') + ' | nodes ' + document.querySelectorAll('*').length + ' | anims ' + document.getAnimations().length;
  })()`));
};

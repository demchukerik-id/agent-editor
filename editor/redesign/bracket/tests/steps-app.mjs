// Drives every interaction of agent-editor-bracket.html and records a check per step into window.__checks.
export default async p => {
  const ok = async (name, js) => p.eval(`(() => { const v = (${js}); (window.__checks ||= []).push([${JSON.stringify(name)}, !!v]); return v; })()`);
  await p.wait(1200);
  await ok('boot: rows drawn', `document.querySelectorAll('#rows .row').length > 0`);
  await ok('boot: stats counted', `document.querySelector('#stats [data-k=sessions]').textContent !== '0'`);

  await p.mark('tab voices'); await p.click('.tab[data-tab=voices]'); await p.wait(700);
  await ok('voices page shown', `!document.querySelector('.page[data-page=voices]').hidden && document.querySelectorAll('.vcard').length > 0`);
  await p.click('.vcard .vplay'); await p.wait(500);
  await ok('voice plays', `document.querySelector('.vcard.playing') !== null`);
  await p.drag('.vcard:nth-child(2) .vname', [-60, 0], { ms: 400 }); await p.wait(200);
  await ok('voice volume drag', `/\\d+%/.test(document.querySelector('.vcard:nth-child(2) .vname').textContent)`);

  await p.mark('tab agents'); await p.click('.tab[data-tab=agents]'); await p.wait(700);
  await ok('agents grid', `document.querySelectorAll('.acard').length > 0`);
  await p.click('#seg button[data-v=space]'); await p.wait(600);
  await ok('agents space', `document.querySelectorAll('.tile').length > 0`);

  await p.mark('tab dict'); await p.click('.tab[data-tab=dict]'); await p.wait(600);
  await p.click('#q'); await p.type('voice'); await p.wait(300);
  await ok('search filters', `document.querySelector('#qn').textContent !== ''`);
  await p.key('Escape'); await p.wait(200);
  await p.click('.drow.long .more'); await p.wait(200);
  await ok('long dictation expands', `document.querySelector('.drow.open') !== null`);

  await p.mark('dialog open'); await p.click('#gear'); await p.wait(700);
  await ok('dialog open', `!document.querySelector('.scrim').hidden`);
  await p.click('#rMic button[data-opts]'); await p.wait(500);
  await ok('ghost buttons visible', `[...document.querySelectorAll('.btn.ghost')].filter(b => b.offsetParent).every(b => getComputedStyle(b).opacity === '1')`);
  await ok('mic options open', `document.querySelectorAll('.opts .mi').length > 1`);
  await p.click('.opts .mi:nth-child(2)'); await p.wait(500);
  await ok('mic picked', `document.querySelector('#micName').textContent.length > 0 && !document.querySelector('.opts')`);
  await p.click('#chShort'); await p.wait(200);
  await ok('shortcut capture on', `document.querySelector('#rShort').classList.contains('capture')`);
  await p.key('a'); await p.wait(300);
  await ok('single typing key refused with blink', `document.querySelector('#shortV .err.blink3') !== null && document.querySelector('#rShort').classList.contains('capture')`);
  await p.key('Escape'); await p.wait(200);
  await ok('shortcut capture cancelled', `!document.querySelector('#rShort').classList.contains('capture')`);
  await p.mark('dialog close'); await p.key('Escape'); await p.wait(500);
  await ok('dialog closed', `document.querySelector('.scrim').hidden`);

  await p.mark('calendar'); await p.click('#calBtn'); await p.wait(500);
  await ok('calendar open', `!document.querySelector('.cal').hidden`);
  await p.eval(`(() => { const d = [...document.querySelectorAll('.cal .d.has')].filter(x => !x.classList.contains('today') && !x.classList.contains('out')).pop(); window.__day = d && d.dataset.day; d && d.click(); })()`); await p.wait(900);
  await ok('past day shown', `document.querySelector('#dayPick').classList.contains('show')`);
  await ok('stats digits roll on day change', `document.querySelector('#stats .roll') !== null`);
  await p.click('#dayBack'); await p.wait(700);
  await ok('back to today', `!document.querySelector('#dayPick').classList.contains('show')`);

  await p.mark('menu'); await p.click('#moreBtn'); await p.wait(400);
  await p.key('ArrowDown'); await p.key('ArrowDown'); await p.wait(150);
  await ok('menu keyboard', `document.querySelector('.pop .mi.kb') !== null`);
  await p.key('Escape'); await p.wait(300);

  await p.mark('row hover'); await p.move([0, 0]);
  await p.eval(`(() => { const r = document.querySelector('#rows .row').getBoundingClientRect(); window.__row = [r.left + 60, r.top + 20]; })()`);
  const xy = await p.eval('window.__row'); await p.move(xy); await p.wait(900);
  await ok('hover card', `document.querySelector('.hcard') !== null`);
  await p.click('#rows .row'); await p.wait(500);
  await ok('cursor snapped to row', `(() => { const c = document.querySelector('#rows .cursor'), r = document.querySelector('#rows .row.sel'); return c && r && c.style.top === r.offsetTop + 'px'; })()`);
  await ok('row selected + toast', `document.querySelector('#rows .row.sel') && document.querySelector('.toast')`);

  await p.mark('group switch'); await p.click('#groups .group:not(.showing)'); await p.wait(600);
  await ok('group switched', `document.querySelectorAll('#groups .group.showing').length === 1`);
  await ok('no script errors', `window.__errs.length === 0`);
  const checks = JSON.parse(await p.eval('JSON.stringify(window.__checks)'));
  console.log(`CHECKS ${checks.filter(c => c[1]).length}/${checks.length} passed`);
  checks.filter(c => !c[1]).forEach(c => console.log('FAIL ' + c[0]));
  console.log('ERRS ' + await p.eval('JSON.stringify(window.__errs)'));
};

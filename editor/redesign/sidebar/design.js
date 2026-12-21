// Design layer for the sidebar workbench (Otter, the user 2026-11-28/29). Loaded after the page's own script, it changes
// the copy of the editor without touching its markup, so options can be switched side by side.
// Round 3 (2026-11-29): the user picked V1 Layout for the group icons and asked for variations of everything around
// it, with no rail line and no sliding mark. This file does the Groups pane, both section headers and the switcher;
// agents.js does the Sessions list (day card, rows, working sign, hover card); maker.js the "made by" bar.
//   E  section headers   E1 Index, E2 Summary, E3 Band
//   S  showing group     S1 Lit, S2 Plate, S3 Corners
(function () {
  const SB = (window.SB = window.SB || { opts: {} });
  const D = window.SIDEBAR_DATA;
  const DIMS = {
    E: ['Headers', {
      E1: ['Index', 'The round-2 look: a number and a hairline. Tidy, but the number and the line carry no information.'],
      E2: ['Summary', 'No line. Each header says something true: which group is showing, how many agents are live, and in amber how many wait on you, also while folded.'],
      E3: ['Band', 'A darker band behind each header with a count pill. The sections separate clearly, but it adds weight.'] }, 'E3'],
    S: ['Showing group', {
      S1: ['Lit', 'Only the layout icon lights up, and the name turns cyan. The quietest option, with no shape around the row.'],
      S2: ['Plate', 'A soft rounded plate behind the row, inset from the edges, fading in place, with the icon lit. Clear at a glance and not loud.'],
      S3: ['Corners', 'Four small brackets close in around the row (the Bracket look). The most distinctive, but busier next to the icon.'] }, 'S1'],
    T: ['Day card', {
      T1: ['Numbers', 'Three numbers inside corner brackets: live of today, worked, written. They count up when the list opens, and changed digits roll in like the Bracket library. A tick ruler under each fills to match.'],
      T4: ['Chart', 'Only the activity chart (pick its design below).'],
      T5: ['Both', 'The numbers on top and the activity chart under them: the totals and when they happened.'] }, 'T5'],
    N: ['Numbers', {
      N0: ['Now', 'The card as it is: three numbers in corner brackets with tick rulers.'],
      N1: ['Tapes', 'Otter. Heading tapes: each number on its own scale that slides under a fixed marker; the written tape keeps gliding.'],
      N2: ['Blocks', 'Otter. Block readouts: label plates that boot block, outline, text; digits land from slashed boxes; meters of cells.'],
      N3: ['Dials', 'Wren. Ring dials: each number inside its own instrument ring; arcs sweep in with the count.'],
      B1: ['Lead line', 'Block readouts, tokens written lead big over a long meter; live and worked side by side under it.'],
      B2: ['Rack', 'Block readouts in three aligned rows: plate, value, meter.'],
      B3: ['Split', 'The pick (the user, 2026-11-30): block readouts with a live tile, one cell per agent in its color; worked and written stacked beside it. Numbers turn like an odometer.'] }, 'B3'],
    H: ['Activity', {
      H1: ['Heat rows', 'Who worked when. One row per agent with its mascot as the label, one cell per 15 minutes; the brighter the cell, the more it wrote. A faint dot means it was open but quiet. Its total at the end of the row.'],
      H2: ['Tide', 'How busy the team was. Everyone\'s output stacked into one flowing shape, each agent a layer in its color; the peak is marked and the live edge breathes. It draws itself in from the left.'],
      H3: ['Code skyline', 'The skyline in the black hole\'s code characters. A column per 15 minutes, one character per agent at work; the character says how hard it worked (· : = #). The live column keeps typing. It rains in when it opens.'],
      G1: ['Pure grid', 'Round 11, no text: just the cells, one row per live agent. Hover a cell: who it is, the stretch, minutes writing, tokens and what it said it did. Click: the whole stretch.'],
      G2: ['Mascot rail', 'No names: each row starts with the agent\'s own mascot, so you know the row at a glance. Hover a cell for the card, click for the stretch.'],
      G3: ['Beads', 'Each agent a thread with a bead per busy stretch; the bigger the bead, the more it wrote; the live one pulses. Hover for the card, click for the stretch.'] }, 'G3'],
    Q: ['Hover card', {
      Q0: ['Card', 'The first one: a full card with name, time, three numbers, its summary and a hint.'],
      Q1: ['Line', 'The most minimal: one dark pill over the bead with a caret pointing at it. Mascot, name, time and tokens on one line, what it did on the next.'],
      Q2: ['Bracket', 'No box: corner brackets in the agent\'s color lock onto the card. Name and time, its summary, then minutes, tokens and asks in one quiet line.'],
      Q3: ['Leader', 'Out of the way: the card sits beside the side bar, level with the bead, and a hairline draws from the bead (a dot marks it) to the card.'] }, 'Q1'],
    P: ['Hour window', {
      P1: ['Summary', 'Click a cell in the chart. Three short sections: what you asked, what it did (its own spoken summaries), the files it edited; minutes and tokens in the footer.'],
      P2: ['Timeline', 'The stretch as a strip: writing in the agent\'s color, your messages and its replies as marks; then the same in time order.'],
      P3: ['Chat', 'Your requests and its answers as a short conversation, with the files it edited at the bottom.'] }, 'P1'],
    R: ['Rows', {
      R1: ['Two lines', 'Realigned: the mascot centred on its text, the state icon in its own column, so names line up.'],
      R2: ['By project', 'Agents under their project name, one aligned grid: mascot, state icon, name over task, memory.'],
      R3: ['Cards', 'Each live agent on its own card with three labeled numbers.'],
      R4: ['Project cards', 'Each project is a card framed by corner brackets in its outline color. The header names the main agent and how many wait on you.'] }, 'R4'],
    W: ['State icon', {
      K1: ['Disk', 'A black hole in miniature: a dark core with a warm rim, and code characters orbiting on a tilted disk, faster when the agent writes faster.'],
      K2: ['Glyph roll', 'One slot where a new code character rolls in from above, in the code colors, paced by how fast the agent writes.'],
      K3: ['Stream', 'A line of code characters streaming past, appearing on the right and fading on the left.'] }, 'K3'],
    C: ['Hover card', {
      C3: ['Day', 'What it is on now, its day as a bar (span faint, worked share solid), and its memory with compactions.'],
      C5: ['Gauge', 'Memory as a ring round the mascot that draws itself in as the card opens, the percentage counting up, then now, three numbers and the project.'],
      C7: ['Dial', 'The Bracket version: 60 tick marks that light one by one up to the memory used, an amber notch per compaction, corner brackets on the card.'],
      C8: ['Glyph ring', 'The black hole as a gauge: code characters circle the mascot, the memory share lit in code colors. It turns while the agent works and pulses amber while it waits.'],
      C9: ['Gauge + day', 'A smaller ring beside the numbers, then the agent\'s day bar and what it is on now: Gauge and Day in one.'] }, 'C9'],
  };
  const PICK_WHY = 'The chart now uses real activity: every agent\'s output in 5-minute steps, read from its own transcript, so the busy and quiet stretches are true. Heat rows is the pick: you see each agent\'s day at once and it matches the list below. Tide is the most beautiful, Code skyline the most on-brand.';

  // ---- Groups: V1 Layout icons (the user's pick, round 2) -----------------------------------------------------------
  // Demo groups made of today's agents; group-01 has the real saved layout (three columns, the middle split in three).
  const leaf = (who, project) => ({ who, project });
  const GROUPS = [
    { name: 'group-01', layout: { o: 'h', c: [leaf('Cinder'), { o: 'v', c: [leaf('Quill', 1), leaf('Echo'), leaf('Calla', 1)] }, leaf('Otter', 1)] } },
    { name: 'group-02', layout: { o: 'h', c: [Object.assign(leaf('Forge', 1), { s: 3 }), Object.assign(leaf('Gully', 1), { s: 2 })] } },
    { name: 'group-03', layout: { o: 'h', c: [leaf('Fjord', 1), { o: 'v', c: [leaf('Lark'), leaf('Lantern')] }] } },
  ];
  const TEAL = '#3aa6a6';   // the agent-editor-redesign project's outline (#2a8c8c), lifted to read at 1 px
  const windows = (n) => n.c ? n.c.flatMap(windows) : n.who ? [n] : [];
  function cut(n, x, y, w, h, out) {
    if (!n.c) return out.push({ n, x, y, w, h });
    const along = n.o === 'h' ? w : h, room = along - (n.c.length - 1), total = n.c.reduce((a, k) => a + (k.s || 1), 0);
    let at = 0, used = 0;
    n.c.forEach((k, i) => {
      used += k.s || 1;
      const end = i === n.c.length - 1 ? room : Math.round(room * used / total), len = end - at;
      if (n.o === 'h') cut(k, x + at + i, y, len, h, out); else cut(k, x, y + at + i, w, len, out);
      at = end;
    });
  }
  const svg = (w, h, body, cls = '') => `<svg class="${cls}" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" shape-rendering="crispEdges">${body}</svg>`;
  // Both looks are drawn, one over the other; the showing one fades in, so a switch crossfades instead of jumping.
  function iconLayout(g) {
    const W = 17, H = 13;
    if (!windows(g.layout).length) return svg(W, H, `<rect x=".5" y=".5" width="${W - 1}" height="${H - 1}" fill="none" stroke="#6b777e" stroke-dasharray="2 1"/>`);
    const out = []; cut(g.layout, 0, 0, W, H, out);
    const draw = (on) => out.map(({ n, x, y, w, h }) => {
      const edge = n.project ? TEAL : on ? '#7cc8ea' : '#7d8a90', fill = on ? (n.project ? TEAL : '#7cc8ea') : 'none';
      return `<rect x="${x + .5}" y="${y + .5}" width="${w - 1}" height="${h - 1}" fill="${fill}" fill-opacity="${on ? .25 : 0}" stroke="${edge}"/>`;
    }).join('');
    return svg(W, H, draw(false), 'off') + svg(W, H, draw(true), 'lit');
  }

  const ease = 'cubic-bezier(.2, .8, .2, 1)';
  const css = document.createElement('style');
  css.textContent = `
    .side-title h2 { font-size: 0; }
    .sidebar .pane-header::after { display: none; }
    .pane-header .add { width: 20.5px; height: 18px; display: grid; place-items: center; color: var(--side-action); border-radius: 3px; font-size: 14px; transition: color 160ms, box-shadow 160ms; }
    .pane-header .add:hover { color: var(--side-chev); box-shadow: inset 0 0 0 1px rgba(124, 200, 234, .35); }
    .pane-header .name { flex: 1; display: flex; align-items: center; gap: 7px; transition: color 200ms; min-width: 0; }
    .pane-header .sum { font: 9px Consolas, monospace; letter-spacing: 0; color: #7d8a90; margin-right: 6px; display: flex; gap: 6px; white-space: nowrap; }
    .pane-header .sum .waiting { color: #ffa759; }
    .pane.open .pane-header .sum .foldonly { display: none; }

    /* E1 Index */
    .sidebar.e-E1 .pane-header .name::before { content: attr(data-n); font: 600 9px Consolas, monospace; color: #7cc8ea; letter-spacing: 0; transition: color 200ms; }
    .sidebar.e-E1 .pane-header .name::after { content: ''; flex: 1; height: 1px; background: rgba(230, 240, 245, .16); margin-right: 6px; }
    .sidebar.e-E1 .pane.closed .pane-header .name::before { color: #6b777e; }
    .sidebar.e-E1 .pane-header .sum { display: none; }
    /* E2 Summary: no line; the label in light grey, a true summary at the right */
    .sidebar.e-E2 .pane-header { height: 24px; }
    .sidebar.e-E2 .pane.sessions { margin-top: 4px; }
    .sidebar.e-E2 .pane-header .name { color: #b7c2c7; }
    .sidebar.e-E2 .pane-header:hover .name { color: #e3e9ec; }
    /* E3 Band */
    .sidebar.e-E3 .pane-header { height: 22px; background: #262d32; box-shadow: 0 1px 0 rgba(0, 0, 0, .25); }
    .sidebar.e-E3 .pane + .pane { margin-top: 2px; }
    .sidebar.e-E3 .pane-header .sum { display: none; }
    .sidebar.e-E3 .pane-header .name::after { content: attr(data-count); font: 9px Consolas, monospace; letter-spacing: 0; color: #cdd5d9; background: #353d43; padding: 0 5px; border-radius: 7px; line-height: 13px; }

    /* Folding animates: Groups' rows open and close in place, Sessions grows into the room left. */
    .sidebar .pane.groups > .body { display: grid !important; grid-template-rows: 1fr; padding: 0; transition: grid-template-rows 260ms ${ease}; }
    .sidebar .pane.groups.closed > .body { grid-template-rows: 0fr; }
    .sidebar .pane.groups .rows { position: relative; min-height: 0; overflow: hidden; padding: 2px 0 4px; }
    .sidebar .pane.groups.closed .rows { padding: 0; }
    .sidebar .pane.sessions { flex: 0 1 19.5px; overflow: hidden; transition: flex-grow 280ms ${ease}; }
    .sidebar .pane.sessions.open { flex-grow: 1; }
    .sidebar .pane.sessions.closed > .body { display: flex; }

    /* Group rows */
    .grow { position: relative; gap: 8px; height: 22px; padding-left: 21px; padding-right: 12px; color: #aeb9be; overflow: visible;
      transition: height 220ms ${ease}, opacity 220ms, color 220ms; }
    .grow::before, .grow::after { content: ''; position: absolute; pointer-events: none; opacity: 0; transition: opacity 220ms, transform 260ms ${ease}, background 220ms; }
    .grow > * { position: relative; z-index: 1; }
    .grow.enter { height: 0; opacity: 0; }
    .grow:hover { background: none; color: #e3e9ec; }
    .grow .gn { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .grow small { font: 9px Consolas, monospace; color: #6b777e; transition: color 220ms; }
    .grow i.gi { position: relative; width: 17px; height: 13px; transform: none; box-shadow: none !important; background: none !important; margin: 0; display: block; flex: none; }
    .grow i.gi svg { position: absolute; inset: 0; display: block; transition: opacity 240ms; }
    .grow i.gi svg.lit { opacity: 0; }
    .grow.on i.gi svg.lit { opacity: 1; }
    .grow.on i.gi svg.off { opacity: 0; }
    .grow:not(.on):hover i.gi svg.off { filter: brightness(1.35); }
    .grow.on { color: #dff2fa; }
    .grow.on small { color: #7cc8ea; }
    .grow input { font: inherit; color: #eef2f4; background: #232a2f; border: 1px solid #7cc8ea; outline: 0; width: 120px; padding: 0 3px; height: 17px; }
    /* S1 Lit: the icon and name only */
    .sidebar.s-S1 .grow.on { color: #7cc8ea; }
    .sidebar.s-S1 .grow::before { inset: 3px 6px; border-radius: 3px; background: rgba(124, 200, 234, .045); }
    .sidebar.s-S1 .grow:hover::before { opacity: 1; }
    /* S2 Plate: a soft plate inset from the sides, fading in where it is */
    .sidebar.s-S2 .grow::before { inset: 1px 6px; border-radius: 4px; background: rgba(124, 200, 234, .11); box-shadow: inset 0 0 0 1px rgba(124, 200, 234, .1); transform: scale(.97); }
    .sidebar.s-S2 .grow.on::before { opacity: 1; transform: none; }
    .sidebar.s-S2 .grow:not(.on):hover::before { opacity: .45; transform: none; background: rgba(230, 240, 245, .05); box-shadow: none; }
    /* S3 Corners: four brackets close in around the row */
    .sidebar.s-S3 .grow::before { inset: 2px 6px; transform: scale(1.06, 1.3);
      background: linear-gradient(#7cc8ea, #7cc8ea) 0 0 / 5px 1px no-repeat, linear-gradient(#7cc8ea, #7cc8ea) 0 0 / 1px 5px no-repeat,
        linear-gradient(#7cc8ea, #7cc8ea) 100% 0 / 5px 1px no-repeat, linear-gradient(#7cc8ea, #7cc8ea) 100% 0 / 1px 5px no-repeat,
        linear-gradient(#7cc8ea, #7cc8ea) 0 100% / 5px 1px no-repeat, linear-gradient(#7cc8ea, #7cc8ea) 0 100% / 1px 5px no-repeat,
        linear-gradient(#7cc8ea, #7cc8ea) 100% 100% / 5px 1px no-repeat, linear-gradient(#7cc8ea, #7cc8ea) 100% 100% / 1px 5px no-repeat; }
    .sidebar.s-S3 .grow.on::before { opacity: 1; transform: none; }
    .sidebar.s-S3 .grow::after { inset: 2px 6px; background: rgba(124, 200, 234, .05); }
    .sidebar.s-S3 .grow.on::after { opacity: 1; }

    /* the switcher */
    .opts { position: fixed; right: 14px; bottom: 14px; z-index: 50; width: 400px; padding: 10px 12px; font: 11px Consolas, monospace; color: #cdd5d9;
      background: #1b2126; border: 1px solid #3a444b; box-shadow: 0 6px 24px rgba(0, 0, 0, .45); }
    .opts h3 { margin: 0 0 6px; font: 600 10px Consolas, monospace; letter-spacing: .16em; color: #9aa6ac; }
    .opts .q { margin-bottom: 8px; color: #9aa6ac; line-height: 1.35; }
    .opts .set { display: grid; grid-template-columns: 86px 1fr; gap: 4px; margin: 3px 0; align-items: center; }
    .opts .set .bs { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; }
    .opts .set > span { color: #9aa6ac; }
    .opts button { font: inherit; color: #cdd5d9; background: #262e34; border: 1px solid #3a444b; padding: 3px 4px; cursor: pointer; transition: background 160ms, color 160ms; white-space: nowrap; }
    .opts button:hover { background: #2e373e; }
    .opts button.on { color: #0f1418; background: #7cc8ea; border-color: #7cc8ea; }
    .opts button.pick::after { content: ' *'; }
    .opts .why { min-height: 44px; color: #9aa6ac; line-height: 1.4; margin: 8px 0 6px; }
    .opts .why b { color: #eef2f4; font-weight: 600; }
    .opts .min { position: absolute; right: 8px; top: 6px; background: none; border: 0; color: #6b777e; padding: 0; }
    .opts.small > :not(h3):not(.min) { display: none; }
  `;
  document.head.appendChild(css);

  const side = document.querySelector('.sidebar');
  const panes = [...document.querySelectorAll('.pane')];
  panes.forEach((p, k) => {
    const name = p.querySelector('.pane-header .name');
    name.dataset.n = String(k + 1).padStart(2, '0');
    name.innerHTML = `<span>${name.textContent}</span>`;
    const sum = document.createElement('span'); sum.className = 'sum';
    const acts = p.querySelector('.pane-header .acts');
    if (acts) acts.before(sum); else p.querySelector('.pane-header').appendChild(sum);
  });

  // ---- Groups rows ------------------------------------------------------------------------------------------------------
  const gPane = panes[0], head = gPane.querySelector('.pane-header'), body = gPane.querySelector('.body');
  body.innerHTML = '<div class="rows"></div>';
  const list = body.firstChild;
  const add = document.createElement('i'); add.className = 'ci add'; add.textContent = ''; add.title = 'New group';
  head.appendChild(add);
  let showing = 0;
  const rows = () => [...list.querySelectorAll('.grow')];
  function paint() {
    rows().forEach((row, i) => {
      const g = GROUPS[i], on = i === showing;
      row.classList.toggle('on', on);
      if (!row.querySelector('.gi').innerHTML) row.querySelector('.gi').innerHTML = iconLayout(g);
      row.querySelector('small').textContent = windows(g.layout).length || '';
      row.title = on ? `${g.name} (showing)` : `Switch to ${g.name}`;
    });
    summary();
  }
  function row(g) {
    const r = document.createElement('div');
    r.className = 'grow';
    r.innerHTML = `<i class="gi"></i><span class="gn"></span><small></small>`;
    r.querySelector('.gn').textContent = g.name;
    r.onclick = () => { if (r.querySelector('input')) return; showing = rows().indexOf(r); paint(); };
    list.appendChild(r);
    return r;
  }
  GROUPS.forEach(row);
  add.onclick = (e) => {
    e.stopPropagation();
    if (gPane.classList.contains('closed')) head.click();
    if (list.querySelector('input')) return list.querySelector('input').focus();
    const g = { name: `group-${String(GROUPS.length + 1).padStart(2, '0')}`, layout: { c: [] } };
    GROUPS.push(g);
    const r = row(g);
    r.classList.add('enter');
    paint();
    requestAnimationFrame(() => requestAnimationFrame(() => r.classList.remove('enter')));
    const name = r.querySelector('.gn'), input = document.createElement('input');
    input.value = g.name; name.replaceWith(input); input.focus(); input.select();
    const done = (keep) => {
      if (!input.isConnected) return;
      const v = input.value.trim();
      input.onblur = null;
      if (!keep || !v) { GROUPS.splice(GROUPS.indexOf(g), 1); r.classList.add('enter'); setTimeout(() => { r.remove(); paint(); }, 220); return; }
      g.name = v; name.textContent = v; input.replaceWith(name); paint();
    };
    input.onkeydown = (ev) => { if (ev.key === 'Enter') done(true); if (ev.key === 'Escape') done(false); };
    input.onblur = () => done(true);
    input.onclick = (ev) => ev.stopPropagation();
  };

  // Header summaries (E2): Groups names the showing group; Sessions counts live agents and, in amber, those waiting.
  function summary() {
    const [gs, ss] = panes.map((p) => p.querySelector('.sum'));
    const ag = SB.agents || D.agents, live = ag.filter((a) => a.state !== 'closed').length, wait = ag.filter((a) => a.state === 'wait').length;
    gs.innerHTML = `<span class="foldonly">${GROUPS[showing] ? GROUPS[showing].name : ''}</span>`;
    ss.innerHTML = `<span class="foldonly">${live} live</span>` + (wait ? `<span class="waiting">${wait} waiting</span>` : '');
    panes[0].querySelector('.name').dataset.count = GROUPS.length;
    panes[1].querySelector('.name').dataset.count = live;
  }
  SB.summary = summary;

  // ---- The switcher --------------------------------------------------------------------------------------------------------
  const store = (k, v) => { try { if (v === undefined) return localStorage.getItem('sidebar3-' + k); localStorage.setItem('sidebar3-' + k, v); } catch { return null; } };
  const box = document.createElement('div');
  box.className = 'opts';
  box.dataset.switch = '';
  box.innerHTML = `<h3>SIDEBAR · ROUND 8</h3><button class="min" title="Fold">_</button>
    <div class="q" data-question>Round 6 works only on the activity chart: three designs on real data. Hover the chart for any moment; hover an agent to light only its part. Your layout stays.</div>
    ${Object.entries(DIMS).map(([k, [label, opts, pick]]) => `<div class="set" data-key="${k}"><span>${label}</span><div class="bs">${Object.entries(opts).map(([v, [n]]) =>
      `<button data-v="${v}" class="${v === pick ? 'pick' : ''}"${v === pick ? ' data-default' : ''} title="${n}">${n}</button>`).join('')}</div></div>`).join('')}
    <div class="why" data-why></div>
    <div class="why" data-reason>My picks: ${Object.values(DIMS).map(([, o, p]) => `<b>${o[p][0]}</b>`).join(', ')}. ${PICK_WHY}</div>`;
  document.body.appendChild(box);
  box.querySelector('.min').onclick = () => box.classList.toggle('small');
  const why = box.querySelector('[data-why]');
  const say = (key, v) => { const [label, opts] = DIMS[key]; why.innerHTML = `<b>${label}: ${opts[v][0]}.</b> ${opts[v][1]}`; };
  function choose(key, v) {
    const [, opts, pick] = DIMS[key];
    if (!opts[v]) v = pick;
    SB.opts[key] = v;
    box.querySelectorAll(`.set[data-key="${key}"] button`).forEach((b) => b.classList.toggle('on', b.dataset.v === v));
    if (key === 'E' || key === 'S') Object.keys(opts).forEach((k) => side.classList.toggle(key.toLowerCase() + '-' + k, k === v));
    store(key, v);
  }
  box.addEventListener('click', (e) => {
    const b = e.target.closest('.set button'); if (!b) return;
    const key = b.closest('.set').dataset.key;
    choose(key, b.dataset.v); say(key, b.dataset.v);
    if ('TRCWHN'.includes(key) || key === 'Q') document.dispatchEvent(new Event('sb-opts'));
    if (key === 'P' && SB.hourPop) SB.hourPop.close();
  });
  box.addEventListener('mouseover', (e) => { const b = e.target.closest('.set button'); if (b) say(b.closest('.set').dataset.key, b.dataset.v); });
  const q = new URLSearchParams(location.search);
  for (const k of Object.keys(DIMS)) choose(k, q.get(k) || store(k) || DIMS[k][2]);
  why.textContent = 'Hover a button to read what it is.';
  document.dispatchEvent(new Event('sb-opts'));
  paint();

  // ?open=groups (for previews) opens Groups at once, without the fold animation.
  const still = document.createElement('style');
  still.textContent = '.sidebar *, .sidebar { transition: none !important; }';
  if (q.get('open') === 'groups' && gPane.classList.contains('closed')) { document.head.appendChild(still); head.click(); }
  requestAnimationFrame(() => requestAnimationFrame(() => still.remove()));
})();

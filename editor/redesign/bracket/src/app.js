// Agent Editor in Bracket: the window from the chosen screenshot, every element live.
window.__errs = [];
addEventListener('error', e => window.__errs.push(e.message));
(function () {
  const B = window.Bracket, $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const M = window.MODEL; // normalized data (see model.js)
  const I = {
    sessions: 'M3 8.5h10M8 3v1.2M4.2 5.3a4.5 4.5 0 0 1 7.6 0M8 8.5v4.2a1.3 1.3 0 0 1-2.6 0',
    files: 'M2.5 4.5h4l1.2 1.5h5.8v6.5h-11z',
    roster: 'M8 3.2a1.6 1.6 0 1 0 0 .01M3.8 12.8a1.6 1.6 0 1 0 0 .01M12.2 12.8a1.6 1.6 0 1 0 0 .01M8 5v3M8 8l-3.2 3.4M8 8l3.2 3.4',
    gear: 'M8 5.8a2.2 2.2 0 1 0 0 4.4a2.2 2.2 0 0 0 0-4.4zM8 1.8v1.6M8 12.6v1.6M1.8 8h1.6M12.6 8h1.6M3.6 3.6l1.1 1.1M11.3 11.3l1.1 1.1M3.6 12.4l1.1-1.1M11.3 4.7l1.1-1.1',
    calendar: 'M2.5 4h11v9.5h-11zM2.5 6.8h11M5.5 2.5v2.6M10.5 2.5v2.6',
    agents: 'M5.5 6.5a2 2 0 1 0 0-.01M10.8 6.8a1.6 1.6 0 1 0 0-.01M2 13c.4-2.2 1.8-3.3 3.5-3.3s3.1 1.1 3.5 3.3M9.6 10c1.7-.4 3.4.4 3.9 3',
    speaker: 'M2.5 6h2.5l3.5-3v10l-3.5-3h-2.5zM11 5.5a3.5 3.5 0 0 1 0 5',
    mic: 'M8 2.2a1.9 1.9 0 0 0-1.9 1.9v3.6a1.9 1.9 0 0 0 3.8 0v-3.6A1.9 1.9 0 0 0 8 2.2zM4.3 7.6a3.7 3.7 0 0 0 7.4 0M8 11.4v2.4',
    more: 'M3.5 8h.01M8 8h.01M12.5 8h.01', search: 'M7 3a4 4 0 1 0 0 8a4 4 0 0 0 0-8zM10 10l3.5 3.5',
    play: 'M5 3.5l7 4.5-7 4.5z', stop: 'M4.5 4.5h7v7h-7z', copy: 'M5.5 5.5h7v7h-7zM3.5 10.5v-7h7', paste: 'M12.5 3.5v5h-8M7 6l-2.5 2.5L7 11',
    close: 'M4 4l8 8M12 4l-8 8', plus: 'M8 3.5v9M3.5 8h9', chev: 'M5 6.5l3 3 3-3', check: 'M3.5 8.5l3 3 6-6.5',
    left: 'M9.5 4l-4 4 4 4', right: 'M6.5 4l4 4-4 4', voice: 'M2.5 6h2.5l3.5-3v10l-3.5-3h-2.5zM11 5.5a3.5 3.5 0 0 1 0 5',
  };
  const ic = (k, c = 'ico') => `<svg class="${c}" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"><path d="${I[k]}"/></svg>`;
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const fmtTok = n => n == null ? '–' : n >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : n >= 1e3 ? Math.round(n / 1e3) + 'k' : String(Math.round(n));
  const fmtMin = m => m == null ? '–' : m >= 60 ? Math.floor(m / 60) + 'h ' + Math.round(m % 60) + 'm' : Math.round(m) + 'm';
  const pct = c => c == null ? '–' : Math.round(c * 100) + '%';

  function sprite(s, pw = 3, ph = 6) {
    const px = s.px; const c = document.createElement('canvas');
    if (!px || !px.length) { c.width = 1; c.height = 1; c.style.cssText = `width:18px;height:18px;background:${s.color || '#5c6a71'}`; return c; }
    c.width = px[0].length; c.height = px.length; c.style.width = c.width * pw + 'px'; c.style.height = c.height * ph + 'px'; c.style.imageRendering = 'pixelated';
    const g = c.getContext('2d'); px.forEach((r, y) => r.forEach((v, x) => { if (v) { g.fillStyle = v; g.fillRect(x, y, 1, 1); } }));
    return c;
  }
  const mountSprites = (root, pw, ph) => $$('[data-sp]', root).forEach(el => { el.innerHTML = ''; el.appendChild(sprite(M.sessions[+el.dataset.sp] || M.agents[el.dataset.sp] || {}, pw || +el.dataset.pw || 3, ph || +el.dataset.ph || 6)); });

  /* ------------------------------------------------------------ markup */
  const win = $('#win');
  win.innerHTML = `
  <div class="app">
    <nav class="act">
      <button class="ab on" data-tip="Agent Sessions">${ic('sessions')}<i class="bar"></i></button>
      <button class="ab" data-tip="Agent Files">${ic('files')}<i class="bar"></i></button>
      <button class="ab" data-tip="Agent tabs layout">${ic('roster')}<i class="bar"></i></button>
      <span class="sp"></span>
      <button class="ab" id="gearMenu" data-tip="Manage">${ic('gear')}<i class="bar"></i></button>
    </nav>
    <aside class="side" id="side">
      <header class="side-h"><span class="lbl">Agent Sessions</span><button class="ib" id="moreBtn" data-tip="More actions">${ic('more')}</button></header>
      <section class="sec" id="secGroups">
        <h3 class="sec-h"><span class="chev">${ic('chev', 'ico xs')}</span><span class="lbl">Groups</span></h3>
        <div class="ticks"></div>
        <div class="sec-body"><div><ul class="groups" id="groups"></ul></div></div>
      </section>
      <section class="sec sessions" id="secSessions">
        <h3 class="sec-h"><span class="chev">${ic('chev', 'ico xs')}</span><span class="lbl">Sessions</span>
          <span class="tools">
            <button class="ib" id="calBtn" data-tip="Pick a day">${ic('calendar')}</button>
            <button class="ib" data-open="agents" data-tip="Agents: open / close">${ic('agents')}</button>
            <button class="ib" data-open="voices" data-tip="Voice Library: open / close">${ic('speaker')}</button>
            <button class="ib" data-open="dict" data-tip="Dictations: open / close">${ic('mic')}</button>
          </span></h3>
        <div class="ticks"></div>
        <div class="sec-body"><div>
          <div class="stats" id="stats">
            <div class="stat"><b data-k="sessions">0</b><small>Sessions</small></div>
            <div class="stat"><b data-k="worked">0m</b><small>Worked</small></div>
            <div class="stat"><b data-k="tokens">0</b><small>Tokens</small></div>
          </div>
          <div class="day-pick" id="dayPick"><span id="dayLbl"></span><button id="dayBack">Back to today</button></div>
          <ul class="rows" id="rows"></ul>
        </div></div>
      </section>
      <footer class="side-f"><span><i class="sq live"></i><b id="fOpen">0</b>&nbsp;open</span><span><b id="fClosed">0</b>&nbsp;closed</span><span class="sfx" id="sfx" data-tip="Interface sounds (off by default)">SFX off</span></footer>
    </aside>
    <main class="ed" id="ed">
      <nav class="tabs" id="tabs">
        <button class="tab on" data-tab="dict">${ic('mic', 'ico xs')}<span>Dictations</span><i class="x" data-tip="Close">${ic('close', 'ico xs')}</i></button>
        <button class="tab" data-tab="voices">${ic('speaker', 'ico xs')}<span>Voice Library</span><i class="x">${ic('close', 'ico xs')}</i></button>
        <button class="tab" data-tab="agents">${ic('agents', 'ico xs')}<span>Agents</span><i class="x">${ic('close', 'ico xs')}</i></button>
        <span class="ind" id="tabInd"></span>
        <span class="coords" id="clock"></span>
      </nav>
      <div class="pages" id="pages"></div>
      <footer class="status"><span class="ok"><i class="sq live"></i><span id="stMic"></span></span><span class="sep"></span><span id="stShort"></span><span class="r"><span id="stCount"></span><span class="sep"></span><span>${esc(M.taken || '')}</span></span></footer>
      <div class="toasts" id="toasts"></div>
    </main>
  </div>`;
  const side = $('#side'), ed = $('#ed'), pages = $('#pages');
  B.frame($('#stats'));
  B.tips(win); B.wire(win);

  /* ------------------------------------------------------------ side: groups */
  function renderGroups() {
    $('#groups').innerHTML = M.groups.map((g, i) => `<li class="group ${g.showing ? 'showing' : ''}" data-i="${i}" data-tip="${g.showing ? esc(g.name) + ' (showing)' : 'Switch to ' + esc(g.name)}"><i class="dia"></i><span>${esc(g.name)}</span><span class="n">${g.count}</span></li>`).join('');
  }
  renderGroups();
  $('#groups').addEventListener('click', e => {
    const li = e.target.closest('.group'); if (!li || li.classList.contains('showing')) return;
    M.groups.forEach((g, i) => g.showing = i === +li.dataset.i); renderGroups();
    const now = $(`#groups .group[data-i="${li.dataset.i}"]`); now.classList.add('switching');
    B.sound('confirm'); B.toast($('#toasts'), 'Group', `Switched to ${esc(M.groups[+li.dataset.i].name)} · ${M.groups[+li.dataset.i].count} tabs`, 2600);
  });
  $$('.sec-h').forEach(h => h.addEventListener('click', e => { if (e.target.closest('.tools')) return; h.parentElement.classList.toggle('shut'); B.sound('tick'); }));

  /* ------------------------------------------------------------ side: sessions */
  let cursor;
  function renderSessions(animate) {
    const rows = $('#rows');
    rows.innerHTML = M.sessions.map((s, i) => `<li class="row ${s.open ? 'open' : 'closed'}" data-i="${i}" style="--agent:${s.color};--i:${i}">
      <div class="pic"><span data-sp="${i}"></span>${s.open ? '<i class="sq live"></i>' : ''}</div>
      <div class="body">
        <div class="l1">${s.speaking ? `<span class="wave" data-tip="${esc(s.name)} is speaking · click to pause every voice">${'<i></i>'.repeat(7)}</span>` : `<span class="name">${esc(s.name)}</span>`}
          <span class="ver">${esc(s.ver || '')}</span>${s.main ? '<span class="crown" data-tip="Main session · project">♛</span>' : ''}
          ${s.voice != null && s.voice < 1 ? `<span class="vol">${ic('voice', 'ico xs')} ${Math.round(s.voice * 100)}%</span>` : ''}
          <span class="proj">${esc(s.project || '')}</span></div>
        <div class="l2"><span class="pips">${(s.compactions || []).map(c => `<i class="pip" data-tip="Compacted${c.at ? ' · ' + esc(c.at) : ''}${c.from ? ' · from ' + esc(c.from) : ''}"></i>`).join('')}</span>
          <span class="meter" data-ctx="${s.ctx ?? ''}"></span><span class="pct" data-tip="${s.ctx == null ? 'no reply yet' : 'Context · ' + pct(s.ctx)}">${pct(s.ctx)}</span></div>
      </div></li>`).join('') || '<li class="empty">No named sessions this day</li>';
    mountSprites(rows);
    $$('.meter', rows).forEach(m => B.meter(m, m.dataset.ctx === '' ? null : +m.dataset.ctx, 10, animate));
    if (animate) $$('.row', rows).forEach(r => { r.style.animation = `cas 200ms var(--ease) backwards ${80 + +r.dataset.i * 35}ms`; });
    cursor = B.cursor(rows, '.row'); cursor.move(null);
    const open = M.sessions.filter(s => s.open).length;
    $('#fOpen').textContent = open; $('#fClosed').textContent = M.sessions.length - open;
  }
  function renderStats(from) {
    const st = M.stats, el = k => $(`#stats [data-k="${k}"]`);
    if (from) { B.roll(el('sessions'), String(st.sessions)); B.roll(el('worked'), fmtMin(st.worked)); B.roll(el('tokens'), fmtTok(st.tokens)); return; }
    B.count(el('sessions'), st.sessions, v => Math.round(v), 520);
    B.count(el('worked'), st.worked, fmtMin, 620);
    B.count(el('tokens'), st.tokens, fmtTok, 720);
  }
  $('#rows').addEventListener('click', e => {
    const w = e.target.closest('.wave'); if (w) { w.classList.toggle('paused'); B.sound('tick'); return; }
    const r = e.target.closest('.row'); if (!r) return;
    $$('#rows .row').forEach(x => x.classList.toggle('sel', x === r)); cursor.move(r);
    B.sound('tab'); B.toast($('#toasts'), 'Go to tab', `${esc(M.sessions[+r.dataset.i].name)} · its terminal tab is in front`, 2200);
  });

  /* hover card */
  let hcT, hc;
  $('#rows').addEventListener('pointerover', e => {
    const r = e.target.closest('.row'); if (!r || (hc && hc.dataset.i === r.dataset.i)) return;
    clearTimeout(hcT); hcT = setTimeout(() => showCard(r), 420);
  });
  $('#rows').addEventListener('pointerleave', () => { clearTimeout(hcT); if (hc) { hc.remove(); hc = null; } });
  function showCard(r) {
    if (hc) hc.remove();
    const s = M.sessions[+r.dataset.i];
    hc = document.createElement('div'); hc.className = 'hcard'; hc.dataset.i = r.dataset.i; hc.style.setProperty('--agent', s.color);
    hc.innerHTML = `<div class="hh"><span data-sp="${r.dataset.i}" data-pw="2" data-ph="4"></span><b style="color:${s.color}">${esc(s.name)}</b>${s.main ? '<span class="crown" style="color:var(--warn)">♛</span>' : ''}<span class="lbl" style="letter-spacing:.04em;font-family:var(--mono);text-transform:none">${esc(s.ver || '')}</span><span class="n">${s.chats ?? 1} chat${(s.chats ?? 1) === 1 ? '' : 's'}</span></div>
      ${s.doing ? `<p style="color:var(--ink2);margin:0 0 10px;line-height:1.5">${esc(s.doing)}</p>` : ''}
      <dl><dt>Project</dt><dd>${esc(s.project || '–')}</dd><dt>Model</dt><dd>${esc(s.model || '–')}</dd>
      <dt>Time worked</dt><dd class="num">${fmtMin(s.worked)}</dd><dt>Tokens written</dt><dd class="num">${fmtTok(s.tokens)}</dd>
      <dt>Memory used</dt><dd class="num">${s.ctx == null ? '–' : pct(s.ctx) + (s.ctxOf ? ' of ' + fmtTok(s.ctxOf) : '')}</dd><dt>Files written</dt><dd class="num">${s.files ?? '–'}</dd></dl>
      ${s.audit ? `<div class="audit"><span>Task done<b>${pct(s.audit.done)}</b></span><span>Cleaned up<b>${pct(s.audit.clean)}</b></span></div>` : ''}`;
    B.frame(hc, 'lock'); mountSprites(hc);
    win.appendChild(hc);
    const rr = r.getBoundingClientRect(), wr = win.getBoundingClientRect();
    hc.style.left = (rr.right - wr.left + 14) + 'px';
    hc.style.top = Math.min(wr.height - hc.offsetHeight - 12, rr.top - wr.top - 6) + 'px';
    B.replay(hc, 'in');
  }

  /* calendar */
  const cal = document.createElement('div'); cal.className = 'pop cal'; cal.hidden = true; B.frame(cal, 'dim');
  let calMonth = new Date(M.today + 'T12:00:00'); let pickedDay = null;
  function renderCal() {
    const y = calMonth.getFullYear(), m = calMonth.getMonth(), first = new Date(y, m, 1), start = (first.getDay() + 6) % 7, days = new Date(y, m + 1, 0).getDate();
    const has = new Set(M.days || []), today = M.today, cells = [];
    for (let k = 0; k < 42; k++) {
      const d = new Date(y, m, 1 - start + k), iso = d.toISOString().slice(0, 10).replace(/T.*/, '');
      const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
      cells.push(`<button class="d ${d.getMonth() !== m ? 'out' : ''} ${key === today ? 'today' : ''} ${key > today ? 'future' : ''} ${has.has(key) ? 'has' : ''} ${key === (pickedDay || today) ? 'sel bk lock' : ''}" data-day="${key}">${d.getDate()}</button>`);
    }
    cal.innerHTML = `<div class="cm"><button class="ib" data-m="-1" data-tip="Previous month">${ic('left', 'ico xs')}</button><b>${calMonth.toLocaleString('en', { month: 'long', year: 'numeric' })}</b><button class="ib" data-m="1" data-tip="Next month">${ic('right', 'ico xs')}</button></div>
      <div class="grid">${['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su'].map(w => `<span class="wd">${w}</span>`).join('')}${cells.join('')}</div>`;
    $$('.d.sel', cal).forEach(d => B.frame(d, 'lock'));
    B.frame(cal, 'dim');
  }
  cal.addEventListener('click', e => {
    const mv = e.target.closest('[data-m]'); if (mv) { calMonth.setMonth(calMonth.getMonth() + +mv.dataset.m); renderCal(); B.sound('tick'); e.stopPropagation(); return; }
    const d = e.target.closest('.d'); if (!d) return;
    pickDay(d.dataset.day === M.today ? null : d.dataset.day); B.closePop();
  });
  function pickDay(day) {
    pickedDay = day; B.sound('confirm');
    const prev = { ...M.stats };
    // A past day shows who worked that day (from the calendar), closed; its totals come from the day's file.
    if (day) {
      M._today ||= { sessions: M.sessions, stats: M.stats };
      const ds = (M.dayStats || {})[day] || {};
      const min = s => { const h = /(\d+)h/.exec(s || ''), m = /(\d+)m/.exec(s || ''); return (h ? +h[1] * 60 : 0) + (m ? +m[1] : 0); };
      const tok = s => { const v = parseFloat(s || '0'); return /M/.test(s || '') ? v * 1e6 : /k/.test(s || '') ? v * 1e3 : v; };
      M.sessions = (M.byDay || {})[day] || [];
      M.stats = { sessions: ds.sessions ?? M.sessions.length, worked: min(ds.worked), tokens: tok(ds.tokens) };
    }
    else if (M._today) { M.sessions = M._today.sessions; M.stats = M._today.stats; }
    $('#dayPick').classList.toggle('show', !!day);
    if (day) B.decode($('#dayLbl'), new Date(day + 'T12:00:00').toLocaleDateString('en', { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' }), 300);
    renderSessions(true); renderStats(prev);
  }
  $('#dayBack').onclick = () => pickDay(null);
  $('#calBtn').onclick = e => { renderCal(); B.popover($('#calBtn'), cal, { align: 'right' }); };

  /* more menu */
  const menu = (items) => { const p = document.createElement('div'); p.className = 'pop'; p.hidden = true; p.innerHTML = items.map(it => it === '-' ? '<div class="msep"></div>' : `<button class="mi" data-act="${it[0]}"><span class="tick">${it[3] ? ic('check', 'ico xs') : ''}</span>${it[1]}${it[2] ? `<span class="k">${it[2]}</span>` : ''}</button>`).join(''); B.frame(p, 'dim'); return p; };
  let showClosed = true;
  const more = menu([['refresh', 'Refresh', 'F5'], ['collapse', 'Collapse all', ''], ['closed', 'Show closed sessions', '', true], '-', ['files', 'Open Agent Files', 'Ctrl+Shift+F']]);
  $('#moreBtn').onclick = () => B.popover($('#moreBtn'), more, { align: 'right', onPick: it => {
    const a = it.dataset.act;
    if (a === 'refresh') { renderSessions(true); renderStats(); }
    if (a === 'collapse') $$('.sec').forEach(s => s.classList.add('shut'));
    if (a === 'closed') { showClosed = !showClosed; it.querySelector('.tick').innerHTML = showClosed ? ic('check', 'ico xs') : ''; $$('#rows .row.closed').forEach(r => r.style.display = showClosed ? '' : 'none'); }
  } });
  const gear = menu([['profiles', 'Profiles', ''], ['settings', 'Settings', 'Ctrl+,'], ['ext', 'Extensions', 'Ctrl+Shift+X'], ['keys', 'Keyboard Shortcuts', 'Ctrl+K Ctrl+S'], '-', ['themes', 'Themes', '›'], ['voices', 'Voice Library', '']]);
  $('#gearMenu').onclick = () => { B.popover($('#gearMenu'), gear, { onPick: it => { if (it.dataset.act === 'voices') openTab('voices'); } }); gear.style.top = 'auto'; gear.style.bottom = '12px'; gear.style.left = '52px'; };
  $$('.act .ab').slice(0, 3).forEach(b => b.addEventListener('click', () => { $$('.act .ab').slice(0, 3).forEach(x => x.classList.toggle('on', x === b)); }));

  /* ------------------------------------------------------------ pages */
  const D = M.dictation;
  pages.innerHTML = `
  <section class="page" data-page="dict">
    <header class="ph"><div class="ph-l"><span class="lbl mint">Today's dictations</span><h1 class="h1" data-title="Dictations">Dictations</h1></div>
      <div class="ph-r"><button class="chip" id="micChip" data-tip="Microphone · click to change"><i class="sq ${D.micOk === false ? 'err' : 'live'}"></i><span id="micName">${esc(D.micShort)}</span></button>
        <label class="field" style="width:220px">${ic('search', 'ico xs')}<input id="q" placeholder="Search" spellcheck="false"><span class="count" id="qn"></span></label>
        <button class="ib" id="gear" data-tip="Dictation settings">${ic('gear')}</button></div></header>
    <div class="ticks major"></div>
    <div id="dlist"></div>
  </section>
  <section class="page" data-page="voices" hidden>
    <header class="ph"><div class="ph-l"><span class="lbl mint">${M.voices.length} voices</span><h1 class="h1" data-title="Voice Library">Voice Library</h1></div>
      <div class="ph-r"><button class="btn" id="findVoices">${ic('plus', 'ico xs')}Find voices</button></div></header>
    <div class="ticks major"></div>
    <div class="vgrid" id="vgrid"></div>
  </section>
  <section class="page" data-page="agents" hidden>
    <header class="ph"><div class="ph-l"><span class="lbl mint">${M.roster.reduce((n, c) => n + c.agents.length, 0)} pinned</span><h1 class="h1" data-title="Agents">Agents</h1></div>
      <div class="ph-r"><div class="seg" id="seg"><button class="on" data-v="grid">Grid</button><button data-v="space">Space</button><span class="ind"></span></div></div></header>
    <div class="ticks major"></div>
    <div id="roster"></div>
  </section>`;

  /* dictations */
  function renderDict(q = '') {
    const ql = q.trim().toLowerCase(); let hits = 0;
    const mk = t => { const s = esc(t); if (!ql) return s; return s.replace(new RegExp(ql.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi'), m => `<mark>${m}</mark>`); };
    $('#dlist').innerHTML = D.days.map(d => {
      const items = d.items.filter(it => !ql || it.text.toLowerCase().includes(ql)); hits += items.length;
      if (!items.length) return '';
      return `<section class="day"><h2 class="day-h"><span class="lbl">${esc(d.day)}</span><span class="n">${items.length}</span></h2>
        <div class="card">${items.map(it => `<div class="drow" data-t="${esc(it.text)}"><span class="t">${esc(it.t)}</span><p class="tx">${mk(it.text)}</p><button class="more">Show all · ${it.text.split(/\s+/).length} words</button>
          <span class="acts">${it.audio ? `<button class="ib play" data-tip="Play">${ic('play')}</button>` : ''}<button class="ib copy" data-tip="Copy">${ic('copy')}</button><button class="ib paste" data-tip="Paste into the active terminal">${ic('paste')}</button></span>
          <span class="prog"><i></i></span></div>`).join('')}</div></section>`;
    }).join('') || `<div class="empty">${ql ? 'No dictation matches.' : 'No dictations yet. Press ' + esc(D.shortcut.join(' + ')) + ' to start one.'}</div>`;
    $$('#dlist .card').forEach(c => B.frame(c));
    $$('#dlist .drow').forEach(r => { if (r.dataset.t.length > 260) r.classList.add('long'); });
    $('#qn').textContent = ql ? hits : '';
    $('#stCount').textContent = `${D.days.reduce((n, d) => n + d.items.length, 0)} dictations`;
  }
  renderDict();
  $('#q').addEventListener('input', e => { renderDict(e.target.value); });
  $('#q').addEventListener('keydown', e => { if (e.key === 'Escape') { e.target.value = ''; renderDict(); } });
  let playing = null;
  $('#dlist').addEventListener('click', e => {
    const row = e.target.closest('.drow'); if (!row) return;
    if (e.target.closest('.tx, .more') && row.classList.contains('long')) { row.classList.toggle('open'); $('.more', row).textContent = row.classList.contains('open') ? 'Show less' : 'Show all · ' + row.dataset.t.split(/\s+/).length + ' words'; B.sound('tick'); return; }
    if (e.target.closest('.copy')) { B.toast($('#toasts'), 'Copied', esc(row.dataset.t.slice(0, 64)) + (row.dataset.t.length > 64 ? '…' : ''), 2200); }
    if (e.target.closest('.paste')) { B.toast($('#toasts'), 'Pasted', 'Into the active terminal', 2000); }
    const p = e.target.closest('.play'); if (!p) return;
    if (playing) { playing.row.classList.remove('playing'); playing.btn.innerHTML = ic('play'); cancelAnimationFrame(playing.raf); if (playing.row === row) { playing = null; return; } }
    row.classList.add('playing'); p.innerHTML = ic('stop'); const bar = $('.prog i', row), t0 = performance.now(), dur = 2400 + row.dataset.t.length * 40;
    playing = { row, btn: p };
    const step = now => { const k = Math.min(1, (now - t0) / dur); bar.style.width = k * 100 + '%'; if (k < 1) playing.raf = requestAnimationFrame(step); else { row.classList.remove('playing'); p.innerHTML = ic('play'); playing = null; } };
    playing.raf = requestAnimationFrame(step);
  });
  $('#micChip').onclick = () => openDialog('mic');
  $('#gear').onclick = () => openDialog();
  $('#stMic').textContent = D.micShort; $('#stShort').textContent = D.shortcut.join(' + ') + ' · dictate';

  /* voices */
  function renderVoices() {
    $('#vgrid').innerHTML = M.voices.map((v, i) => `<div class="vcard" data-i="${i}" data-tip="${v.usedBy && v.usedBy.length ? 'Used by ' + esc(v.usedBy.join(', ')) + '. ' : ''}Hold and slide for volume">
      <button class="vplay" data-tip="${v.sample === false ? 'No sample for this voice' : 'Play sample'}">${ic('play')}</button>
      <div class="vbody"><div class="vname">${esc(v.name)}${v.level < 1 ? `<span class="lvl">${Math.round(v.level * 100)}%</span>` : ''}</div>
        <div class="vtag">${esc(v.tag || '')}</div><div class="vtrack"><i style="width:${v.level * 100}%"></i><b style="left:${v.level * 100}%"></b></div>
        ${v.usedBy && v.usedBy.length ? `<div class="vused">${esc(v.usedBy.slice(0, 3).join(' · '))}${v.usedBy.length > 3 ? ' +' + (v.usedBy.length - 3) : ''}</div>` : ''}</div>
      <span class="meter"></span></div>`).join('');
    $$('#vgrid .vcard').forEach(c => B.frame(c, 'hide-c hover-c'));
  }
  renderVoices();
  let vPlay = null;
  $('#vgrid').addEventListener('click', e => {
    const b = e.target.closest('.vplay'); if (!b) return; const card = b.closest('.vcard');
    if (vPlay) { clearInterval(vPlay.t); vPlay.card.classList.remove('playing'); vPlay.b.innerHTML = ic('play'); if (vPlay.card === card) { vPlay = null; return; } }
    card.classList.add('playing'); b.innerHTML = ic('stop'); const m = $('.meter', card);
    vPlay = { card, b, t: setInterval(() => B.meter(m, .2 + Math.random() * .7, 24, false), 90) };
    setTimeout(() => { if (vPlay && vPlay.card === card) b.click(); }, 3200);
  });
  // hold and slide horizontally to set a voice's volume
  $('#vgrid').addEventListener('pointerdown', e => {
    const card = e.target.closest('.vcard'); if (!card || e.target.closest('.vplay')) return;
    const v = M.voices[+card.dataset.i], x0 = e.clientX, l0 = v.level; let moved = false;
    card.setPointerCapture(e.pointerId);
    const mv = ev => { const d = (ev.clientX - x0) / card.offsetWidth; if (!moved && Math.abs(ev.clientX - x0) > 4) { moved = true; card.classList.add('adjust'); B.replay(card, 'hot'); }
      if (!moved) return; const lv = Math.max(0, Math.min(1, l0 + d)); if (Math.round(lv * 20) !== Math.round(v.level * 20)) B.sound('tick'); v.level = lv;
      $('.vtrack i', card).style.width = lv * 100 + '%'; $('.vtrack b', card).style.left = lv * 100 + '%';
      const n = $('.vname', card); n.innerHTML = esc(v.name) + `<span class="lvl">${Math.round(lv * 100)}%</span>`; };
    const up = () => { card.removeEventListener('pointermove', mv); card.removeEventListener('pointerup', up); setTimeout(() => card.classList.remove('adjust', 'hot'), 500); };
    card.addEventListener('pointermove', mv); card.addEventListener('pointerup', up);
  });
  $('#findVoices').onclick = () => B.toast($('#toasts'), 'Find voices', 'Opens the voice search (Esc goes back)', 2400);

  /* agents */
  let view = 'grid';
  function renderRoster() {
    const r = $('#roster');
    if (view === 'grid') {
      r.innerHTML = `<div class="acols">${M.roster.map(c => `<section class="acol"><h2 class="acol-h"><span class="lbl mint">${esc(c.name)}</span><span class="lbl">${c.agents.length}</span></h2>
        <div class="acards">${c.agents.map(a => { const g = M.agents[a] || { name: a }; return `<div class="acard ${g.open ? 'open' : 'closed'}" data-tip="${esc(g.name)} ${esc(g.ver || '')}${g.open ? ' (open)' : ''} · click: go to its tab"><span data-sp="${esc(a)}" data-pw="4" data-ph="8"></span>${g.open ? '<i class="sq live"></i>' : ''}<b>${esc(g.name)}</b><small>${esc(g.ver || '')}</small></div>`; }).join('')}</div></section>`).join('')}</div>`;
      $$('.acol', r).forEach(c => B.frame(c, 'dim')); $$('.acard', r).forEach(c => B.frame(c, 'hide-c hover-c'));
    } else {
      // Treemap: projects split the space by size, agents split their project. Binary split along the longer side.
      const split = (items, x, y, w, h, out) => {
        if (!items.length) return; if (items.length === 1) { out.push({ ...items[0], x, y, w, h }); return; }
        const tot = items.reduce((n, i) => n + i.v, 0); let k = 0, acc = 0; while (k < items.length - 1 && acc + items[k].v < tot / 2) acc += items[k++].v;
        if (k === 0) acc = items[k++].v; const f = acc / tot, A = items.slice(0, k), Bs = items.slice(k);
        if (w >= h) { split(A, x, y, w * f, h, out); split(Bs, x + w * f, y, w * (1 - f), h, out); } else { split(A, x, y, w, h * f, out); split(Bs, x, y + h * f, w, h * (1 - f), out); }
      };
      const W = r.clientWidth || 900, H = 560, G = 3, HEAD = 18;
      const projs = M.roster.map(c => { const ag = c.agents.map(a => ({ a, g: M.agents[a] || { name: a }, v: Math.max((M.agents[a] || {}).size || 0, 1) })).sort((x, y) => y.v - x.v); return { c, ag, v: ag.reduce((n, t) => n + t.v, 0) }; }).sort((x, y) => y.v - x.v);
      const floor = projs.reduce((n, p) => n + p.v, 0) * .012; projs.forEach(p => p.v = Math.max(p.v, floor));
      const blocks = []; split(projs, 0, 0, W, H, blocks);
      const fmtB = b => b >= 1e9 ? (b / 1e9).toFixed(1) + ' GB' : b >= 1e6 ? (b / 1e6).toFixed(1) + ' MB' : Math.round(b / 1e3) + ' KB';
      r.innerHTML = `<div class="space">${blocks.map(b => {
        const tiles = []; const inner = { w: b.w - G, h: b.h - G - HEAD }; const af = b.ag.reduce((n, t) => n + t.v, 0) * .02; b.ag.forEach(t => t.v = Math.max(t.v, af));
        if (inner.h > 8 && inner.w > 8) split(b.ag, 0, 0, inner.w, inner.h, tiles);
        return `<section class="blk" style="left:${b.x}px;top:${b.y}px;width:${b.w - G}px;height:${b.h - G}px"><h3 class="blk-h">${esc(b.c.name)}${b.w > 120 ? ' · ' + fmtB(b.ag.reduce((n, t) => n + ((M.agents[t.a] || {}).size || 0), 0)) : ''}</h3>
          ${tiles.map(t => { const big = t.w > 90 && t.h > 70, mid = t.w > 44 && t.h > 22; return `<div class="tile ${t.g.open ? 'open' : ''}" style="--agent:${t.g.color || '#6E86A0'};left:${t.x}px;top:${t.y + HEAD}px;width:${t.w - G}px;height:${t.h - G}px" data-tip="${esc(t.g.name)} ${esc(t.g.ver || '')} · ${esc(t.g.sizeLabel || '')}">${big ? `<span data-sp="${esc(t.a)}" data-pw="${t.w > 200 && t.h > 140 ? 5 : 3}" data-ph="${t.w > 200 && t.h > 140 ? 10 : 6}"></span>` : ''}${mid ? `<b style="font-size:${big ? 13 : 10.5}px">${esc(t.g.name)}</b>` : ''}${big ? `<small>${esc(t.g.sizeLabel || '')}</small>` : ''}</div>`; }).join('')}</section>`; }).join('')}</div>`;
    }
    mountSprites(r);
    [...r.firstElementChild.children].forEach((c, i) => { c.style.animation = `cas 200ms var(--ease) backwards ${i * 30}ms`; });
  }
  renderRoster();
  const seg = $('#seg'), segInd = $('.ind', seg);
  seg.addEventListener('click', e => { const b = e.target.closest('button'); if (!b || b.classList.contains('on')) return; $$('button', seg).forEach(x => x.classList.toggle('on', x === b)); B.slide(segInd, b); view = b.dataset.v; B.sound('tab'); renderRoster(); });
  $('#roster').addEventListener('click', e => { const c = e.target.closest('.acard, .tile'); if (c) { B.sound('tab'); B.toast($('#toasts'), 'Go to tab', esc($('b', c).textContent) + ' · its terminal tab is in front', 2000); } });

  /* tabs */
  const tabInd = $('#tabInd');
  function openTab(name, quiet) {
    const t = $(`.tab[data-tab="${name}"]`); if (!t) return;
    $$('.tab').forEach(x => x.classList.toggle('on', x === t)); B.slide(tabInd, t);
    $$('.page', pages).forEach(p => { if (p.dataset.page === name) { p.hidden = false; p.classList.remove('off'); } else if (!p.hidden) p.classList.add('off'); });
    const p = $(`.page[data-page="${name}"]`);
    [...p.children].forEach((c, i) => c.style.setProperty('--i', i)); B.replay(p, 'enter');
    const h = $('[data-title]', p); B.decode(h, h.dataset.title, 250);
    $$('.ticks', p).forEach(tk => B.replay(tk, 'draw'));
    $$('.sec-h .ib[data-open]').forEach(b => b.classList.toggle('on', b.dataset.open === name));
    if (name === 'agents') requestAnimationFrame(() => B.slide(segInd, $('button.on', seg)));
    if (!quiet) B.sound('tab');
  }
  $('#tabs').addEventListener('click', e => { const x = e.target.closest('.x'); const t = e.target.closest('.tab'); if (!t) return; if (x) { B.toast($('#toasts'), 'Tab', 'Closing a page tab is disabled in this mockup', 1800); return; } openTab(t.dataset.tab); });
  $$('.sec-h .ib[data-open]').forEach(b => b.addEventListener('click', () => openTab(b.dataset.open)));
  document.addEventListener('keydown', e => { if (e.ctrlKey && e.key === 'Tab') { const t = $$('.tab'), k = t.findIndex(x => x.classList.contains('on')); openTab(t[(k + (e.shiftKey ? -1 : 1) + t.length) % t.length].dataset.tab); e.preventDefault(); } });

  /* ------------------------------------------------------------ settings dialog */
  const scrim = document.createElement('div'); scrim.className = 'scrim'; scrim.hidden = true;
  scrim.innerHTML = `<div class="dlg" role="dialog" aria-label="Dictation settings"><i class="seam"></i>
    <header class="dh"><div><span class="lbl mint">Settings</span><h2 class="h2" data-decode="Dictation">Dictation</h2></div><button class="ib" data-close data-tip="Close (Esc)">${ic('close')}</button></header>
    <div class="ticks"></div>
    <div class="rows-d stag">
      <div class="srow" id="rShort"><div class="sl"><span class="lbl">Shortcut</span><span class="sv" id="shortV"></span></div><button class="btn ghost" id="chShort">Change</button></div>
      <div class="srow" id="rMic"><div class="sl"><span class="lbl">Microphone</span><span class="sv" id="micV"></span></div><button class="btn ghost" data-opts="mic">Change</button></div>
      <div class="srow" id="rLang"><div class="sl"><span class="lbl">Language</span><span class="sv" id="langV"></span></div><button class="btn ghost" data-opts="lang">Change</button></div>
    </div>
    <footer class="df stag"><span class="lbl mint" style="display:inline-flex;gap:7px;align-items:center"><i class="sq live"></i><span id="micState">Microphone ready</span></span><button class="btn primary" data-close><span class="sheen"></span>Done</button></footer>
  </div>`;
  ed.appendChild(scrim); B.frame($('.dlg', scrim));
  const kb = keys => keys.map(k => `<kbd>${esc(k)}</kbd>`).join('<span class="hint">+</span>');
  function fillDialog() {
    $('#shortV').innerHTML = kb(D.shortcut) + '<span class="hint">starts and stops a dictation</span>';
    $('#micV').textContent = D.mic; $('#langV').textContent = D.language;
  }
  fillDialog();
  function openDialog(focus) { closeOpts(); fillDialog(); B.openDialog(scrim); if (focus === 'mic') setTimeout(() => showOpts('mic'), 300); }
  scrim.addEventListener('click', e => { if (e.target === scrim || e.target.closest('[data-close]')) { stopCapture(); B.closeDialog(scrim); } });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && !scrim.hidden && !capturing) { if ($('.opts', scrim)) closeOpts(); else B.closeDialog(scrim); } });

  // shortcut capture
  let capturing = false, held = [];
  const keyName = e => ({ ' ': 'Space', Shift: e.location === 2 ? 'Right Shift' : 'Shift', Control: e.location === 2 ? 'Right Ctrl' : 'Ctrl', Alt: e.location === 2 ? 'Right Alt' : 'Alt' }[e.key] || (e.key.length === 1 ? e.key.toUpperCase() : e.key));
  function stopCapture() { if (!capturing) return; capturing = false; $('#rShort').classList.remove('capture'); $('#chShort').textContent = 'Change'; document.removeEventListener('keydown', onCap, true); document.removeEventListener('keyup', onCapUp, true); fillDialog(); }
  function onCap(e) {
    e.preventDefault(); e.stopPropagation();
    if (e.key === 'Escape') { stopCapture(); B.sound('close'); return; }
    const k = keyName(e); if (!held.includes(k)) { held.push(k); $('#shortV').innerHTML = kb(held); $$('#shortV kbd').at(-1).classList.add('pop'); }
  }
  function onCapUp() {
    // A single typing key would fire while the user types: refuse it, blink the reason, keep listening.
    if (held.length === 1 && held[0].length === 1) {
      $('#shortV').innerHTML = `<kbd>${esc(held[0])}</kbd><span class="err">types text. Add a modifier such as Right Shift.</span>`;
      B.blink($('#shortV .err')); B.sound('close'); held = []; return;
    }
    if (held.length && !['Shift', 'Ctrl', 'Alt'].includes(held.at(-1))) { D.shortcut = held.slice(); stopCapture(); B.sound('confirm'); $('#stShort').textContent = D.shortcut.join(' + ') + ' · dictate'; B.toast($('#toasts'), 'Shortcut', D.shortcut.join(' + ') + ' now starts and stops a dictation', 2600); } }
  $('#chShort').onclick = () => {
    if (capturing) { stopCapture(); return; }
    closeOpts(); capturing = true; held = []; $('#rShort').classList.add('capture'); $('#chShort').textContent = 'Cancel';
    $('#shortV').innerHTML = '<span>Press the new shortcut.</span><span class="hint">Esc cancels.</span>';
    document.addEventListener('keydown', onCap, true); document.addEventListener('keyup', onCapUp, true);
  };
  // option lists (microphone, language) unfold inside the row
  function closeOpts() { const o = $('.opts', scrim); if (o) o.remove(); $$('[data-opts]', scrim).forEach(b => b.textContent = 'Change'); }
  function showOpts(kind) {
    const was = $('.opts', scrim); const same = was && was.dataset.kind === kind; closeOpts(); if (same) return;
    stopCapture();
    const row = kind === 'mic' ? $('#rMic') : $('#rLang'), list = kind === 'mic' ? D.mics : D.languages, cur = kind === 'mic' ? D.mic : D.language;
    const o = document.createElement('div'); o.className = 'opts cascade'; o.dataset.kind = kind;
    o.innerHTML = list.map((x, i) => `<button class="mi" data-v="${esc(x)}" style="--i:${i}"><span class="tick">${x === cur ? ic('check', 'ico xs') : ''}</span>${esc(x)}</button>`).join('') + (kind === 'mic' ? `<button class="mi find" style="--i:${list.length}">Find microphones</button>` : '');
    B.frame(o, 'dim'); row.appendChild(o); B.replay(o, 'open-anim'); $('button[data-opts]', row).textContent = 'Close'; B.sound('open');
    o.addEventListener('click', e => {
      const f = e.target.closest('.find');
      if (f) { f.classList.add('busy'); f.innerHTML = 'Looking<span class="scan"></span>'; setTimeout(() => { f.classList.remove('busy'); f.textContent = `Found ${D.mics.length} microphones`; B.sound('note'); }, 1400); return; }
      const it = e.target.closest('.mi'); if (!it) return;
      if (kind === 'mic') { D.mic = it.dataset.v; D.micShort = D.mic.replace(/^.*\((.*)\).*$/, '$1'); $('#micName').textContent = D.micShort; $('#stMic').textContent = D.micShort; B.decode($('#micState'), 'Microphone ready', 260); }
      else D.language = it.dataset.v;
      B.sound('confirm'); fillDialog(); closeOpts();
      B.decode(kind === 'mic' ? $('#micV') : $('#langV'), kind === 'mic' ? D.mic : D.language, 240);
    });
  }
  $$('[data-opts]', scrim).forEach(b => b.onclick = () => showOpts(b.dataset.opts));

  /* ------------------------------------------------------------ footer: sound, clock */
  $('#sfx').onclick = () => { B.setSound(!B.soundOn); $('#sfx').classList.toggle('on', B.soundOn); $('#sfx').textContent = B.soundOn ? 'SFX on' : 'SFX off'; B.sound('tick'); };
  const clock = () => { const d = new Date(); $('#clock').textContent = d.toTimeString().slice(0, 8) + ' · ' + M.today; };
  clock(); setInterval(clock, 1000);

  const idle = () => win.classList.toggle('paused', document.hidden || !document.hasFocus());
  addEventListener('blur', idle); addEventListener('focus', idle); document.addEventListener('visibilitychange', idle);

  /* ------------------------------------------------------------ boot */
  renderSessions(false);
  win.classList.remove('booting'); win.classList.add('boot');
  $$('.ticks', side).forEach(t => B.replay(t, 'draw'));
  B.replay($('#stats'), 'lock');
  renderSessions(true); renderStats();
  openTab(location.hash.slice(1) && ['dict', 'voices', 'agents'].includes(location.hash.slice(1)) ? location.hash.slice(1) : 'dict', true);
  if (location.hash === '#dialog') setTimeout(() => openDialog(), 400);
  if (location.hash === '#mic') setTimeout(() => openDialog('mic'), 400);
  requestAnimationFrame(() => B.slide(tabInd, $('.tab.on')));
  // Lay out the other pages once the window is idle, so the first switch to them costs no layout.
  setTimeout(() => $$('.page[hidden]', pages).forEach(p => { p.classList.add('off'); p.hidden = false; }), 1000);
})();

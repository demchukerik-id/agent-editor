// Builds the same screens for every direction from window.DATA. Each direction only styles
// these classes (and may add decoration through window.DECOR hooks).
(function () {
  const D = window.DATA;
  const I = {
    sessions: 'M3 8.5h10M8 3v1.2M4.2 5.3a4.5 4.5 0 0 1 7.6 0M8 8.5v4.2a1.3 1.3 0 0 1-2.6 0',
    files: 'M2.5 4.5h4l1.2 1.5h5.8v6.5h-11z',
    roster: 'M8 3.2a1.6 1.6 0 1 0 0 .01M3.8 12.8a1.6 1.6 0 1 0 0 .01M12.2 12.8a1.6 1.6 0 1 0 0 .01M8 5v3M8 8l-3.2 3.4M8 8l3.2 3.4',
    gear: 'M8 5.8a2.2 2.2 0 1 0 0 4.4a2.2 2.2 0 0 0 0-4.4zM8 1.8v1.6M8 12.6v1.6M1.8 8h1.6M12.6 8h1.6M3.6 3.6l1.1 1.1M11.3 11.3l1.1 1.1M3.6 12.4l1.1-1.1M11.3 4.7l1.1-1.1',
    calendar: 'M2.5 4h11v9.5h-11zM2.5 6.8h11M5.5 2.5v2.6M10.5 2.5v2.6',
    agents: 'M5.5 6.5a2 2 0 1 0 0-.01M10.8 6.8a1.6 1.6 0 1 0 0-.01M2 13c.4-2.2 1.8-3.3 3.5-3.3s3.1 1.1 3.5 3.3M9.6 10c1.7-.4 3.4.4 3.9 3',
    speaker: 'M2.5 6h2.5l3.5-3v10l-3.5-3h-2.5zM11 5.5a3.5 3.5 0 0 1 0 5',
    mic: 'M8 2.2a1.9 1.9 0 0 0-1.9 1.9v3.6a1.9 1.9 0 0 0 3.8 0v-3.6A1.9 1.9 0 0 0 8 2.2zM4.3 7.6a3.7 3.7 0 0 0 7.4 0M8 11.4v2.4',
    more: 'M3.5 8h.01M8 8h.01M12.5 8h.01',
    search: 'M7 3a4 4 0 1 0 0 8a4 4 0 0 0 0-8zM10 10l3.5 3.5',
    play: 'M5 3.5l7 4.5-7 4.5z',
    copy: 'M5.5 5.5h7v7h-7zM3.5 10.5v-7h7',
    paste: 'M12.5 3.5v5h-8M7 6l-2.5 2.5L7 11',
    close: 'M4 4l8 8M12 4l-8 8',
    plus: 'M8 3.5v9M3.5 8h9',
    chevron: 'M5 6.5l3 3 3-3',
    check: 'M3.5 8.5l3 3 6-6.5',
    voice: 'M2.5 6h2.5l3.5-3v10l-3.5-3h-2.5zM11 5.5a3.5 3.5 0 0 1 0 5',
  };
  const svg = (k, cls = 'ico') => `<svg class="${cls}" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"><path d="${I[k]}"/></svg>`;
  window.ICON = svg;
  const pct = c => c == null ? '–' : Math.round(c * 100) + '%';
  const lvl = c => c == null ? 'none' : c < 0.5 ? 'ok' : c < 0.8 ? 'warn' : 'high';
  const corners = '<i class="cn tl"></i><i class="cn tr"></i><i class="cn bl"></i><i class="cn br"></i>';
  window.CORNERS = corners;

  function sessionRow(s, i) {
    const pips = Array.from({ length: s.compactions || 0 }, () => '<i class="pip" title="Compacted"></i>').join('');
    const segs = Array.from({ length: 10 }, (_, k) => `<i class="${s.ctx != null && k < Math.round(s.ctx * 10) ? 'on' : ''}"></i>`).join('');
    return `<li class="row ${s.open ? 'open' : 'closed'} ${s.main ? 'main' : ''} ${s.speaking ? 'speaking' : ''} ${i === 0 ? 'selected' : ''}" style="--agent:${s.color}" data-i="${i}">
      <div class="pic"><span data-sprite="${s.name}"></span>${s.open ? '<i class="live"></i>' : ''}</div>
      <div class="body">
        <div class="l1">
          ${s.speaking ? '<span class="wave">' + '<i></i>'.repeat(7) + '</span>' : `<span class="name">${s.name}</span>`}
          <span class="ver">${s.ver}</span>
          ${s.main ? '<span class="crown" title="Main session · project">♛</span>' : ''}
          ${s.voice ? `<span class="vol">${svg('voice', 'ico xs')}${Math.round(s.voice * 100)}%</span>` : ''}
          <span class="proj">${s.project}</span>
        </div>
        <div class="l2 ${lvl(s.ctx)}">
          <span class="pips">${pips}</span>
          <span class="bar"><i style="width:${(s.ctx || 0) * 100}%"></i></span>
          <span class="segs">${segs}</span>
          <span class="pct">${pct(s.ctx)}</span>
        </div>
      </div>
    </li>`;
  }

  function side() {
    return `<aside class="side">
      <header class="side-head"><span class="title">Agent Sessions</span><button class="ib" title="More">${svg('more')}</button></header>
      <section class="sec groups">
        <h3 class="sec-h">${svg('chevron', 'ico xs chev')}<span>Groups</span></h3>
        <ul>${D.groups.map(g => `<li class="group ${g.showing ? 'showing' : ''}"><i class="gdot"></i><span class="gname">${g.name}</span><span class="gcount">${g.count}</span></li>`).join('')}</ul>
      </section>
      <section class="sec sessions">
        <h3 class="sec-h">${svg('chevron', 'ico xs chev')}<span>Sessions</span>
          <span class="tools">
            <button class="ib" title="Pick a Day">${svg('calendar')}</button>
            <button class="ib" title="Agents: Open / Close">${svg('agents')}</button>
            <button class="ib" title="Voice Library: Open / Close">${svg('speaker')}</button>
            <button class="ib on" title="Dictations: Open / Close">${svg('mic')}</button>
          </span></h3>
        <div class="stats">
          <div class="stat"><b>${D.stats.sessions}</b><small>Sessions</small></div>
          <div class="stat"><b>${D.stats.worked}</b><small>Worked</small></div>
          <div class="stat"><b>${D.stats.tokens}</b><small>Tokens</small></div>
        </div>
        <ul class="rows">${D.sessions.map(sessionRow).join('')}</ul>
      </section>
      <footer class="side-foot"><span><i class="okdot"></i>4 open</span><span>2 closed</span><span>ctx avg 50%</span></footer>
    </aside>`;
  }

  function dictPage() {
    return `<div class="page dict" data-page="dict">
      <header class="ph">
        <div class="ph-l"><span class="kicker">Today's dictations</span><h1 class="ph-title">Dictations</h1></div>
        <div class="ph-r">
          <span class="chip mic-chip"><i class="okdot"></i>RØDE NT-USB Mini</span>
          <label class="search">${svg('search')}<input placeholder="Search"></label>
          <button class="ib gear" data-open="dialog" title="Dictation settings">${svg('gear')}</button>
        </div>
      </header>
      ${D.dictations.map((d, di) => `<section class="day">
        <h2 class="day-h"><span>${d.day}</span><span class="day-n">${d.items.length}</span></h2>
        <div class="card list">${d.items.map((it, k) => `<div class="drow ${di === 0 && k === 0 ? 'hover' : ''}">
          <span class="time">${it.t}</span>
          <p class="text">${it.text}</p>
          <span class="acts">${it.audio ? `<button class="ib" title="Play">${svg('play')}</button>` : ''}<button class="ib" title="Copy">${svg('copy')}</button><button class="ib" title="Paste into the active terminal">${svg('paste')}</button></span>
        </div>`).join('')}</div>
      </section>`).join('')}
    </div>`;
  }

  function voicePage() {
    return `<div class="page voices" data-page="voices" hidden>
      <header class="ph">
        <div class="ph-l"><span class="kicker">${D.voices.length} voices</span><h1 class="ph-title">Voice Library</h1></div>
        <div class="ph-r"><button class="btn">${svg('plus')}<span>Find voices</span></button></div>
      </header>
      <div class="vgrid">${D.voices.map((v, i) => `<div class="card vcard ${i === 1 ? 'adjust' : ''}">
        <button class="play" title="Play sample">${svg('play')}</button>
        <div class="vbody"><div class="vname">${v.name}${v.level < 1 ? `<span class="vlvl">${Math.round(v.level * 100)}%</span>` : ''}</div>
        ${i === 1 ? `<div class="vtrack"><i style="width:${v.level * 100}%"></i><b style="left:${v.level * 100}%"></b></div>` : `<div class="vtag">${v.tag}</div>`}</div>
      </div>`).join('')}</div>
    </div>`;
  }

  function agentsPage() {
    const cols = [['agent-editor', [0, 3]], ['dictation', [2, 4]], ['redesign', [1, 5]]];
    return `<div class="page agents" data-page="agents" hidden>
      <header class="ph">
        <div class="ph-l"><span class="kicker">${D.sessions.length} pinned</span><h1 class="ph-title">Agents</h1></div>
        <div class="ph-r"><div class="seg"><button class="on">Grid</button><button>Space</button></div></div>
      </header>
      <div class="acols">${cols.map(([p, ids]) => `<section class="acol"><h2 class="acol-h"><span>${p}</span><span class="day-n">${ids.length}</span></h2>
        <div class="acards">${ids.map(i => { const s = D.sessions[i]; return `<div class="card acard ${s.open ? 'open' : 'closed'}" style="--agent:${s.color}"><span data-sprite="${s.name}" data-pw="4" data-ph="8"></span>${s.open ? '<i class="live"></i>' : ''}<b>${s.name}</b><small>${s.ver}</small></div>`; }).join('')}</div></section>`).join('')}</div>
    </div>`;
  }

  function dialog(id = '') {
    const st = D.settings;
    return `<div class="dialog" ${id}>
      ${corners}
      <header class="dh"><div><span class="kicker">Settings</span><h2 class="dt">Dictation</h2></div><button class="ib x" data-close title="Close (Esc)">${svg('close')}</button></header>
      <div class="drows">
        <div class="srow"><div class="sl"><span class="sk">Shortcut</span><span class="sv"><kbd>${st.shortcut[0]}</kbd><span class="plus">+</span><kbd>${st.shortcut[1]}</kbd><span class="hint">starts and stops a dictation</span></span></div><button class="btn ghost">Change</button></div>
        <div class="srow open"><div class="sl"><span class="sk">Microphone</span><span class="sv">${st.mic}</span></div><button class="btn ghost">Change</button>
          <ul class="opts"><li class="sel">${svg('check', 'ico xs')}Desktop Microphone (RØDE NT-USB Mini)</li><li>Headset Microphone (Jabra Evolve2)</li><li>Windows' default microphone</li><li class="find">Find microphones</li></ul></div>
        <div class="srow"><div class="sl"><span class="sk">Language</span><span class="sv">${st.language}</span></div><button class="btn ghost">Change</button></div>
      </div>
      <footer class="df"><span class="foot-note"><i class="okdot"></i>Microphone ready</span><button class="btn primary" data-close>Done</button></footer>
    </div>`;
  }

  function hoverCard() {
    const s = D.sessions[0];
    return `<div class="hcard" style="--agent:${s.color}">${corners}
      <div class="hc-h"><span data-sprite="${s.name}" data-pw="2" data-ph="4"></span><b>${s.name}</b><span class="crown">♛</span><span class="ver">${s.ver}</span><span class="hc-n">3 chats</span></div>
      <dl>
        <dt>Project</dt><dd>${s.project}</dd>
        <dt>Model</dt><dd>${s.model}</dd>
        <dt>Voice</dt><dd><span class="vtrack sm"><i style="width:80%"></i><b style="left:80%"></b></span></dd>
        <dt>Time worked</dt><dd class="num">${s.worked}</dd>
        <dt>Tokens written</dt><dd class="num">128k</dd>
        <dt>Memory used</dt><dd class="num">33% of 200k</dd>
        <dt>Files written</dt><dd class="num">14</dd>
      </dl>
      <div class="hc-audit"><span>Task done <b>92%</b></span><span>Cleaned up <b>80%</b></span></div>
    </div>`;
  }

  function parts() {
    return `<div class="parts">
      <div class="part"><span class="plabel">Buttons</span><div class="prow"><button class="btn primary">Done</button><button class="btn">Find voices</button><button class="btn ghost">Change</button><button class="btn ghost" disabled>Disabled</button></div></div>
      <div class="part"><span class="plabel">Keys and chips</span><div class="prow"><kbd>Right Shift</kbd><kbd>/</kbd><kbd>Esc</kbd><span class="chip"><i class="okdot"></i>Listening</span><span class="chip warn"><i class="okdot"></i>Mic not working</span></div></div>
      <div class="part"><span class="plabel">Switch and segments</span><div class="prow"><span class="switch on"><i></i></span><span class="switch"><i></i></span><div class="seg"><button class="on">Grid</button><button>Space</button></div></div></div>
      <div class="part"><span class="plabel">Context</span><div class="prow ctxs">${[0.22, 0.64, 0.9].map(c => `<div class="l2 ${lvl(c)}"><span class="bar"><i style="width:${c * 100}%"></i></span><span class="segs">${Array.from({ length: 10 }, (_, k) => `<i class="${k < Math.round(c * 10) ? 'on' : ''}"></i>`).join('')}</span><span class="pct">${pct(c)}</span></div>`).join('')}</div></div>
    </div>`;
  }

  window.renderMock = function (opts = {}) {
    const root = document.getElementById('mock');
    root.innerHTML = `
      <div class="board board-window"><div class="app">
        <nav class="activity">
          <button class="ab on" title="Agent Sessions">${svg('sessions')}</button>
          <button class="ab" title="Agent Files">${svg('files')}</button>
          <button class="ab" title="Agents">${svg('roster')}</button>
          <span class="ab-sp"></span>
          <button class="ab" title="Settings">${svg('gear')}</button>
        </nav>
        ${side()}
        <main class="editor">
          <nav class="tabs">
            <button class="tab on" data-tab="dict">${svg('mic', 'ico xs')}<span>Dictations</span><i class="tx">${svg('close', 'ico xs')}</i></button>
            <button class="tab" data-tab="voices">${svg('speaker', 'ico xs')}<span>Voice Library</span><i class="tx">${svg('close', 'ico xs')}</i></button>
            <button class="tab" data-tab="agents">${svg('agents', 'ico xs')}<span>Agents</span><i class="tx">${svg('close', 'ico xs')}</i></button>
            <span class="tabs-fill"></span>
          </nav>
          <div class="pages">${dictPage()}${voicePage()}${agentsPage()}</div>
          <div class="overlay" hidden>${dialog()}</div>
        </main>
      </div></div>
      <div class="board board-detail">
        <div class="stage"><div class="stage-bg"></div>${dialog()}</div>
        <div class="side-parts">${hoverCard()}${parts()}</div>
      </div>`;
    (window.DECOR || (() => {}))(root);
    mountSprites(root, 3, 6, opts.tint);
    // Page tabs switch pages; the gear opens the settings dialog over the page.
    root.querySelectorAll('.tab').forEach(t => t.onclick = () => {
      root.querySelectorAll('.tab').forEach(x => x.classList.toggle('on', x === t));
      root.querySelectorAll('.board-window .page').forEach(p => p.hidden = p.dataset.page !== t.dataset.tab);
    });
    const ov = root.querySelector('.overlay');
    root.querySelectorAll('[data-open="dialog"]').forEach(b => b.onclick = () => ov.hidden = false);
    ov.querySelectorAll('[data-close]').forEach(b => b.onclick = () => ov.hidden = true);
    ov.onclick = e => { if (e.target === ov) ov.hidden = true; };
    document.addEventListener('keydown', e => { if (e.key === 'Escape') ov.hidden = true; });
    root.querySelectorAll('.board-window .row').forEach(r => r.onclick = () => root.querySelectorAll('.board-window .row').forEach(x => x.classList.toggle('selected', x === r)));
    // #voices / #agents opens that tab, #dialog opens the settings (for screenshots and links).
    const h = location.hash.slice(1);
    if (h === 'dialog') ov.hidden = false;
    else if (h) root.querySelector(`.tab[data-tab="${h}"]`)?.click();
  };
})();

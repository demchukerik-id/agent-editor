// The hour window (Otter, the user 2026-11-30): click a cell in the activity chart and a small window opens over the
// editor with what happened in that stretch for that agent: what the user asked, what the agent told him it did (its
// spoken summary lines), and the files it edited. Real data from the transcripts (hours.py → data.js `log`). Shorter
// and simpler than the long hour reports, on purpose. Three designs (SB.opts.P):
//   P1 Summary   three short sections: you asked, done, files; the window's minutes and tokens in the footer
//   P2 Timeline  the stretch as a strip (writing in the agent's color, your messages and its summaries as marks),
//                then the same items in time order
//   P3 Chat      your requests and its answers as a conversation, files at the bottom
// ‹ › step to the previous or next stretch with something in it; Esc or × closes.
(function () {
  const SB = (window.SB = window.SB || { opts: {} });
  const esc = (s) => String(s || '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const hhmm = (m) => `${Math.floor(m / 60)}:${String(m % 60).padStart(2, '0')}`;
  const lift = (h, t) => 'rgb(' + [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)).map((v) => Math.round(v + (255 - v) * t)).join(',') + ')';
  const kTok = (n) => (n >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : n >= 1e3 ? Math.round(n / 1e3) + 'k' : String(n));
  const short = (t, n = 150) => (t.length > n ? t.slice(0, n).replace(/\s+\S*$/, '') + '…' : t);
  const BRK = (c, a) => ['0 0', '100% 0', '0 100%', '100% 100%'].flatMap((p) => [`linear-gradient(${c},${c}) ${p} / ${a}px 1px no-repeat`, `linear-gradient(${c},${c}) ${p} / 1px ${a}px no-repeat`]).join(',');

  const css = document.createElement('style');
  css.textContent = `
    .hw { position: fixed; z-index: 45; width: 360px; max-height: 72vh; display: flex; flex-direction: column; background: #1b2126; border: 1px solid #3a444b; color: #cdd5d9;
      font: 11.5px 'Segoe UI', system-ui, sans-serif; box-shadow: 0 16px 40px rgba(0,0,0,.55); opacity: 0; transform: scale(.97); transform-origin: var(--ox, 0) var(--oy, 0);
      transition: opacity 140ms ease-out, transform 200ms cubic-bezier(.16,1,.3,1); }
    .hw.on { opacity: 1; transform: none; }
    .hw .bar { flex: none; height: 26px; display: flex; align-items: center; gap: 7px; padding: 0 6px 0 9px; background: #232a2f; border-bottom: 1px solid #2f383e; user-select: none; }
    .hw .bar b { font-weight: 600; }
    .hw .bar .when { font: 10px Consolas, monospace; color: #9aa6ac; }
    .hw .bar .sp { flex: 1; }
    .hw .bar button { width: 20px; height: 18px; display: grid; place-items: center; background: none; border: 0; color: #9aa6ac; cursor: pointer; font: 13px Consolas, monospace; border-radius: 2px; }
    .hw .bar button:hover { color: #eef2f4; background: rgba(230,240,245,.08); }
    .hw .bar button:disabled { opacity: .3; cursor: default; background: none; }
    .hw canvas.m { image-rendering: pixelated; display: block; }
    .hw .in { overflow-y: auto; padding: 10px 12px 12px; scrollbar-width: thin; scrollbar-color: #3a444b transparent; }
    .hw .in > * { animation: hwIn 220ms cubic-bezier(.16,1,.3,1) backwards; }
    .hw .in > *:nth-child(2) { animation-delay: 40ms; } .hw .in > *:nth-child(3) { animation-delay: 80ms; } .hw .in > *:nth-child(4) { animation-delay: 120ms; }
    @keyframes hwIn { from { opacity: 0; transform: translateY(4px); } }
    .hw h5 { margin: 0 0 6px; font: 600 8.5px 'Segoe UI', system-ui, sans-serif; letter-spacing: .16em; color: #6b777e; display: flex; align-items: center; gap: 6px; }
    .hw h5::after { content: ''; flex: 1; height: 1px; background: rgba(230,240,245,.07); }
    .hw .empty { color: #6b777e; font: 10.5px Consolas, monospace; }
    .hw .t { font: 9.5px Consolas, monospace; color: #6b777e; }
    .hw .files { display: flex; flex-wrap: wrap; gap: 4px; }
    .hw .files span { font: 9.5px Consolas, monospace; padding: 1px 6px; background: rgba(230,240,245,.05); border: 1px solid rgba(230,240,245,.08); color: #b7c2c7; }
    .hw .foot { flex: none; display: flex; gap: 14px; padding: 6px 12px; border-top: 1px solid #2f383e; font: 9.5px Consolas, monospace; color: #7d8a90; }
    .hw .foot b { color: #cdd5d9; font-weight: 400; }
    .hw .more { color: #7cc8ea; cursor: pointer; }

    /* P1 Summary */
    .hw.p1 .in { display: grid; row-gap: 12px; }
    .hw.p1 .ask { position: relative; padding: 7px 9px; background: rgba(124,200,234,.05); line-height: 1.45; color: #e3e9ec; }
    .hw.p1 .ask::after { content: ''; position: absolute; inset: 0; pointer-events: none; background: ${BRK('rgba(124,200,234,.55)', 6)}; }
    .hw.p1 .ask + .ask { margin-top: 6px; }
    .hw.p1 .ask .t { display: block; margin-bottom: 2px; }
    .hw.p1 ul { margin: 0; padding: 0; list-style: none; display: grid; row-gap: 6px; }
    .hw.p1 li { display: grid; grid-template-columns: 12px 1fr; gap: 6px; line-height: 1.45; }
    .hw.p1 li::before { content: '✓'; color: #5fae7a; font: 600 10px Consolas, monospace; line-height: 16px; }

    /* P2 Timeline */
    .hw.p2 .strip { position: relative; height: 44px; margin: 2px 0 4px; }
    .hw.p2 .strip .base { position: absolute; left: 0; right: 0; top: 22px; height: 1px; background: rgba(230,240,245,.12); }
    .hw.p2 .strip .act { position: absolute; bottom: 22px; width: 4px; border-radius: 1px; }
    .hw.p2 .strip .mk { position: absolute; top: 25px; width: 9px; height: 9px; margin-left: -4px; cursor: default; }
    .hw.p2 .strip .mk.req { background: #7cc8ea; clip-path: polygon(50% 100%, 0 0, 100% 0); top: 26px; }
    .hw.p2 .strip .mk.done { border-radius: 50%; background: #5fae7a; top: 35px; width: 7px; height: 7px; margin-left: -3px; }
    .hw.p2 .ticks { display: flex; justify-content: space-between; font: 8.5px Consolas, monospace; color: #6b777e; margin-bottom: 10px; }
    .hw.p2 .ev { display: grid; grid-template-columns: 36px 12px 1fr; gap: 6px; padding: 5px 0; line-height: 1.45; }
    .hw.p2 .ev + .ev { border-top: 1px solid rgba(230,240,245,.05); }
    .hw.p2 .ev i { width: 8px; height: 8px; margin-top: 4px; }
    .hw.p2 .ev.req i { background: #7cc8ea; clip-path: polygon(50% 100%, 0 0, 100% 0); }
    .hw.p2 .ev.done i { border-radius: 50%; background: #5fae7a; }
    .hw.p2 .ev.req .x { color: #e3e9ec; }
    .hw.p2 .legend { display: flex; gap: 12px; font: 9px Consolas, monospace; color: #6b777e; margin-bottom: 6px; }
    .hw.p2 .legend span { display: inline-flex; align-items: center; gap: 4px; }

    /* P3 Chat */
    .hw.p3 .in { display: grid; row-gap: 8px; }
    .hw.p3 .msg { max-width: 86%; padding: 6px 9px; line-height: 1.45; border-radius: 6px; }
    .hw.p3 .msg .t { display: block; margin-bottom: 2px; }
    .hw.p3 .you { justify-self: end; background: #2a4552; color: #eef2f4; border-bottom-right-radius: 1px; }
    .hw.p3 .you .t { color: #8fb7c8; text-align: right; }
    .hw.p3 .ag { justify-self: start; display: grid; grid-template-columns: auto 1fr; gap: 7px; align-items: end; max-width: 92%; }
    .hw.p3 .ag .msg { max-width: none; background: #283036; border-bottom-left-radius: 1px; }
    .hw.p3 .files { margin-top: 4px; }
  `;
  document.head.appendChild(css);

  let win = null, cur = null;
  function close() { if (!win) return; const w = win; w.classList.remove('on'); setTimeout(() => w.remove(), 160); win = null; cur = null; }
  addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });
  addEventListener('mousedown', (e) => { if (win && !win.contains(e.target) && !e.target.closest('.chart')) close(); });

  function items(a, from, to) {
    const L = a.log || { req: [], done: [], files: [] }, inW = ([m]) => m >= from && m < to;
    const files = [...new Set(L.files.filter(inW).map(([, f]) => f))];
    return { req: L.req.filter(inW), done: L.done.filter(inW), files, has: !!a.log };
  }
  function tokens(a, from, to) { let s = 0; for (let m = from; m < to; m += 5) s += (a.act || [])[(m - 480) / 5] || 0; return s; }
  function active(a, from, to) { let n = 0; for (let m = from; m < to; m += 5) if (((a.act || [])[(m - 480) / 5] || 0) > 0) n += 5; return n; }

  function body(kind, a, from, to) {
    const it = items(a, from, to), say = (t) => `<span class="x" data-full="${esc(t)}">${esc(short(t))}</span>${t.length > 150 ? ' <span class="more">more</span>' : ''}`;
    const files = it.files.length ? `<div class="files">${it.files.map((f) => `<span>${esc(f)}</span>`).join('')}</div>` : '<div class="empty">no files edited</div>';
    if (!it.has) return '<div class="empty">No transcript record for this agent (its chats are kept elsewhere).</div>';
    if (kind === 'P1') {
      return `<section><h5>YOU ASKED</h5>${it.req.length ? it.req.slice(-2).map(([m, t]) => `<div class="ask"><span class="t">${hhmm(m)}</span>${say(t)}</div>`).join('') : '<div class="empty">nothing new; it carried on with earlier work</div>'}</section>
        <section><h5>DONE</h5>${it.done.length ? `<ul>${it.done.slice(-4).map(([m, t]) => `<li><span>${say(t)}</span></li>`).join('')}</ul>` : '<div class="empty">no summary in this stretch</div>'}</section>
        <section><h5>FILES</h5>${files}</section>`;
    }
    if (kind === 'P2') {
      const span = to - from, x = (m) => ((m - from) / span) * 100;
      let bars = '';
      for (let m = from; m < to; m += 5) { const v = (a.act || [])[(m - 480) / 5] || 0; if (v) bars += `<div class="act" style="left:calc(${x(m)}% + 1px);height:${Math.max(3, Math.min(20, Math.sqrt(v / 4000) * 8))}px;background:${a.color}"></div>`; }
      const marks = it.req.map(([m, t]) => `<div class="mk req" style="left:${x(m)}%" title="${hhmm(m)} you: ${esc(short(t, 90))}"></div>`).join('') + it.done.map(([m, t]) => `<div class="mk done" style="left:${x(m)}%" title="${hhmm(m)} ${esc(short(t, 90))}"></div>`).join('');
      const evs = [...it.req.map((e) => ['req', ...e]), ...it.done.map((e) => ['done', ...e])].sort((p, q) => p[1] - q[1]);
      return `<div class="legend"><span><i style="width:8px;height:8px;background:${a.color};display:inline-block"></i>writing</span><span><i style="width:8px;height:8px;background:#7cc8ea;clip-path:polygon(50% 100%,0 0,100% 0);display:inline-block"></i>you</span><span><i style="width:7px;height:7px;border-radius:50%;background:#5fae7a;display:inline-block"></i>${esc(a.name)}</span></div>
        <div class="strip"><div class="base"></div>${bars}${marks}</div><div class="ticks"><span>${hhmm(from)}</span><span>${hhmm(from + span / 2)}</span><span>${hhmm(to)}</span></div>
        <section>${evs.length ? evs.map(([k, m, t]) => `<div class="ev ${k}"><span class="t">${hhmm(m)}</span><i></i><div>${say(t)}</div></div>`).join('') : '<div class="empty">nothing said in this stretch; it was writing</div>'}</section>
        ${it.files.length ? `<section style="margin-top:10px"><h5>FILES</h5>${files}</section>` : ''}`;
    }
    const evs = [...it.req.map((e) => ['you', ...e]), ...it.done.map((e) => ['ag', ...e])].sort((p, q) => p[1] - q[1]);
    return `${evs.length ? evs.map(([k, m, t]) => k === 'you' ? `<div class="msg you"><span class="t">you · ${hhmm(m)}</span>${say(t)}</div>`
      : `<div class="ag"><span class="pic"></span><div class="msg"><span class="t">${esc(a.name)} · ${hhmm(m)}</span>${say(t)}</div></div>`).join('') : '<div class="empty">nothing said in this stretch; it was writing</div>'}
      ${it.files.length ? `<div class="files">${it.files.map((f) => `<span>${esc(f)}</span>`).join('')}</div>` : ''}`;
  }

  // open(agent, from, to, cell rect, step minutes, mascotCanvas)
  SB.hourPop = function open(a, from, to, rect, step, mascot) {
    const kind = SB.opts.P || 'P1';
    if (!win) { win = document.createElement('div'); document.body.appendChild(win); }
    cur = { a, from, to, rect, step, mascot };
    win.className = `hw ${kind.toLowerCase()}`;
    const side = document.querySelector('.sidebar').getBoundingClientRect();
    const tok = tokens(a, from, to), act = active(a, from, to);
    win.innerHTML = `<div class="bar"><span class="mini"></span><b style="color:${lift(a.color, .35)}">${esc(a.name)}</b><span class="when">${hhmm(from)}–${hhmm(to)}</span><span class="sp"></span>
        <button data-go="-1" title="Earlier">‹</button><button data-go="1" title="Later">›</button><button data-x title="Close (Esc)">×</button></div>
      <div class="in">${body(kind, a, from, to)}</div>
      <div class="foot"><span><b>${act}m</b> writing</span><span><b>${kTok(tok)}</b> tokens</span><span>${a.log ? `<b>${items(a, from, to).req.length}</b> asks · <b>${items(a, from, to).done.length}</b> replies` : ''}</span></div>`;
    if (a.m && mascot) { win.querySelector('.bar .mini').appendChild(mascot(a.m, 1, 2)); win.querySelectorAll('.pic').forEach((p) => p.appendChild(mascot(a.m, 1, 2))); }
    win.querySelectorAll('canvas').forEach((c) => c.classList.add('m'));
    const left = side.right + 14, top = Math.max(26, Math.min(innerHeight - 40 - Math.min(innerHeight * .72, 420), rect.top - 30));
    win.style.left = left + 'px'; win.style.top = top + 'px';
    win.style.setProperty('--ox', `${rect.left - left}px`); win.style.setProperty('--oy', `${rect.top - top}px`);
    // stepping: the nearest stretch before or after that has something in it
    const has = (f) => { const it = items(a, f, f + step); return it.req.length || it.done.length || it.files.length || tokens(a, f, f + step) > 0; };
    const find = (dir) => { for (let f = from + dir * step; f >= 480 && f < 24 * 60; f += dir * step) if (has(f)) return f; return null; };
    win.querySelectorAll('[data-go]').forEach((b) => { const f = find(+b.dataset.go); b.disabled = f === null; b.onclick = () => f !== null && open(a, f, f + step, rect, step, mascot); });
    win.querySelector('[data-x]').onclick = close;
    win.querySelectorAll('.more').forEach((m) => { m.onclick = () => { const x = m.previousElementSibling; x.textContent = x.dataset.full; m.remove(); }; });
    requestAnimationFrame(() => win && win.classList.add('on'));
  };
  SB.hourPop.close = close;
})();

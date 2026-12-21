// N3 Ring dials: the day numbers as three small instruments. Made by Wren v1.0 for Otter's sidebar page.
// LIVE = one ring segment per agent today, lit in the agent's color (amber pulse = waiting on the user).
// WORKED = arc on a 24-hour face. WRITTEN = arc on a 1M-token lap, with one dot per completed lap.
(() => {
  window.SBN = window.SBN || {};
  const SVGNS = 'http://www.w3.org/2000/svg';
  const CY = '#7cc8ea', AMBER = '#ffa759', HEAD = '#e2f4fc';
  const LINE = (a) => `rgba(230, 240, 245, ${a})`;
  const R = 25.5;                                    // arc radius (viewBox units = CSS px)
  const LAP = { worked: 1440, out: 1e6 };            // one full turn: 24 h worked, 1M tokens written
  const CODE = '{}()[];=+*<>/.:01#~', PAL = ['#a9b7c6', '#cc7832', '#6a8759', '#6897bb', '#ffc66d'];
  const ORDER = { wait: 0, speak: 1, work: 2, idle: 3 };
  // SBN.reduceMotion (true/false), when the page sets it, wins over the OS setting (the editor's own reduce-motion option)
  const reduce = () => (typeof SBN.reduceMotion === 'boolean' ? SBN.reduceMotion : !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches));

  // cubic-bezier(x1,y1,x2,y2) as a function of t, solved by bisection (robust for the snap curve too)
  const bez = (x1, y1, x2, y2) => (t) => {
    if (t <= 0) return 0; if (t >= 1) return 1;
    const f = (a, b, u) => 3 * a * u * (1 - u) * (1 - u) + 3 * b * u * u * (1 - u) + u * u * u;
    let lo = 0, hi = 1, u = t;
    for (let i = 0; i < 18; i++) { u = (lo + hi) / 2; if (f(x1, x2, u) < t) lo = u; else hi = u; }
    return f(y1, y2, u);
  };
  const SNAP = bez(1, 0, 0.7, 1), SETTLE = bez(0.16, 1, 0.3, 1), OUT3 = (p) => 1 - Math.pow(1 - p, 3);
  const clamp = (v) => (v < 0 ? 0 : v > 1 ? 1 : v);
  const pt = (r, deg) => { const a = (deg * Math.PI) / 180; return [+(r * Math.sin(a)).toFixed(2), +(-r * Math.cos(a)).toFixed(2)]; };
  const el = (tag, attrs, parent) => { const e = document.createElementNS(SVGNS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; };
  const ticks = (n, r0, r1, every, skip) => { let d = ''; for (let i = 0; i < n; i++) { if (skip && skip(i)) continue; const deg = (i * 360) / n + (every || 0), [a, b] = pt(r0, deg), [c, e] = pt(r1, deg); d += `M${a} ${b}L${c} ${e}`; } return d; };
  const corners = (c, arm = 6) => ['0 0', '100% 0', '0 100%', '100% 100%'].flatMap((p) => [`linear-gradient(${c}, ${c}) ${p} / ${arm}px 1px no-repeat`, `linear-gradient(${c}, ${c}) ${p} / 1px ${arm}px no-repeat`]).join(', ');

  // ---- number formats: arrays of [char, kind]; kind 0 = digit, 1 = unit (small, dim), 2 = thin space ------------
  const big = (s) => [...s].map((c) => [c, 0]);
  const unit = (s) => [...s].map((c) => [c, 1]);
  const fmt = {
    live: (n, today) => [...big(String(n)), ...unit('/' + today)],
    worked: (m) => { m = Math.round(m); const h = Math.floor(m / 60); return h >= 100 ? [...big(String(h)), ...unit('h')] : h ? [...big(String(h)), ...unit('h'), [' ', 2], ...big(String(m % 60).padStart(2, '0')), ...unit('m')] : [...big(String(m)), ...unit('m')]; },
    // truncated, not rounded, so the digits never run ahead of the arc (1.996M reads 1.99M until the lap closes)
    out: (n) => { n = Math.floor(n); const d = n >= 1e7 ? 1 : 2; return n >= 1e6 ? [...big((Math.floor(n / 10 ** (6 - d)) / 10 ** d).toFixed(d)), ...unit('M')] : n >= 1e3 ? [...big(String(Math.floor(n / 1e3))), ...unit('k')] : big(String(n)); },
  };
  const dur = (m) => { m = Math.round(m); return m >= 60 ? `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, '0')}m` : `${m}m`; };

  function css() {
    if (document.getElementById('n3-css')) return;
    const st = document.createElement('style');
    st.id = 'n3-css';
    st.textContent = `
    .n3-card { position: relative; display: grid; grid-template-columns: repeat(3, 1fr); padding: 7px 0 6px; background: ${corners('rgba(124, 200, 234, .45)')}; user-select: none; }
    .n3-dial { display: flex; flex-direction: column; align-items: center; min-width: 0; }
    .n3-face { position: relative; width: 66px; height: 66px; }
    .n3-face svg { position: absolute; left: 0; top: 0; width: 66px; height: 66px; overflow: visible; }
    .n3-val { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; font: 600 15px/16px Consolas, monospace; color: ${CY}; font-variant-numeric: tabular-nums; white-space: nowrap; pointer-events: none; }
    .n3-val.n3-tight { font-size: 13px; }
    .n3-c { position: relative; display: block; height: 16px; overflow: hidden; }
    .n3-c > i { display: block; font-style: normal; }
    .n3-c > i.n3-out { position: absolute; left: 0; top: 0; }
    .n3-c.n3-u { font-size: 9.5px; font-weight: 400; color: #6b777e; }
    .n3-c.n3-u > i { position: relative; top: 1.5px; }
    .n3-c.n3-u > i.n3-out { position: absolute; }
    .n3-c.n3-sp { width: 3px; }
    .n3-cap { height: 10px; margin-top: 3px; padding-left: .14em; font: 8.5px/10px 'Segoe UI', sans-serif; letter-spacing: .14em; color: #7d8a90; white-space: nowrap; }
    .n3-seg { fill: none; stroke-width: 2; }
    .n3-card.n3-on .n3-seg { transition: stroke .16s ease-out, stroke-width .16s ease-out, opacity .16s ease-out; }
    .n3-seg.n3-off { stroke: ${LINE(0.16)}; stroke-width: 1; }
    .n3-seg.n3-idle { stroke-opacity: .5; }
    .n3-seg.n3-wait { stroke: ${AMBER}; animation: n3-pulse 1.6s ease-in-out infinite; }
    @keyframes n3-pulse { 50% { stroke-opacity: .42; } }
    .n3-still .n3-seg.n3-wait { animation: none; }`;
    document.head.appendChild(st);
  }

  // ---- rolling digits (ma-wind-digits): only changed cells slide, ~170 ms, settle curve, no overshoot -----------
  function setVal(box, toks, roll) {
    const key = toks.map((t) => t[0] + t[1]).join('');
    if (box._key === key) return;
    const up = box._num === undefined || num(toks) >= box._num;
    box._key = key; box._num = num(toks);
    // wide values (49h 10m) step down to 13 px so they stay clear of the ring
    box.classList.toggle('n3-tight', toks.reduce((w, t) => w + (t[1] === 0 ? 8.25 : t[1] === 1 ? 5.2 : 3), 0) > 42);
    const old = box._cells || [], next = [], used = new Set(), n = toks.length;
    for (let i = 0; i < n; i++) {
      const j = old.length - n + i, [ch, kind] = toks[i];
      let c = j >= 0 && old[j].kind === kind ? old[j] : null;
      if (c) { used.add(j); if (c.ch !== ch) swap(c, ch, roll, up); }
      else {
        c = { kind, ch, node: document.createElement('span') };
        c.node.className = 'n3-c' + (kind === 1 ? ' n3-u' : kind === 2 ? ' n3-sp' : '');
        c.g = document.createElement('i'); c.g.textContent = kind === 2 ? '' : ch; c.node.appendChild(c.g);
        if (roll && kind !== 2) c.g.animate([{ transform: `translateY(${up ? 100 : -100}%)` }, { transform: 'none' }], { duration: 170, easing: 'cubic-bezier(.16,1,.3,1)' });
      }
      next.push(c);
    }
    old.forEach((c, j) => { if (!used.has(j)) c.node.remove(); });
    next.forEach((c, i) => { if (box.children[i] !== c.node) box.insertBefore(c.node, box.children[i] || null); });
    box._cells = next;
  }
  const num = (toks) => parseFloat(toks.filter((t) => t[1] === 0).map((t) => t[0]).join('')) || 0;
  function swap(c, ch, roll, up) {
    c.ch = ch;
    if (!roll) { c.g.textContent = ch; return; }
    const o = c.g, g = document.createElement('i');
    g.textContent = ch;
    o.classList.add('n3-out');
    c.node.appendChild(g); c.g = g;
    const e = { duration: 170, easing: 'cubic-bezier(.16,1,.3,1)' };
    o.animate([{ transform: 'none', opacity: 1 }, { transform: `translateY(${up ? -100 : 100}%)`, opacity: 0 }], { ...e, fill: 'forwards' }).onfinish = () => o.remove();
    g.animate([{ transform: `translateY(${up ? 100 : -100}%)` }, { transform: 'none' }], e);
  }

  // ---- one dial --------------------------------------------------------------------------------------------------
  function face(k) {
    const d = document.createElement('div');
    d.className = 'n3-dial';
    d.innerHTML = `<div class="n3-face"></div><div class="n3-cap"></div>`;
    const svg = el('svg', { viewBox: '-33 -33 66 66', 'aria-hidden': 'true' });
    d.firstChild.appendChild(svg);
    const val = document.createElement('div');
    val.className = 'n3-val';
    d.firstChild.appendChild(val);
    const ring = el('g', {}, svg);
    const D = { k, el: d, svg, ring, val, cap: d.lastChild, shown: 0 };
    if (k !== 'live') {
      // scale: 24 hour ticks (major every 6 h) or 50 fine ticks of 20k (major every 100k)
      const n = k === 'worked' ? 24 : 50, m = k === 'worked' ? 6 : 5;
      el('path', { d: ticks(n, 29.5, 31.5, 0, (i) => i % m === 0), stroke: LINE(0.16), 'stroke-width': 1, fill: 'none' }, ring);
      el('path', { d: ticks(n / m, 28.5, 32.5), stroke: LINE(0.36), 'stroke-width': 1, fill: 'none' }, ring);
      el('circle', { r: R, fill: 'none', stroke: LINE(0.08), 'stroke-width': 1 }, ring);
      D.arc = el('circle', { r: R, fill: 'none', stroke: CY, 'stroke-width': 2, pathLength: 100, 'stroke-dasharray': '100 100', 'stroke-dashoffset': 100, transform: 'rotate(-90)' }, svg);
      D.laps = el('g', { fill: CY, 'fill-opacity': 0.7 }, ring);
      D.head = el('g', { opacity: 0 }, svg);
      el('line', { x1: 0, y1: -(R - 3.5), x2: 0, y2: -(R + 4), stroke: HEAD, 'stroke-width': 1 }, D.head);
      D.lapN = 0;
    }
    return D;
  }

  // arc + head + lap dots for a value in lap units (1 = one full turn)
  function drawArc(D, turns) {
    const laps = Math.floor(turns + 1e-9), f = turns - laps;
    D.arc.setAttribute('stroke-dashoffset', (100 - f * 100).toFixed(3));
    D.arc.setAttribute('opacity', f > 0.002 ? 1 : 0);                       // no 1 px sliver at zero
    D.head.setAttribute('transform', `rotate(${(f * 360).toFixed(2)})`);
    if (laps !== D.lapN) {
      D.lapN = laps; D.laps.textContent = '';
      for (let i = 0; i < Math.min(laps, 12); i++) { const [x, y] = pt(R - 5, i * 7); el('circle', { cx: x, cy: y, r: 0.9 }, D.laps); }
    }
  }

  // LIVE: segments in the order wait, speak, work, idle, then the closed ones
  function buildLive(D, s) {
    D.ring.textContent = '';
    const segs = D.segs = [], n = Math.max(1, s.today || (s.agents || []).length || 1);
    const gap = Math.min(7, 140 / n), span = 360 / n;
    el('path', { d: ticks(n, 29.5, 31.5, span / 2), stroke: LINE(0.16), 'stroke-width': 1, fill: 'none' }, D.ring);
    D.segG = D.segG || el('g', {}, D.svg);
    D.segG.textContent = '';
    for (let i = 0; i < n; i++) {
      const [a, b] = pt(R, i * span + gap / 2), [c, e] = pt(R, (i + 1) * span - gap / 2);
      const p = el('path', { d: `M${a} ${b}A${R} ${R} 0 0 1 ${c} ${e}`, class: 'n3-seg n3-off' }, D.segG);
      p.appendChild(el('title', {}));
      segs.push(p);
    }
    D.n = n;
  }
  function styleLive(D, s) {
    const live = (s.agents || []).filter((a) => a.state !== 'closed').sort((x, y) => (ORDER[x.state] ?? 4) - (ORDER[y.state] ?? 4));
    const closed = (s.agents || []).filter((a) => a.state === 'closed');
    const lit = Math.min(D.n, s.live ?? live.length);
    D.segs.forEach((p, i) => {
      const a = i < lit ? live[i] : closed[i - lit];
      const on = i < lit, st = on && a ? a.state : on ? 'work' : 'closed';
      p.setAttribute('class', 'n3-seg' + (on ? '' : ' n3-off') + (st === 'wait' ? ' n3-wait' : st === 'idle' ? ' n3-idle' : ''));
      p.style.stroke = on && st !== 'wait' ? (a && a.color) || CY : '';
      p.firstChild.textContent = a ? `${a.name} · ${a.state === 'wait' ? 'waiting on you' : a.state}` : on ? 'live' : 'not running';
    });
  }

  // ---- caption decode: code glyphs in the black-hole palette resolve left to right --------------------------------
  function decode(cap, text, p) {
    if (p >= 1 || p <= 0) { const t = p >= 1 ? text : ''; if (cap._t !== t) { cap.textContent = t; cap._t = t; } return; }
    const done = Math.floor(p * (text.length + 2)) - 1, bucket = Math.floor(performance.now() / 45);
    let h = '';
    for (let i = 0; i < text.length; i++) {
      if (i < done) h += text[i];
      else if (i < done + 4) { const r = (bucket * 31 + i * 17) % 97; h += `<span style="color:${PAL[r % PAL.length]}">${CODE[r % CODE.length].replace('<', '&lt;').replace('>', '&gt;')}</span>`; }
    }
    cap.innerHTML = h; cap._t = null;
  }

  SBN.N3 = {
    title: 'Ring dials',
    maker: { name: 'Wren', version: 'v1.0', mascot: 'morel #6E86A0' },
    why: 'Each number sits inside its own instrument: LIVE lights one ring segment per agent in its own color (amber pulse = waiting on you), WORKED fills a 24-hour face and WRITTEN laps a 1M-token ring. The arc and the digits move on the same tween, so the shape and the number never disagree and the day reads at a glance.',
    mount(host, s0) {
      css();
      let s = s0, raf = 0, dead = false, boot = null;
      const tw = {};                                    // running update tweens per dial
      const card = document.createElement('div');
      card.className = 'n3-card';
      card.setAttribute('role', 'group');
      const L = face('live'), W = face('worked'), O = face('out');
      const dials = [L, W, O], CAP = { live: 'LIVE', worked: 'WORKED', out: 'WRITTEN' };
      dials.forEach((D) => card.appendChild(D.el));
      host.appendChild(card);
      buildLive(L, s);
      const target = (D) => (D.k === 'live' ? Math.min(L.n, s.live || 0) : (D.k === 'worked' ? s.worked : s.out) || 0);
      const text = (D, v) => setVal(D.val, D.k === 'live' ? fmt.live(Math.round(v), s.today || L.n) : fmt[D.k](v), false);

      function titles() {
        const waits = (s.agents || []).filter((a) => a.state === 'wait').length;
        L.el.title = `${s.live} of ${s.today} agents live${waits ? ` · ${waits} waiting on you` : ''}`;
        W.el.title = `${dur(s.worked)} worked today by all agents · full ring = 24 h`;
        O.el.title = `${Math.round(s.out).toLocaleString('en-US')} tokens written today · one lap = 1M`;
        card.setAttribute('aria-label', `Live ${s.live} of ${s.today}, worked ${dur(s.worked)}, written ${Math.round(s.out).toLocaleString('en-US')} tokens`);
      }
      function paint(D, v) {
        D.shown = v;
        if (D.k === 'live') L.segs.forEach((p, i) => (p.style.opacity = i < target(L) ? clamp(v - i).toFixed(3) : L.off));
        else drawArc(D, v / LAP[D.k]);
      }

      // final state, no motion
      function settle() {
        boot = null; L.off = '';
        for (const k in tw) delete tw[k];
        dials.forEach((D, i) => {
          D.ring.setAttribute('opacity', 1); D.ring.removeAttribute('transform');
          if (D.head) { D.head.setAttribute('opacity', 1); D.head.firstChild.setAttribute('stroke-width', 1); }
          paint(D, target(D)); text(D, target(D)); decode(D.cap, CAP[D.k], 1);
        });
        card.classList.add('n3-on');
      }

      // boot (M1 + ca-ring-ticks + ma-helmet-ring): tick rings rotate in and lock, arcs sweep with the count, captions land last
      const T = { ring: 300, sweep0: 170, sweep: 700, cap0: 780, cap: 240, flash: 140, stag: 55 };
      function frame(now) {
        raf = 0;
        if (dead) return;
        if (document.hidden) { settle(); return; }
        let busy = false;
        if (boot !== null) {
          const t = now - boot;
          dials.forEach((D, i) => {
            const d = t - i * T.stag;
            const pr = clamp(d / T.ring);
            D.ring.setAttribute('opacity', OUT3(pr).toFixed(3));
            if (D === L) L.off = OUT3(pr).toFixed(3);
            D.ring.setAttribute('transform', `rotate(${(-28 * (1 - SNAP(pr))).toFixed(2)})`);
            // count from one lap below the last, so a big day sweeps at most ~2 turns instead of spinning
            const to = target(D), from = D.k === 'live' ? 0 : Math.max(0, (Math.floor(to / LAP[D.k]) - 1) * LAP[D.k]);
            const ps = clamp((d - T.sweep0) / T.sweep), v = from + (to - from) * OUT3(ps);
            paint(D, v); text(D, v);
            if (D.head) {
              D.head.setAttribute('opacity', ps > 0 ? 1 : 0);
              const pf = clamp((d - T.sweep0 - T.sweep) / T.flash);   // one bright frame at the lock, settles in 140 ms
              D.head.firstChild.setAttribute('stroke-width', ps >= 1 ? (1 + 0.8 * (1 - SETTLE(pf))).toFixed(2) : 1);
            }
            decode(D.cap, CAP[D.k], d < T.cap0 ? 0 : (d - T.cap0) / T.cap);
          });
          if (t < 2 * T.stag + Math.max(T.cap0 + T.cap, T.sweep0 + T.sweep + T.flash)) busy = true;
          else settle();
        } else {
          for (const k in tw) {
            const w = tw[k], D = dials.find((x) => x.k === k), p = clamp((now - w.t0) / w.ms);
            paint(D, w.from + (w.to - w.from) * (w.ms > 180 ? OUT3(p) : SETTLE(p)));
            if (p >= 1) delete tw[k]; else busy = true;
          }
        }
        if (busy) raf = requestAnimationFrame(frame);
      }
      const kick = () => { if (!raf && !dead) raf = requestAnimationFrame(frame); };
      const onVis = () => { if (document.hidden) { cancelAnimationFrame(raf); raf = 0; if (boot !== null || Object.keys(tw).length) settle(); } };
      document.addEventListener('visibilitychange', onVis);

      function start() {
        cancelAnimationFrame(raf); raf = 0;
        card.classList.remove('n3-on');
        card.classList.toggle('n3-still', reduce());
        styleLive(L, s); titles();
        if (reduce() || document.hidden) { settle(); return; }
        L.off = 0;
        dials.forEach((D) => { D.ring.setAttribute('opacity', 0); paint(D, 0); text(D, 0); decode(D.cap, CAP[D.k], 0); if (D.head) D.head.setAttribute('opacity', 0); });
        boot = performance.now();
        kick();
      }
      start();

      return {
        update(ns) {
          if (dead) return;
          const prev = s; s = ns;
          if ((ns.today || 0) !== (prev.today || 0)) { buildLive(L, s); if (boot === null) paint(L, target(L)); }
          styleLive(L, s); titles();
          if (boot !== null) return;                             // the boot loop reads the new targets itself
          const still = reduce() || document.hidden;
          dials.forEach((D) => {
            const to = target(D);
            setVal(D.val, D.k === 'live' ? fmt.live(to, s.today || L.n) : fmt[D.k](to), !still);
            if (D.k === 'live') { paint(L, to); return; }
            if (to === D.shown && !tw[D.k]) return;
            if (still) { paint(D, to); return; }
            // a lap closing gets time to be seen: the ring fills, a lap dot lands, the arc restarts
            const lap = Math.floor(to / LAP[D.k]) !== Math.floor(D.shown / LAP[D.k]);
            tw[D.k] = { from: D.shown, to, t0: performance.now(), ms: lap ? 420 : 180 };
            kick();
          });
        },
        replay() { if (!dead) start(); },
        destroy() { dead = true; cancelAnimationFrame(raf); document.removeEventListener('visibilitychange', onVis); card.remove(); },
      };
    },
  };
})();

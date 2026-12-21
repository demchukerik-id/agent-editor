// "Agents at work": the day chart in the Sessions day card (Otter, round 6, the user 2026-11-29). Real activity: each
// agent's output tokens in 5-minute bins from 8:00, read from its own transcript (activity.py → data.js `act`).
// Three designs, each answering one question at a glance:
//   H1 Heat rows     who worked when: one row per agent (its mascot as the label), one cell per 15 minutes, brighter =
//                    more written.
//   H2 Tide          how busy the team was: everyone's output stacked as one flowing shape, each agent a layer in its
//                    color.
//   H3 Code skyline  the skyline in the black hole's code characters: a column per 15 minutes, one character per agent
//                    at work, the character says how hard it worked (· : = #).
// No text readouts (the user, round 7): hovering the chart shows a cursor with a time tag and keeps only that moment
// bright; hovering an agent in the list keeps only its part lit. Only live agents are drawn.
(function () {
  const SB = (window.SB = window.SB || { opts: {} });
  const GL = '{}()[];=+*<>/.:01#~', BH = ['#a9b7c6', '#cc7832', '#6a8759', '#6897bb', '#ffc66d'];
  const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const rgba = (h, a) => `rgba(${hex(h).join(',')},${a})`;
  const lift = (h, t) => 'rgb(' + hex(h).map((v) => Math.round(v + (255 - v) * t)).join(',') + ')';
  const esc = (s) => String(s || '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const hhmm = (m) => `${Math.floor(m / 60)}:${String(m % 60).padStart(2, '0')}`;
  const ease = (k) => 1 - Math.pow(1 - k, 3);

  const css = document.createElement('style');
  css.textContent = `
    .chart { position: relative; margin-top: 2px; }
    .chart .cap { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 6px; font-size: 8.5px; letter-spacing: .14em; color: #7d8a90; }
    .chart .cap small { letter-spacing: 0; font: 8.5px Consolas, monospace; color: #6b777e; }
    .chart .cap small b { color: #cdd5d9; font-weight: 400; }
    .chart canvas.plot { display: block; width: 100%; cursor: crosshair; }
    .chart .hours { position: relative; height: 11px; margin-top: 3px; font: 8.5px Consolas, monospace; color: #6b777e; }
    .chart .hours span { position: absolute; transform: translateX(-50%); }
    .chart .hours span:first-child { transform: none; } .chart .hours span:last-child { transform: translateX(-100%); }
    .chart .stage { position: relative; }
    .chart .tag { position: absolute; top: -15px; transform: translateX(-50%); padding: 0 4px; font: 9px Consolas, monospace; line-height: 12px; color: #0f1418; background: #7cc8ea;
      border-radius: 2px; opacity: 0; transition: opacity 120ms; pointer-events: none; white-space: nowrap; }
    .chart .tag.on { opacity: 1; }
    .chart .ramp { display: flex; gap: 2px; align-items: center; }
    .ctip { position: fixed; z-index: 46; width: 230px; padding: 8px 10px 7px; background: #1b2126; border: 1px solid #3a444b; color: #cdd5d9; font: 11px 'Segoe UI', system-ui, sans-serif;
      box-shadow: 0 10px 28px rgba(0,0,0,.5); pointer-events: none; opacity: 0; transform: translateY(3px); transition: opacity 120ms ease-out, transform 160ms cubic-bezier(.16,1,.3,1); }
    .ctip.on { opacity: 1; transform: none; }
    .clead { position: fixed; left: 0; top: 0; z-index: 45; pointer-events: none; opacity: 0; transition: opacity 100ms; }
    .clead.on { opacity: 1; }
    .clead.on path { transition: stroke-dashoffset 180ms cubic-bezier(.16,1,.3,1); stroke-dashoffset: 0; }
    /* Q1 Line: one dark pill over the bead, a caret pointing at it */
    .ctip.q1 { width: auto; max-width: 250px; padding: 5px 9px 6px; border-radius: 4px; border-color: #343d43; }
    .ctip.q1::before { display: none; }
    .ctip.q1 .th { gap: 6px; }
    .ctip.q1 .th b { font-size: 11.5px; }
    .ctip.q1 .tw, .ctip.q1 .tk { margin-left: 0; font: 9.5px Consolas, monospace; color: #7d8a90; }
    .ctip.q1 .tk { color: var(--cl); margin-left: auto; padding-left: 8px; }
    .ctip.q1 .tl { margin-top: 3px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: #b7c2c7; font-size: 10.5px; }
    .ctip.q1 .caret { position: absolute; left: var(--cx, 20px); bottom: -5px; width: 8px; height: 8px; margin-left: -4px; background: #1b2126; border: solid #343d43; border-width: 0 1px 1px 0; transform: rotate(45deg); }
    .ctip.q1.below .caret { bottom: auto; top: -5px; border-width: 1px 0 0 1px; }
    /* Q2 Bracket: no box, corner brackets in the agent's color that lock on */
    .ctip.q2 { width: 220px; padding: 7px 10px 7px; border: 0; background: rgba(27,33,38,.92); box-shadow: 0 8px 24px rgba(0,0,0,.4); backdrop-filter: blur(4px); }
    .ctip.q2::before { left: 0; right: 0; top: 0; bottom: 0; width: auto; background: ${['0 0', '100% 0', '0 100%', '100% 100%'].flatMap((p) => [`linear-gradient(var(--cl),var(--cl)) ${p} / 7px 1px no-repeat`, `linear-gradient(var(--cl),var(--cl)) ${p} / 1px 7px no-repeat`]).join(',')};
      inset: -4px; transition: inset 160ms cubic-bezier(.16,1,.3,1); }
    .ctip.q2.on::before { inset: 0; }
    .ctip.q2 .tw { font: 9.5px Consolas, monospace; color: #7d8a90; }
    .ctip.q2 .tl { margin-top: 5px; color: #dfe6ea; line-height: 1.4; }
    .ctip.q2 .tn { margin-top: 5px; font: 9.5px Consolas, monospace; color: #6b777e; }
    /* Q3 Leader: beside the side bar, joined to the bead by a hairline */
    .ctip.q3 { width: 240px; padding: 8px 11px 8px; border-color: #343d43; transform: translateX(-4px); }
    .ctip.q3.on { transform: none; transition-delay: 60ms; }
    .ctip.q3::before { width: 2px; }
    .ctip.q3 .tw { font: 9.5px Consolas, monospace; color: #7d8a90; }
    .ctip.q3 .tl { margin-top: 5px; line-height: 1.45; color: #dfe6ea; }
    .ctip.q3 .tn { margin-top: 6px; font: 9.5px Consolas, monospace; color: #6b777e; }
    .ctip::before { content: ''; position: absolute; left: 0; top: 0; bottom: 0; width: 2px; background: var(--c); }
    .ctip .th { display: flex; align-items: center; gap: 6px; }
    .ctip .th canvas { image-rendering: pixelated; display: block; }
    .ctip .th b { font-weight: 600; font-size: 12px; }
    .ctip .th small { font: 9px Consolas, monospace; color: #6b777e; }
    .ctip .tw { margin-left: auto; font: 9.5px Consolas, monospace; color: #9aa6ac; }
    .ctip .tn { display: flex; gap: 10px; margin-top: 5px; font: 9.5px Consolas, monospace; color: #7d8a90; }
    .ctip .tn b { color: #e3e9ec; font-weight: 400; }
    .ctip .tl { margin-top: 6px; line-height: 1.4; color: #dfe6ea; }
    .ctip .tc { margin-top: 6px; font: 8.5px 'Segoe UI', system-ui, sans-serif; letter-spacing: .12em; color: #5d686e; text-transform: uppercase; }
    .chart .ramp i { width: 7px; height: 7px; border-radius: 1px; background: #9aa6ac; }
    .chart .legend { display: flex; gap: 5px; font: 8.5px Consolas, monospace; color: #6b777e; }
    .chart .legend span { display: inline-flex; gap: 3px; align-items: baseline; }
    .chart .legend em { font-style: normal; font-weight: 700; color: #cdd5d9; }
  `;
  document.head.appendChild(css);

  // agents: the list's agents (name, color, state, act, m = cropped mascot), env: { DAY0, NOW }
  SB.chart = function (agents, kind, env) {
    const { NOW } = env, ACT0 = env.DAY0;   // act[] starts at ACT0 (8:00) in 5-minute bins
    const wrap = document.createElement('div');
    wrap.className = 'chart';
    const who = agents.filter((a) => a.state !== 'closed' && (a.act || []).some(Boolean));   // closed agents live in the list's fold
    // The chart starts at the hour of the day's first activity and the cell size grows with the day, so a long day
    // still fits about 32 columns (H2 about 48) instead of thinning out (round 7: the day ran to 23:00).
    const firstBin = Math.min(...who.map((a) => a.act.findIndex((x) => x > 0)).filter((i) => i >= 0), (NOW - ACT0) / 5);
    const DAY0 = Math.min(NOW - 120, ACT0 + Math.floor((firstBin * 5) / 60) * 60), skip = (DAY0 - ACT0) / 5;
    const most0 = kind === 'H2' ? 48 : 32, stepMin = [5, 10, 15, 20, 30, 60].find((s) => (NOW - DAY0) / s <= most0) || 60;
    const per = stepMin / 5, cols = Math.ceil((NOW - DAY0) / stepMin);
    // tokens per agent per column
    const val = new Map(who.map((a) => [a, [...Array(cols)].map((_, c) => { let s = 0; for (let k = 0; k < per; k++) s += a.act[skip + c * per + k] || 0; return s; })]));
    // row designs: H1 names, G1 pure grid, G2 mascot rail, G3 beads (round 11: no text; hover a cell for who and what)
    const ROWKIND = ['H1', 'G1', 'G2', 'G3'].includes(kind);
    const legend = kind === 'H3' ? '<span class="legend"><em>·</em><em>:</em><em>=</em><em>#</em></span>'
      : ROWKIND ? '<span class="ramp" title="brighter = more written"><i style="opacity:.25"></i><i style="opacity:.5"></i><i style="opacity:.75"></i><i></i></span>' : '';
    wrap.innerHTML = `${kind[0] === 'G' ? '' : `<div class="cap">AGENTS AT WORK${legend}</div>`}<div class="stage"><canvas class="plot"></canvas><span class="tag"></span></div><div class="hours"></div>`;
    const cv = wrap.querySelector('canvas'), tag = wrap.querySelector('.tag'), hoursEl = wrap.querySelector('.hours');
    let hoverRow = -1, hoverCol = -1, focus = null, t0 = 0, W = 0, H = 0, X0 = 0, X1 = 0, dpr = 1, g = null;

    // geometry per design
    const LABEL = kind === 'H1' ? 40 : kind === 'G2' ? 24 : 0, TOTAL = 0, ROW = kind === 'G2' ? 13 : kind === 'G3' ? 11 : 10, CELLH = kind === 'G2' ? 9 : 8, CH = 8;
    const order = [...who];   // rows and stacking follow the list's order
    const stackOrder = kind === 'H2' ? [...who].sort((x, y) => val.get(y).reduce((s, v) => s + v, 0) - val.get(x).reduce((s, v) => s + v, 0)) : order;
    const most = Math.max(1, ...[...Array(cols)].map((_, c) => who.filter((a) => val.get(a)[c] > 0).length));
    const plotH = ROWKIND ? order.length * ROW : kind === 'H2' ? 64 : most * CH + 2;
    const maxCell = Math.max(1, ...who.flatMap((a) => val.get(a)));
    const colX = (c) => X0 + (c / cols) * (X1 - X0);
    const glyph = (v) => (v >= 30000 ? '#' : v >= 12000 ? '=' : v >= 3000 ? ':' : '·');

    function size() {
      W = cv.clientWidth; H = plotH; dpr = window.devicePixelRatio || 1;
      cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); cv.style.height = H + 'px';
      g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0);
      X0 = LABEL; X1 = W - TOTAL;
      // hour marks under the plot, placed where the hours fall
      const marks = [];
      const every = (NOW - DAY0) > 600 ? 3 : 2, h0 = DAY0 / 60;
      for (let h = h0 + every; h * 60 < NOW - 50; h += every) marks.push([((h * 60 - DAY0) / (NOW - DAY0)), String(h)]);
      hoursEl.style.marginLeft = X0 + 'px'; hoursEl.style.marginRight = TOTAL + 'px';
      hoursEl.innerHTML = `<span style="left:0">${h0}</span>${marks.map(([f, l]) => `<span style="left:${f * 100}%">${l}</span>`).join('')}<span style="left:100%">now</span>`;
    }

    // the row designs: one row per live agent, one cell (or bead) per stretch, brighter or bigger = more written
    function drawRows(k, t) {
      const shown = Math.floor(cols * k);
      order.forEach((a, r) => {
        const y = r * ROW, v = val.get(a), closed = a.state === 'closed';
        const rowDim = (focus && focus !== a.name ? .18 : 1) * (hoverRow >= 0 && hoverRow !== r ? .3 : 1);
        if (kind === 'H1') {   // label: the agent's name in its color
          g.globalAlpha = rowDim * (closed ? .45 : 1); g.fillStyle = lift(a.color, .3); g.font = '8.5px Consolas, monospace'; g.textAlign = 'left'; g.textBaseline = 'middle';
          g.fillText(a.name, 0, y + ROW / 2 + .5);
        } else if (kind === 'G2' && a.m) {   // label: the agent's mascot, 1 x 2 px per pixel like the list, centred on the row
          g.globalAlpha = rowDim;
          const mw = Math.min(a.m.w, LABEL - 4), ox = Math.round((LABEL - 4 - mw) / 2), oy = y + Math.round((ROW - a.m.h * 2) / 2);
          a.m.px.forEach((row, py) => row.forEach((c, px) => { if (c && px < mw) { g.fillStyle = c; g.fillRect(ox + px, oy + py * 2, 1, 2); } }));
        }
        if (kind === 'G3') {   // beads on a thread: the thread runs from its first to its last stretch
          const first = v.findIndex((x) => x > 0), last = v.length - 1 - [...v].reverse().findIndex((x) => x > 0);
          if (first >= 0) { g.globalAlpha = rowDim * .28; g.fillStyle = a.color; g.fillRect(colX(first + .5), y + ROW / 2 - .5, (colX(Math.min(last, shown - 1) + .5) - colX(first + .5)) * (shown > first ? 1 : 0), 1); }
          for (let c = 0; c < Math.min(cols, shown); c++) {
            if (!(v[c] > 0)) continue;
            const q = Math.sqrt(v[c] / maxCell), live = c === cols - 1 && (a.state === 'work' || a.state === 'speak');
            const rad = 1.3 + 3.4 * q + (live ? .8 * Math.abs(Math.sin(t * 3)) : 0);
            g.globalAlpha = rowDim * (hoverRow === r && hoverCol >= 0 && hoverCol !== c ? .55 : 1);
            g.fillStyle = q > .7 ? lift(a.color, .3) : lift(a.color, .1);
            g.beginPath(); g.arc(colX(c + .5), y + ROW / 2, rad, 0, 7); g.fill();
          }
          return;
        }
        for (let c = 0; c < Math.min(cols, shown); c++) {
          const x = colX(c), w = Math.max(2, colX(c + 1) - x - 1);
          if (v[c] > 0) {
            const q = Math.sqrt(v[c] / maxCell);
            g.globalAlpha = rowDim * (.22 + .78 * q) * (hoverCol >= 0 && hoverCol !== c && (hoverRow < 0 || hoverRow === r) ? (hoverRow === r ? .55 : .3) : 1);
            g.fillStyle = q > .75 ? lift(a.color, .25) : a.color;
            if (kind === 'G1' || kind === 'G2') { g.beginPath(); g.roundRect(x, y + (ROW - CELLH) / 2, w, CELLH, 1.5); g.fill(); }
            else g.fillRect(x, y + 1, w, CELLH);
          }
        }
      });
      g.globalAlpha = 1;
    }

    function drawH2(k, t) {
      // smoothed, stacked; each layer filled soft in its color with a bright top edge
      const sm = (arr) => arr.map((_, i) => (arr[i - 1] ?? arr[i]) * .25 + arr[i] * .5 + (arr[i + 1] ?? arr[i]) * .25);
      const layers = stackOrder.map((a) => sm(val.get(a)));
      const top = Math.max(1, ...[...Array(cols)].map((_, c) => layers.reduce((s, l) => s + l[c], 0))) * 1.08;
      const yOf = (v) => H - 1 - (v / top) * (H - 6);
      const xs = [...Array(cols)].map((_, c) => colX(c + .5));
      const clipX = X0 + (X1 - X0) * k;
      g.save(); g.beginPath(); g.rect(0, 0, clipX, H); g.clip();
      // faint hour lines
      g.fillStyle = 'rgba(230,240,245,.05)';
      for (let h = DAY0 / 60 + 1; h * 60 < NOW; h++) g.fillRect(X0 + ((h * 60 - DAY0) / (NOW - DAY0)) * (X1 - X0), 0, 1, H);
      let base = Array(cols).fill(0);
      const curve = (ys) => { g.moveTo(xs[0], ys[0]); for (let i = 1; i < cols; i++) { const mx = (xs[i - 1] + xs[i]) / 2; g.bezierCurveTo(mx, ys[i - 1], mx, ys[i], xs[i], ys[i]); } };
      stackOrder.forEach((a, li) => {
        const l = layers[li], hi = base.map((b, c) => b + l[c]);
        const dim = focus ? (focus === a.name ? 1 : .12) : 1;
        g.beginPath(); curve(hi.map(yOf));
        for (let i = cols - 1; i >= 0; i--) { if (i === cols - 1) g.lineTo(xs[i], yOf(base[i])); else { const mx = (xs[i + 1] + xs[i]) / 2; g.bezierCurveTo(mx, yOf(base[i + 1]), mx, yOf(base[i]), xs[i], yOf(base[i])); } }
        g.closePath(); g.globalAlpha = .5 * dim; g.fillStyle = a.color; g.fill();
        g.beginPath(); curve(hi.map(yOf)); g.globalAlpha = .95 * dim; g.strokeStyle = lift(a.color, .25); g.lineWidth = 1; g.stroke();
        base = hi;
      });
      g.restore();
      g.globalAlpha = 1;
      // now: the live edge breathes
      if (k >= 1) { const ny = yOf(base[cols - 1]); g.globalAlpha = .5 + .5 * Math.abs(Math.sin(t * 2)); g.fillStyle = '#7cc8ea'; g.beginPath(); g.arc(xs[cols - 1], ny, 2.2, 0, 7); g.fill(); g.globalAlpha = 1; }
    }

    function drawH3(k, t) {
      // one column per 15 minutes; one code character per agent at work, stacked in the list's order
      g.font = 'bold 8px Consolas, monospace'; g.textAlign = 'center'; g.textBaseline = 'middle';
      g.fillStyle = 'rgba(230,240,245,.05)';
      for (let r = 1; r <= most; r += 2) g.fillRect(X0, H - r * CH - 1, X1 - X0, 1);
      for (let c = 0; c < cols; c++) {
        const at = who.filter((a) => val.get(a)[c] > 0), x = colX(c + .5);
        at.forEach((a, i) => {
          // rain in: each character drops into place, column by column
          const delay = c * .022 + i * .03, u = Math.max(0, Math.min(1, (k * 1.6 - delay) / .35)), e = ease(u);
          if (u <= 0) return;
          const yT = H - 1 - (i + .5) * CH, y = yT - (1 - e) * 26;
          const live = c === cols - 1 && (a.state === 'work' || a.state === 'speak');
          const ch = live ? GL[Math.floor(t * 8 + i * 3) % GL.length] : glyph(val.get(a)[c]);
          const dim = (focus && focus !== a.name ? .14 : 1) * (hoverCol >= 0 && hoverCol !== c ? .35 : 1);
          g.globalAlpha = e * dim * (a.state === 'closed' ? .6 : 1);
          g.fillStyle = live ? BH[(Math.floor(t * 8) + i) % 5] : lift(a.color, .3);
          g.fillText(ch, x, y);
        });
      }
      g.globalAlpha = 1;
    }

    function frame(now) {
      if (!wrap.isConnected) return;
      if (!t0) t0 = now;
      const k = Math.min(1, (now - t0) / 900), t = now / 1000;
      g.clearRect(0, 0, W, H);
      if (ROWKIND) drawRows(ease(k), t); else if (kind === 'H2') drawH2(ease(k), t); else drawH3(k, t);
      // the cursor: in the row designs a bracket round the cell under the pointer; elsewhere a column line
      if (ROWKIND && hoverCol >= 0 && hoverRow >= 0) {
        let x0 = colX(hoverCol) - 1.5, x1 = colX(hoverCol + 1) + .5, y0 = hoverRow * ROW - .5, y1 = y0 + ROW + 1;
        const a = 3, hv = val.get(order[hoverRow])[hoverCol];
        if (kind === 'G3') {   // a square centred on the bead, sized to it (the user, round 12: the square sat off the bead)
          if (!(hv > 0)) { x1 = x0; }
          const cx = Math.round(colX(hoverCol + .5)), cy = Math.round(hoverRow * ROW + ROW / 2), half = Math.ceil(1.3 + 3.4 * Math.sqrt((hv || 0) / maxCell)) + 3;
          x0 = cx - half; x1 = cx + half + 1; y0 = cy - half; y1 = cy + half + 1;
        }
        g.fillStyle = '#eef2f4';
        if (x1 > x0) [[x0, y0, 1, 1], [x1 - 1, y0, -1, 1], [x0, y1 - 1, 1, -1], [x1 - 1, y1 - 1, -1, -1]].forEach(([x, y, sx, sy]) => { g.fillRect(sx > 0 ? x : x - a + 1, y, a, 1); g.fillRect(x, sy > 0 ? y : y - a + 1, 1, a); });
      } else if (!ROWKIND && hoverCol >= 0) {
        const x0 = colX(hoverCol), x1 = colX(hoverCol + 1);
        g.fillStyle = 'rgba(124,200,234,.10)'; g.fillRect(x0 - .5, 0, x1 - x0, H);
        g.fillStyle = 'rgba(124,200,234,.6)'; g.fillRect(Math.round((x0 + x1) / 2), 0, 1, H);
      }
      // H1 and H2 animate only while drawing in or hovered; H2's live dot and H3's live column keep going
      if (k < 1 || !['H1', 'G1', 'G2'].includes(kind) || hoverCol >= 0) requestAnimationFrame(frame); else idle = true;
    }
    let idle = false;
    const wake = () => { if (idle) { idle = false; requestAnimationFrame(frame); } };

    cv.addEventListener('mousemove', (e) => {
      const r = cv.getBoundingClientRect(), x = e.clientX - r.left;
      const c = Math.floor(((x - X0) / (X1 - X0)) * cols);
      hoverCol = c >= 0 && c < cols ? c : -1;
      hoverRow = ROWKIND ? Math.min(order.length - 1, Math.floor((e.clientY - r.top) / ROW)) : -1;
      if (ROWKIND) { tip(hoverRow >= 0 && hoverCol >= 0 ? order[hoverRow] : null, r); return wake(); }
      tag.classList.toggle('on', hoverCol >= 0);
      if (hoverCol >= 0) { tag.textContent = hhmm(DAY0 + hoverCol * stepMin); tag.style.left = Math.min(W - 16, Math.max(16, (colX(hoverCol) + colX(hoverCol + 1)) / 2)) + 'px'; }
      wake();
    });
    cv.addEventListener('mouseleave', () => { hoverCol = -1; hoverRow = -1; tag.classList.remove('on'); tip(null); wake(); });
    // a click opens the hour window (hourpop.js) for that agent and stretch; in H2 and H3 for the agent who wrote most
    cv.addEventListener('click', (e) => {
      if (hoverCol < 0 || !SB.hourPop) return;
      const r = cv.getBoundingClientRect(), y = e.clientY - r.top;
      let a = ROWKIND ? order[Math.floor(y / ROW)] : who.slice().sort((p, q) => val.get(q)[hoverCol] - val.get(p)[hoverCol])[0];
      if (!a || !(val.get(a)[hoverCol] > 0)) return;   // an empty cell opens nothing
      tip(null); openAt(a, hoverCol, r, ROWKIND ? Math.floor(y / ROW) * ROW : 0);
    });
    // The hover card: who the agent is and what it did in that stretch (its own summary line, or the user's request).
    // The hover card: who the agent is and what it did in that stretch (its own summary line, or the user's request).
    // Designs (SB.opts.Q, round 12, the user: way better, minimal): Q0 Card (the first one), Q1 Line (one pill over the
    // bead), Q2 Bracket (corner brackets, no box), Q3 Leader (beside the side bar, a hairline back to the bead).
    function tip(a, r) {
      const el = SB.chartTip || (SB.chartTip = Object.assign(document.createElement('div'), { className: 'ctip' }));
      const ln = SB.chartLead || (SB.chartLead = Object.assign(document.createElementNS('http://www.w3.org/2000/svg', 'svg'), {}));
      if (!el.isConnected) document.body.appendChild(el);
      if (!ln.isConnected) { ln.setAttribute('class', 'clead'); document.body.appendChild(ln); }
      const hide = () => { el.classList.remove('on'); ln.classList.remove('on'); };
      if (!a || hoverCol < 0) return hide();
      const v = val.get(a)[hoverCol], from = DAY0 + hoverCol * stepMin, to = from + stepMin, Q = SB.opts.Q || 'Q1';
      if (!(v > 0)) return hide();
      const key = a.name + from + Q;
      if (el.dataset.key !== key) {
        el.dataset.key = key;
        const L = a.log || { req: [], done: [] }, inW = ([m]) => m >= from && m < to;
        const said = L.done.filter(inW).at(-1), asked = L.req.filter(inW).at(-1);
        let writing = 0; for (let m = from; m < to; m += 5) if ((a.act[(m - ACT0) / 5] || 0) > 0) writing += 5;
        const line = said ? said[1] : asked ? 'You asked: ' + asked[1] : (a.doing || '').replace(/ · .*$/, '');
        const cut = (s, n) => (s.length > n ? s.slice(0, n).replace(/\s+\S*$/, '') + '…' : s);
        const tk = v >= 1e3 ? Math.round(v / 1e3) + 'k' : String(v), name = `<b style="color:${lift(a.color, .35)}">${esc(a.name)}</b>`;
        el.className = 'ctip ' + Q.toLowerCase();
        el.style.setProperty('--c', a.color);
        el.style.setProperty('--cl', lift(a.color, .35));
        if (Q === 'Q0') el.innerHTML = `<div class="th"><span class="tm"></span>${name}<small>${esc(a.version || '')}</small><span class="tw">${hhmm(from)}–${hhmm(to)}</span></div>
          <div class="tn"><span><b>${writing}m</b> writing</span><span><b>${tk}</b> tokens</span>${a.log ? `<span><b>${L.req.filter(inW).length}</b> asks</span>` : ''}</div>
          ${line ? `<div class="tl">${esc(cut(line, 120))}</div>` : ''}<div class="tc">click for the whole stretch</div>`;
        else if (Q === 'Q1') el.innerHTML = `<div class="th"><span class="tm"></span>${name}<span class="tw">${hhmm(from)}</span><span class="tk">${tk}</span></div>${line ? `<div class="tl">${esc(cut(line, 70))}</div>` : ''}<i class="caret"></i>`;
        else if (Q === 'Q2') el.innerHTML = `<div class="th"><span class="tm"></span>${name}<span class="tw">${hhmm(from)}–${hhmm(to)}</span></div>${line ? `<div class="tl">${esc(cut(line, 96))}</div>` : ''}
          <div class="tn">${writing}m · ${tk}${a.log && L.req.filter(inW).length ? ` · ${L.req.filter(inW).length} ask${L.req.filter(inW).length > 1 ? 's' : ''}` : ''}</div>`;
        else el.innerHTML = `<div class="th"><span class="tm"></span>${name}<span class="tw">${hhmm(from)}–${hhmm(to)}</span></div>${line ? `<div class="tl">${esc(cut(line, 140))}</div>` : ''}<div class="tn">${writing}m writing · ${tk} tokens</div>`;
        if (a.m && env.mascot) el.querySelector('.tm').appendChild(env.mascot(a.m, 1, 2));
        el.classList.remove('on'); ln.classList.remove('on'); void el.offsetWidth;
      }
      const bx = r.left + colX(hoverCol + .5), by = r.top + hoverRow * ROW + ROW / 2;
      const w = el.offsetWidth, h = el.offsetHeight;
      if (Q === 'Q3') {
        // beside the side bar, level with the bead; a hairline from the bead (a dot ends it there) to the card
        const side = document.querySelector('.sidebar').getBoundingClientRect(), left = side.right + 18, top = Math.max(26, Math.min(innerHeight - h - 8, by - 14));
        el.style.left = left + 'px'; el.style.top = top + 'px';
        const ty = Math.min(Math.max(by, top + 10), top + h - 10);
        ln.setAttribute('width', innerWidth); ln.setAttribute('height', innerHeight);
        const len = Math.hypot(left - bx, ty - by) + 4;
        ln.innerHTML = `<circle cx="${bx}" cy="${by}" r="2" fill="${lift(a.color, .35)}"/><path d="M${bx} ${by} H${(bx + left) / 2 + 20} L${left - 1} ${ty}" fill="none" stroke="${lift(a.color, .2)}" stroke-width="1" stroke-dasharray="${len + 40}" stroke-dashoffset="${len + 40}"/>`;
        ln.classList.add('on');
      } else {
        ln.classList.remove('on');
        const x = Q === 'Q1' ? bx - w / 2 : bx - 18;
        const sl = document.querySelector('.sidebar').getBoundingClientRect().left + 4;   // never over the activity bar
        el.style.left = Math.max(sl, Math.min(innerWidth - w - 6, x)) + 'px';
        el.style.top = (by - h - 12 > 24 ? by - h - 12 : by + 12) + 'px';
        el.classList.toggle('below', !(by - h - 12 > 24));
        if (Q === 'Q1') el.style.setProperty('--cx', `${Math.max(10, Math.min(w - 10, bx - parseFloat(el.style.left)))}px`);
      }
      requestAnimationFrame(() => el.classList.add('on'));
    }
    const openAt = (a, c, r, dy) => { const from = DAY0 + c * stepMin; SB.hourPop(a, from, from + stepMin, { left: r.left + colX(c), top: r.top + dy }, stepMin, env.mascot); };

    requestAnimationFrame(() => { size(); requestAnimationFrame(frame); });
    // ?hour=<name>@<h:mm> (for previews) opens that agent's stretch once drawn
    const hq = /[?&]hour=([^&@]+)@(\d+):(\d+)/.exec(location.search);
    // ?tip=<name>@<h:mm> (for previews) shows the hover card on that cell once drawn
    const tq = /[?&]tip=([^&@]+)@(\d+):(\d+)/.exec(location.search);
    if (tq && ROWKIND) setTimeout(() => { const a = who.find((x) => x.name === decodeURIComponent(tq[1])); if (!a) return;
      hoverCol = Math.floor((+tq[2] * 60 + +tq[3] - DAY0) / stepMin); hoverRow = order.indexOf(a); tip(a, cv.getBoundingClientRect()); wake(); }, 1300);
    if (hq) setTimeout(() => { const a = who.find((x) => x.name === decodeURIComponent(hq[1])); if (!a) return;
      const c = Math.floor((+hq[2] * 60 + +hq[3] - DAY0) / stepMin), r = cv.getBoundingClientRect(); openAt(a, c, r, order.indexOf(a) * ROW); }, 1200);
    return {
      el: wrap,
      focus(name) { focus = name; wake(); },
    };
  };
})();

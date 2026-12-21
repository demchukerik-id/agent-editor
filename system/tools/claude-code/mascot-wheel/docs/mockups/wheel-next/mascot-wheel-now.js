// Mascot wheel (Vane, 2026-11-25): press an agent's mascot, drag, and a wheel of four wedges opens around it:
// Voice (up), Color (right), Mascot (down), Name (left). Release on a wedge to open its picker, in the middle or
// with Esc to cancel. The approved design is docs/spec/wheel.html in the mascot-wheel project.
// Loaded by workbench.html (build/config.json renderer_scripts). This file only draws and handles input; the
// workbench side (99-mascot-wheel.patch, mascotWheel.contribution.ts) finds the press on a mascot, calls
// MascotWheel.open() and passes the agent (a promise) and an api that writes the real agent. No timers or animation frames run while nothing is open.
// No innerHTML anywhere: the workbench requires Trusted Types.
(() => {
  const COLORS = { olive: '#7A7F3A', straw: '#C8B06A', cherry: '#B04A5A', heather: '#9A88A8', steel: '#6E86A0', rose: '#C08A8A', sage: '#7FA08A', plum: '#7E4A6E', amber: '#C98E3A' };
  // pinned-buddy's mascots (plugin/hooks/sprites.ts): b body, d darker, l lighter, k ink, w stem; eyes [x, y]
  const MASCOTS = {"morel":{"rows":["....dd....","...dbbd...","..bbdbbb..",".dbbbbbbd.","ddbbbbbbdd","...bbbb..."],"eyes":[[3,3],[6,3]]},"inkcap":{"rows":[".....bbbb.....","...bbbbbbbb...",".bbbbbbbbbbbb.","bbbbbbbbbbbbbb","k.k.k.ll.k.k.k","......ll......"],"eyes":[[5,2],[8,2]]},"puff":{"rows":["....bbbbbb....",".bbbbbbbbdbbb.","bbbbbbbbbbbbbb","bbbbbbbbbbbbbb",".bbbbbbbbbbbb.","....bbbbbb...."],"eyes":[[5,3],[8,3]]},"chanty":{"rows":[".bbb...bbb...bbb.","bbbbbbbbbbbbbbbbb","...bbbbbbbbbbb...",".....bbbbbbb.....",".......bbb.......","........b........"],"eyes":[[7,2],[9,2]]},"enoki":{"rows":["......bbbbbb......",".bbb..bbbbbb..bbb.","..w.....ww.....w..","...wbb..ww..bbw...","....w.w.ww.w.w....",".....wwwwwwww....."],"eyes":[[7,1],[10,1]]},"deathcap":{"rows":["...bbbbbb...",".bbbbbbbbbb.","bbbbbbbbbbbb","....wwww....","..wwwwwwww..","...wwwwww..."],"eyes":[[4,1],[7,1]]},"parasol":{"rows":["..bbbdbbbbbdbb..","bbbbbbbbbbbbbbbb",".....wwwwww.....","....wwwwwwww....","......wwww......","......wwww......"],"eyes":[[6,2],[9,2]]},"chicken":{"rows":["....................","......bbbbbbbbbbbb..","..bbbbbbbbbbbbbbbbbb","..ddddbbbbbbbbdddd..","bbbbbbbbbbbbbbbbbb..","..dddddddddddddd...."],"eyes":[[8,2],[11,2]]},"sakura":{"rows":["...llbbbb...",".llbbbbbbbd.","lbbbbbbbbbdd",".bbdbbbbddd.",".....kk.....","....kkkk...."],"eyes":[[4,2],[7,2]]}};
  const STEM = 'rgb(203,187,166)', INK = '#17161c';
  const shade = (hex, k) => '#' + hex.slice(1).match(/../g).map(c => Math.min(255, Math.round(parseInt(c, 16) * k)).toString(16).padStart(2, '0')).join('');

  // Wheel geometry and icons, as in the spec.
  // Sizes (Erik, 2026-11-25: smaller than the spec's 54/124, the mascot in the middle, a clean ground under it).
  const SLOTS = ['voice', 'color', 'mascot', 'name'], START = -90, SEG = 90, DEAD = 26, R0 = 40, R1 = 92, ARC = (R0 + R1) / 2;
  const ICON = {
    voice: ['.....1.....', '....11..1..', '1111.1...1.', '1111.1.1..1', '1111.1.1..1', '1111.1...1.', '....11..1..', '.....1.....'],
    color: ['...1111....', '..1....1...', '.1.2..3.1..', '1.......11.', '1.4..11...1', '1...1..1..1', '.1..1111.1.', '..111..11..'],
    mascot: ['...11111...', '..1111111..', '.111111111.', '.11.111.11.', '.11111111..', '..1111111..', '...1...1...', '...........'],
    name: ['1111111....', '1.....11...', '1.111..11..', '1.......11.', '1.11111.1..', '1......1...', '1111111....', '...........'],
  };
  const HUE = { 2: '#ff8f7a', 3: '#7ab8ff', 4: '#ffd36a' };
  const RAMP = ' .:-=+*#';
  const GLYPHS = '.:-=+*#%@<>/\\|{}[]()$&?!';
  const EASE = 'cubic-bezier(.2,.8,.2,1)';
  const GROUND = 'rgb(20,21,25)';   // the spec's panel colour: under the ring, the label and the preview, so no text shows through

  const CSS = `
    .mw-root { position: fixed; inset: 0; z-index: 2600; pointer-events: none; font-family: var(--mw-font, monospace); }
    .mw-wheel { position: fixed; opacity: 0; transition: opacity .12s ease; }
    .mw-wheel.show { opacity: 1; }
    .mw-ai { position: fixed; display: grid; place-items: center; width: 28px; height: 24px; margin: -12px 0 0 -14px; cursor: pointer; pointer-events: auto; opacity: 0;
      transition: left .26s ${EASE}, top .26s ${EASE}, opacity .2s, transform .26s; }
    /* mascot items fit the ring's band (R0..R1) with room to spare, focus and glow included */
    .mw-ai.v { width: 40px; height: 18px; margin: -9px 0 0 -20px; }
    .mw-ai canvas { display: block; }
    .mw-ai.v canvas { width: 100%; height: 100%; }
    .mw-ai.focus { transform: scale(1.18); filter: drop-shadow(0 0 7px var(--glow, transparent)); }
    .mw-cover { position: fixed; border-radius: 50%; display: grid; place-items: center; }
    .mw-tag { position: fixed; pointer-events: auto; line-height: 1.35; white-space: nowrap; padding: 2px 8px 6px 2px; }
    .mw-tag .ed { font: inherit; color: #f4f1ec; background: transparent; border: 0; outline: 0; padding: 0; caret-color: var(--mw-k); }
    .mw-tag .ed.nm { color: var(--mw-k); font-weight: 700; } .mw-tag .ed.sub { width: 40ch; color: var(--vscode-terminal-foreground, #c9cbd1); }
    .mw-tag .fld { position: relative; display: inline-block; }
    .mw-tag .rule { position: absolute; left: 0; right: 0; top: 100%; height: 9px; font-size: 9px; line-height: 9px; color: #4a4a55; overflow: hidden; white-space: pre; pointer-events: none; }
    .mw-tag .fld.on .rule { color: var(--mw-k); }
    .mw-tag .roll { font: inherit; font-size: .85em; color: #6c6e78; background: none; border: 0; padding: 0 0 0 6px; cursor: pointer; }
    .mw-tag .roll:hover { color: #f4f1ec; } .mw-tag .roll.spin { color: var(--mw-k); }
    .mw-tag .vtok { color: #6c6e78; outline: 0; user-select: none; margin-left: 6px; }
    .mw-tag .vtok .ar { cursor: pointer; padding: 0 3px; opacity: .45; } .mw-tag .vtok .ar:hover { opacity: 1; color: var(--mw-k); }
    .mw-tag .vtok .vv { display: inline-block; min-width: 2.2ch; text-align: center; color: var(--vscode-terminal-foreground, #c9cbd1); }
    .mw-tag .vtok.gone .vv { opacity: .4; } .mw-tag .vtok:focus .vv { color: #f4f1ec; }
    .mw-tag .subrow { display: block; margin-top: .5em; }
    .mw-tag .hint { display: block; margin-top: .7em; font-size: .8em; color: #6c6e78; }
    .mw-msg { position: fixed; transform: translateX(-50%); font-size: 11px; color: #f4f1ec; background: rgba(20,21,25,.92); border: 1px solid #3a3b43;
      border-radius: 4px; padding: 3px 8px; white-space: nowrap; }`;

  const el = (tag, cls, props) => Object.assign(document.createElement(tag), cls ? { className: cls } : {}, props || {});
  const shuffled = a => { const b = a.slice(); for (let i = b.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [b[i], b[j]] = [b[j], b[i]]; } return b; };
  const hexOf = name => COLORS[name] || '#9c8f84';

  // A sprite into a 2d context: pixel (x, y) at ((x0 + x) * px, (y0 + y) * py), in device pixels.
  function sprite(g, name, hex, px, py, x0 = 0, y0 = 0) {
    const m = MASCOTS[name] || MASCOTS.puff;
    const fill = c => c === 'd' ? shade(hex, .82) : c === 'l' ? shade(hex, 1.18) : c === 'k' ? INK : c === 'w' ? STEM : hex;
    const dot = (x, y, f) => { g.fillStyle = f; g.fillRect(Math.floor((x0 + x) * px), Math.floor((y0 + y) * py), Math.ceil(px), Math.ceil(py)); };
    m.rows.forEach((row, y) => [...row].forEach((c, x) => { if (c !== '.') dot(x, y, fill(c)); }));
    for (const [x, y] of m.eyes) dot(x, y, INK);
  }
  // The lit part of a sprite (its rows carry blank columns and rows): x0, y0 and its size in sprite pixels.
  function lit(name) {
    const m = MASCOTS[name] || MASCOTS.puff, xs = [], ys = [];
    m.rows.forEach((row, y) => [...row].forEach((c, x) => { if (c !== '.') xs.push(x), ys.push(y); }));
    const x0 = Math.min(...xs), y0 = Math.min(...ys);
    return { x0, y0, w: Math.max(...xs) - x0 + 1, h: Math.max(...ys) - y0 + 1 };
  }
  // The largest pixel size, at most `max` css px, that fits the lit part in a box
  // (w x h css px) or, with `r`, in a circle of radius r. Pixels are twice as tall as wide (the strip's quarter blocks).
  function fitPx(name, { w = Infinity, h = Infinity, r = Infinity, max = 2 }) {
    const b = lit(name);
    const px = Math.min(max, w / b.w, h / (b.h * 2), r / Math.hypot(b.w / 2, b.h));
    return px;   // not rounded to whole device pixels: at 1x that halves every sprite wider than 14
  }
  // The lit part of a mascot on its own canvas, each pixel `px` css px wide and twice as tall: centred by what is
  // drawn, not by the sprite's blank margins.
  function paintMascot(canvas, name, hex, px, dpr = devicePixelRatio || 1) {
    const b = lit(name), d = px * dpr;
    canvas.width = Math.ceil(b.w * d); canvas.height = Math.ceil(b.h * 2 * d);
    canvas.style.width = canvas.width / dpr + 'px'; canvas.style.height = canvas.height / dpr + 'px';
    sprite(canvas.getContext('2d'), name, hex, d, 2 * d, -b.x0, -b.y0);
  }

  const ITEM = { w: 28, h: 24 };   // a picker item's box (.mw-ai)
  let cur = null;   // the open session: one at a time

  function open(o) {
    cur?.close(true);
    const doc = o.doc || document, win = doc.defaultView || window;
    const host = doc.querySelector('.monaco-workbench') || doc.body, focused = doc.activeElement;   // focus goes back there on close
    if (!doc.getElementById('mascot-wheel-css')) doc.head.append(el('style', '', { id: 'mascot-wheel-css', textContent: CSS }));
    const root = el('div', 'mw-root');
    root.style.setProperty('--mw-font', o.font || 'monospace');
    host.append(root);
    // The agent arrives a moment after the wheel opens (one WSL call): the wheel is grey until then, and a picker or
    // the label waits for it. A failed load says why and closes.
    const agent = { name: '', version: '', subline: '', color: '', mascot: 'puff', names: [], sublines: [] };
    const k = () => hexOf(agent.color);
    const ready = Promise.resolve(o.agent).then(a => {
      if (!a || a.ok === false) throw new Error(a?.error || 'no agent here');
      Object.assign(agent, a); root.style.setProperty('--mw-k', k()); if (dragging) drawWheel(); if (!s.closed && s.ring) cover(agent.mascot, agent.color);
    }).catch(e => { if (!s.closed) { note(String(e.message || e)); setTimeout(close, 2600); } throw e; });
    ready.catch(() => { });
    root.style.setProperty('--mw-k', k());
    const { x: cx, y: cy } = o;
    const listeners = [];
    const on = (t, type, fn, opts = true) => { t.addEventListener(type, fn, opts); listeners.push(() => t.removeEventListener(type, fn, opts)); };
    const s = { closed: false, picker: null, renaming: null, cover: null, ring: true };

    // ---------- the wheel ----------
    const size = (R1 + 30) * 2, wheel = el('canvas', 'mw-wheel'), dpr = win.devicePixelRatio || 1;
    wheel.width = wheel.height = size * dpr;
    Object.assign(wheel.style, { width: size + 'px', height: size + 'px', left: cx - size / 2 + 'px', top: cy - size / 2 + 'px' });
    root.append(wheel);
    let sel = -1;
    const polar = (r, d) => [size / 2 + r * Math.cos(d * Math.PI / 180), size / 2 + r * Math.sin(d * Math.PI / 180)];
    // The ring: an opaque band in the terminal's own background, so no text shows through, around a clear middle
    // where the agent's mascot stays visible. Plain (no wedges) behind a picker's three items.
    function drawWheel(plain = false) {
      const g = wheel.getContext('2d'), c = k(), m = size / 2;
      g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, size, size);
      g.beginPath(); g.arc(m, m, R1 + 1, 0, Math.PI * 2); g.arc(m, m, R0 - 1, 0, Math.PI * 2, true);
      g.fillStyle = GROUND; g.fill();
      g.strokeStyle = plain ? c : '#2f3037'; g.globalAlpha = plain ? .38 : 1; g.lineWidth = 1;
      for (const r of [R1 + 1, R0 - 1]) { g.beginPath(); g.arc(m, m, r, 0, Math.PI * 2); g.stroke(); }
      g.globalAlpha = 1;
      if (plain) return;
      SLOTS.forEach((id, i) => {
        const a = START + i * SEG, isOn = i === sel, a0 = (a - SEG / 2 + 2.2) * Math.PI / 180, a1 = (a + SEG / 2 - 2.2) * Math.PI / 180;
        g.beginPath(); g.arc(size / 2, size / 2, R1, a0, a1); g.arc(size / 2, size / 2, R0, a1, a0, true); g.closePath();
        if (isOn) { g.fillStyle = c + '22'; g.fill(); }
        g.globalAlpha = isOn ? 1 : .38; g.strokeStyle = c; g.lineWidth = isOn ? 1.4 : 1; g.stroke(); g.globalAlpha = 1;
        const [x, y] = polar(ARC, a), rows = ICON[id], P = isOn ? 2.4 : 2, w = rows[0].length, h = rows.length;
        g.shadowBlur = isOn ? 6 : 0; g.shadowColor = c;
        rows.forEach((row, yy) => [...row].forEach((ch, xx) => {
          if (ch === '.' || (id === 'voice' && !isOn && xx >= 9)) return;   // the speaker's outer wave only when chosen
          g.fillStyle = HUE[ch] || (isOn ? '#f4f1ec' : '#bdb6c7');
          g.fillRect(x + (xx - w / 2) * P, y + (yy - h / 2) * P, P - .5, P - .5);
        }));
        g.shadowBlur = 0;
      });
    }
    drawWheel();
    win.requestAnimationFrame(() => wheel.classList.add('show'));
    let dragging = true;
    on(win, 'pointermove', e => {
      if (!dragging) return;
      const dx = e.clientX - cx, dy = e.clientY - cy;
      const i = Math.hypot(dx, dy) > DEAD ? Math.round(((Math.atan2(dy, dx) * 180 / Math.PI - START + 360) % 360) / SEG) % 4 : -1;
      if (i !== sel) { sel = i; drawWheel(); }
    });
    on(win, 'pointerup', e => { if (dragging) { e.preventDefault(); e.stopPropagation(); release(sel); } });
    on(win, 'pointercancel', () => { if (dragging) release(-1); });
    function release(i) {
      dragging = false;
      if (SLOTS[i] && SLOTS[i] !== 'name') { sel = -1; drawWheel(true); }   // stays as the picker's ground
      else { wheel.classList.remove('show'); setTimeout(() => wheel.remove(), 150); s.cover?.remove(); s.ring = false; }   // the rename shows the real mascot
      // the browser's own click follows this release on whatever lies under both press and release: not for the wheel
      const t = Date.now();
      on(win, 'click', e => { if (Date.now() - t < 400) { e.preventDefault(); e.stopPropagation(); } });
      const id = SLOTS[i];
      if (!id) return close();
      const wait = setTimeout(() => note('loading…'), 150);
      ready.then(() => { clearTimeout(wait); s.msg?.remove(); if (!s.closed) id === 'name' ? openRename() : openPicker(id); }, () => clearTimeout(wait));
    }

    // ---------- the mascot in the middle ----------
    // A disc under the ring's hole hides the real mascot and shows the agent's (or the previewed) mascot centred
    // and sized to fit the hole: no wider sprite (chicken, enoki) spills over the ring. At most the size the
    // terminal draws it (half a cell per pixel), so a small one is never blown up.
    function cover(mascot, color) {
      if (!s.cover) { s.cover = el('div', 'mw-cover'); s.cover.append(el('canvas')); root.prepend(s.cover); }   // under the ring
      const R = R0 - 1, cell = o.grid && o.mascotRect ? o.mascotRect.width / o.grid.cols : 8;
      Object.assign(s.cover.style, { left: cx - R + 'px', top: cy - R + 'px', width: 2 * R + 'px', height: 2 * R + 'px', background: GROUND });
      paintMascot(s.cover.firstChild, mascot, hexOf(color), fitPx(mascot, { r: R - 8, max: cell / 2 }), dpr);
    }
    
    // ---------- pickers: three on an arc under the mascot, the middle one in focus ----------
    async function openPicker(kind) {
      let list;
      if (kind !== 'voice') list = Object.keys(kind === 'color' ? COLORS : MASCOTS).map(n => ({ key: n }));
      else {
        const pool = await o.api.voices().catch(e => String(e.message || e));
        if (s.closed) return;
        if (!Array.isArray(pool) || !pool.length) return note(Array.isArray(pool) ? 'no voices available' : pool), setTimeout(close, 2600);
        list = shuffled(pool).map(v => ({ key: v.id, ...v }));   // a fresh order every time
      }
      const p = s.picker = { kind, list, focus: Math.max(0, list.findIndex(x => x.key === agent[kind])), els: [], wheel: 0 };
      list.forEach((it, i) => {
        const d = el('div', 'mw-ai' + (kind === 'voice' ? ' v' : ''));
        d.style.setProperty('--glow', kind === 'color' ? hexOf(it.key) : kind === 'mascot' ? k() : '#ffb070');
        const c = el('canvas');
        if (kind === 'color') paintMascot(c, agent.mascot, hexOf(it.key), fitPx(agent.mascot, ITEM), dpr);
        else if (kind === 'mascot') paintMascot(c, it.key, k(), fitPx(it.key, ITEM), dpr);
        else { c.width = 80; c.height = 36; }
        d.append(c);
        d.addEventListener('pointerdown', e => { e.preventDefault(); e.stopPropagation(); });
        d.addEventListener('click', e => { e.stopPropagation(); i === p.focus ? choose() : setFocus(i, true); });
        d.style.left = cx + 'px'; d.style.top = cy + 'px';   // flies out from the mascot
        p.els.push(d); root.append(d);
      });
      win.requestAnimationFrame(() => setFocus(p.focus, false));   // nothing plays until the list moves
    }
    function place() {
      const p = s.picker, n = p.list.length, R = ARC, STEP = 50;   // on the ring's lower half
      p.els.forEach((d, i) => {
        let off = i - p.focus; off = ((off % n) + n + Math.floor(n / 2)) % n - Math.floor(n / 2);
        const near = Math.abs(off) <= 1;
        // only the three in view and their two waiting neighbours are touched: 700 voices stay cheap
        if (Math.abs(off) > 2 && d.style.opacity === '0') return;
        const a = (90 - Math.max(-2, Math.min(2, off)) * STEP) * Math.PI / 180;
        d.style.left = cx + R * Math.cos(a) + 'px'; d.style.top = cy + R * Math.sin(a) + 'px';
        d.style.opacity = near ? (off === 0 ? 1 : .55) : 0;
        d.style.pointerEvents = near ? 'auto' : 'none';
        d.classList.toggle('focus', off === 0);
        if (p.kind === 'voice' && near) drawVoice(i);
      });
    }
    function setFocus(i, preview) {
      const p = s.picker;
      if (!p) return;
      p.focus = i; place();
      if (!preview) return;
      const it = p.list[i];
      if (p.kind === 'color') cover(agent.mascot, it.key);
      else if (p.kind === 'mascot') cover(it.key, agent.color);
      else playClip(it);
    }
    async function choose() {
      const p = s.picker;
      if (!p) return;
      const it = p.list[p.focus], kind = p.kind;
      closePicker();
      if (kind !== 'voice' && it.key === agent[kind]) return close();   // already this one: nothing to write
      await apply(kind === 'voice' ? { voice: { id: it.id, name: it.name } } : { [kind]: it.key });
    }
    function closePicker() {
      const p = s.picker;
      if (!p) return;
      s.picker = null; stopClip();
      p.els.forEach(d => { d.style.opacity = 0; d.style.left = cx + 'px'; d.style.top = cy + 'px'; setTimeout(() => d.remove(), 260); });
      wheel.classList.remove('show');
    }

    // ---------- voice: the real ElevenLabs preview, half of it, with the ramp line pulsing to it ----------
    const audio = { ctx: null, an: null, src: null, freq: null, playing: null, raf: 0 };
    const buffers = new Map();   // the last few decoded clips (a few MB each), this open only
    async function playClip(it) {
      stopClip();
      clearTimeout(audio.wait);   // passing through the list fetches nothing: only a voice that stays 150 ms in the middle
      await new Promise(r => { audio.wait = setTimeout(r, 150); });
      const here = () => s.picker?.kind === 'voice' && s.picker.list[s.picker.focus].id === it.id;
      if (!here()) return;
      const A = audio;
      A.ctx ||= new AudioContext();
      if (!A.an) { A.an = A.ctx.createAnalyser(); A.an.fftSize = 256; A.an.smoothingTimeConstant = .72; A.an.connect(A.ctx.destination); A.freq = new Uint8Array(A.an.frequencyBinCount); }
      if (!buffers.has(it.id)) {
        let b = null;
        try {
          const data = await (await fetch(it.prev)).arrayBuffer();
          if (!here()) return;   // moved on while it loaded
          b = await A.ctx.decodeAudioData(data);
        } catch { note('this preview is unavailable'); }
        buffers.set(it.id, b);
        if (buffers.size > 3) buffers.delete(buffers.keys().next().value);
      }
      const b = buffers.get(it.id);
      if (!b || !here()) return;
      stopClip();
      const dur = b.duration / 2, g = A.ctx.createGain(), t0 = A.ctx.currentTime;
      g.gain.setValueAtTime(1, t0 + Math.max(0, dur - .25)); g.gain.linearRampToValueAtTime(0, t0 + dur); g.connect(A.an);
      A.src = A.ctx.createBufferSource(); A.src.buffer = b; A.src.connect(g); A.src.start(t0, 0, dur);
      A.playing = it.id;
      A.src.onended = () => { if (A.playing === it.id) { A.playing = null; redrawVoices(); } };
      const loop = () => { if (!A.playing || !s.picker) { A.raf = 0; return; } redrawVoices(); A.raf = win.requestAnimationFrame(loop); };
      if (!A.raf) A.raf = win.requestAnimationFrame(loop);
    }
    function stopClip() { try { audio.src?.stop(); } catch { } audio.src = null; audio.playing = null; }
    const redrawVoices = () => { const p = s.picker; if (p?.kind === 'voice') [-1, 0, 1].forEach(d => drawVoice((p.focus + d + p.list.length) % p.list.length)); };
    const seedOf = id => { let h = 7; for (const ch of id) h = (h * 31 + ch.charCodeAt(0)) >>> 0; return h; };
    function liveBins(n) {   // n bands, log-spaced over the speech range, 0..1
      audio.an.getByteFrequencyData(audio.freq);
      return Array.from({ length: n }, (_, b) => {
        const lo = Math.round(Math.pow(48, b / n)), hi = Math.max(lo + 1, Math.round(Math.pow(48, (b + 1) / n)));
        let m = 0; for (let j = lo; j < hi; j++) m = Math.max(m, audio.freq[j]);
        return Math.min(1, Math.pow(m / 235, 1.4) * 1.15);
      });
    }
    function heat(h, a) {   // violet -> orange -> white-hot
      h = Math.max(0, Math.min(1, h));
      const st = [[126, 110, 158], [255, 150, 80], [255, 238, 218]], q = h < .6 ? h / .6 : (h - .6) / .4, [x, y] = h < .6 ? [st[0], st[1]] : [st[1], st[2]];
      return `rgba(${x.map((v, j) => Math.round(v + (y[j] - v) * q)).join(',')},${a})`;
    }
    function drawVoice(i) {
      const p = s.picker, it = p.list[i], c = p.els[i].firstChild, g = c.getContext('2d'), w = 40, h = 18;
      const live = audio.playing === it.id && audio.an, focus = i === p.focus, seed = seedOf(it.id);
      const bins = live ? liveBins(7) : Array.from({ length: 7 }, (_, j) => .12 + .38 * (((seed >> (j * 3)) & 7) / 7));
      g.setTransform(2, 0, 0, 2, 0, 0); g.clearRect(0, 0, w, h); g.textAlign = 'center'; g.textBaseline = 'middle';
      g.shadowBlur = live ? 6 : 0; g.shadowColor = '#ff9a50';
      g.font = `700 ${(h * .62).toFixed(1)}px Consolas, monospace`;
      bins.forEach((lv, j) => {
        g.fillStyle = live ? heat(.45 + .55 * lv, .55 + .45 * lv) : focus ? 'rgba(236,230,242,.95)' : 'rgba(170,165,182,.75)';
        g.fillText(RAMP[Math.max(1, Math.min(RAMP.length - 1, Math.round(lv * (RAMP.length - 1))))], w * (j + .5) / 7, h / 2);
      });
    }

    // ---------- Name: the label becomes editable in place ----------
    function openRename() {
      const r = o.labelRect || { left: cx + R1 / 2, top: cy - 20 };
      const tag = el('div', 'mw-tag');
      Object.assign(tag.style, { left: r.left - 2 + 'px', top: r.top - 2 + 'px', background: GROUND, fontSize: (o.fontSize || 13) + 'px' });
      const fld = (cls, val, max) => {
        const w = el('span', 'fld'), i = el('input', 'ed ' + cls, { value: val, maxLength: max, spellcheck: false }), rule = el('span', 'rule');
        w.append(i, rule); return { w, i, rule };
      };
      const n = fld('nm', agent.name, 14), sb = fld('sub', agent.subline, 44);
      const rollN = el('button', 'roll', { textContent: '[~]', title: 'roll a free name', tabIndex: -1 });
      const rollS = el('button', 'roll', { textContent: '[~]', title: 'roll a subline from what this agent worked on', tabIndex: -1 });
      // the version: whole numbers; ‹ on v1 removes it, › brings it back; scroll, arrows and digits work too
      let vtouched = false, ver = /(\d+)/.test(agent.version || '') ? +/(\d+)/.exec(agent.version)[1] : null;
      const vt = el('span', 'vtok', { tabIndex: 0 }), down = el('span', 'ar', { textContent: '‹', title: 'down · on v1 removes it' }), vv = el('span', 'vv'), up = el('span', 'ar', { textContent: '›', title: 'up' });
      vt.append(down, vv, up);
      let vrun = 0;
      const vdraw = flick => {
        vt.classList.toggle('gone', ver === null);
        const txt = ver === null ? '—' : 'v' + ver, run = ++vrun;
        if (!flick || ver === null) { vv.textContent = txt; return; }
        const t0 = performance.now();
        const step = () => { if (run !== vrun) return; const q = (performance.now() - t0) / 40; vv.textContent = q > 3 ? txt : 'v' + GLYPHS[(Math.random() * GLYPHS.length) | 0]; if (q <= 3) win.requestAnimationFrame(step); };
        step();
      };
      const bump = d => { vtouched = true; ver = ver === null ? (d > 0 ? 1 : null) : ver + d < 1 ? null : ver + d; vdraw(true); };
      for (const [a, d] of [[down, -1], [up, 1]]) { a.onmousedown = e => e.preventDefault(); a.onclick = () => bump(d); }
      vt.addEventListener('wheel', e => { e.preventDefault(); e.stopPropagation(); bump(e.deltaY < 0 ? 1 : -1); }, { passive: false });
      vt.onkeydown = e => {
        const d = { ArrowUp: 1, ArrowRight: 1, ArrowDown: -1, ArrowLeft: -1 }[e.key];
        if (d) { e.preventDefault(); bump(d); }
        else if (e.key === 'Backspace' || e.key === 'Delete') { e.preventDefault(); vtouched = true; ver = null; vdraw(); }
        else if (/^[0-9]$/.test(e.key)) { vtouched = true; ver = +e.key || null; vdraw(true); }
      };
      vdraw();
      const row = el('span', 'subrow'); row.append(sb.w, rollS);
      tag.append(n.w, rollN, vt, row, el('span', 'hint', { textContent: 'Enter saves · Esc cancels' }));
      root.append(tag);
      tag.addEventListener('keydown', e => {
        e.stopPropagation();   // typing stays here: not the terminal, not keybindings
        if (e.key === 'Tab') {   // and so does focus: Tab goes round name, version, subline
          e.preventDefault();
          const order = [n.i, vt, sb.i], at = order.indexOf(doc.activeElement);
          order[(at + (e.shiftKey ? -1 : 1) + order.length) % order.length].focus();
        }
      });
      for (const b of [rollN, rollS]) b.onmousedown = e => e.preventDefault();
      const fit = () => { n.i.style.width = (Math.max(2, n.i.value.length) + .5) + 'ch'; };
      n.i.addEventListener('input', fit); fit();
      const R = s.renaming = { tag, raf: 0 };
      // a rolled value decodes in: glyph noise settling left to right
      const decode = (f, text, btn) => {
        const t0 = performance.now(); btn.classList.add('spin'); f.target = text;   // what Enter saves while it still decodes
        const step = () => {
          const q = (performance.now() - t0) / 38;
          f.i.value = [...text].map((c, j) => j < q - 4 ? c : c === ' ' ? ' ' : GLYPHS[(Math.random() * GLYPHS.length) | 0]).join('');
          if (f === n) fit();
          if (q - 4 < text.length && s.renaming === R) win.requestAnimationFrame(step);
          else { f.i.value = text; f.target = null; if (f === n) fit(); btn.classList.remove('spin'); f.i.focus(); }
        };
        step();
      };
      const roller = (list, f, btn) => {
        let i = 0;
        btn.onclick = () => list.length ? decode(f, list[i++ % list.length], btn) : note('nothing to roll');
      };
      roller(agent.names || [], n, rollN);
      roller(agent.sublines || [], sb, rollS);
      // the ASCII rules under the fields: quiet at rest, a ripple through the one being typed in
      let last = 0;
      const ripple = now => {
        if (s.renaming !== R) return;
        for (const f of [n, sb]) {
          const act = doc.activeElement === f.i, cols = Math.max(4, Math.round(f.w.getBoundingClientRect().width / 5.4)), speed = act ? (now - last < 400 ? 14 : 4) : 0;
          f.w.classList.toggle('on', act);
          f.rule.textContent = Array.from({ length: cols }, (_, c) => act ? RAMP[1 + Math.round((Math.sin(c * .7 - now / 1000 * speed) * .5 + .5) * 3)] : '-').join('');
        }
        R.raf = win.requestAnimationFrame(ripple);
      };
      for (const f of [n, sb]) f.i.addEventListener('input', () => { last = performance.now(); });
      R.raf = win.requestAnimationFrame(ripple);
      setTimeout(() => { n.i.focus(); n.i.select(); });
      R.focus = () => n.i.focus();
      R.save = () => {
        const val = f => (f.target ?? f.i.value).trim();
        const change = {}, name = val(n), sub = val(sb), v = ver === null ? '' : 'v' + ver;
        if (!name) return note('the name cannot be empty');
        if (name && name !== agent.name) change.name = name;
        if (sub !== agent.subline) change.subline = sub;
        if (vtouched && v !== (agent.version || '')) change.version = v;   // an untouched v1.0 stays as it is
        endRename();
        if (Object.keys(change).length) apply(change); else close();
      };
    }
    function endRename() { const R = s.renaming; if (!R) return; s.renaming = null; win.cancelAnimationFrame(R.raf); R.tag.remove(); }

    // ---------- apply, messages, keys, closing ----------
    async function apply(change) {
      s.applying = true;
      const wait = setTimeout(() => note('saving…'), 300);
      let res;
      try { res = await o.api.apply(change); } catch (e) { res = { ok: false, error: String(e && e.message || e) }; }
      clearTimeout(wait); s.msg?.remove(); s.applying = false;
      const ok = !(res && res.ok === false);
      if (ok) { Object.assign(agent, change); s.applied = true; } else note(res.error || 'could not apply');
      setTimeout(close, ok ? 650 : 2600);   // the terminal redraws the strip a moment after the write
    }
    function note(text) {
      s.msg?.remove();
      const m = s.msg = el('div', 'mw-msg', { textContent: text });
      Object.assign(m.style, { left: cx + 'px', top: cy + R1 + 10 + 'px' });   // under the ring
      root.append(m);
    }
    on(win, 'keydown', e => {
      if (s.applying) return;   // a write is running: the window is the user's again, the answer comes as a note
      if (s.renaming) {
        if (!s.renaming.tag.contains(e.target)) { e.preventDefault(); e.stopPropagation(); s.renaming.focus(); return; }
        if (e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); s.renaming.save(); }
        else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(); }
        return;
      }
      // while the wheel is open nothing reaches the terminal behind it (focus stays there: the press was held back)
      e.preventDefault(); e.stopPropagation();
      if (e.key === 'Escape') { if (dragging) { dragging = false; release(-1); } else close(); return; }
      const p = s.picker;
      if (!p) return;
      const mv = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (mv) setFocus((p.focus + mv + p.list.length) % p.list.length, true);
      else if (e.key === 'Enter') choose();
    });
    on(win, 'wheel', e => {
      if (s.applying || s.renaming?.tag.contains(e.target)) return;   // the version takes scrolls itself
      e.preventDefault(); e.stopPropagation();   // no scrolling behind the open wheel
      const p = s.picker;
      if (!p) return;
      // a mouse notch is one step; a trackpad's many small deltas add up to one step per 50 px
      p.wheel += e.deltaY || e.deltaX;
      if (Math.abs(p.wheel) < 50 && e.deltaMode === 0 && Math.abs(e.deltaY || e.deltaX) < 50) return;
      const d = Math.sign(p.wheel); p.wheel = 0;
      setFocus((p.focus + d + p.list.length) % p.list.length, true);
    }, { capture: true, passive: false });
    // A press outside the picker or the label cancels and lets the press through.
    on(win, 'pointerdown', e => {
      if (dragging || s.applying || s.renaming?.tag.contains(e.target) || s.picker?.els.some(d => d.contains(e.target))) return;
      close();
    });

    function close(now) {
      if (s.closed) return;
      if (s.applying) return;   // the write cannot be taken back: apply closes once it has the answer (and shows a failure)
      s.closed = true;
      if (cur === api) cur = null;
      listeners.forEach(f => f());
      endRename(); stopClip();
      if (audio.raf) win.cancelAnimationFrame(audio.raf);
      audio.ctx?.close();
      closePicker();
      if (!s.applied) s.cover?.remove();   // a cancelled preview goes at once; an applied one stays until the strip has redrawn
      if (focused?.isConnected && (!doc.activeElement || doc.activeElement === doc.body || root.contains(doc.activeElement))) focused.focus();
      if (now) root.remove(); else setTimeout(() => root.remove(), 300);
    }
    const api = { close };
    cur = api;
    return api;
  }

  window.MascotWheel = { open, isOpen: () => !!cur, COLORS, paintMascot };
})();

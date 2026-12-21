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
  const SETTLE = 'cubic-bezier(.22,1,.36,1)';   // fast out, long soft landing
  const GROUND = 'rgb(20,21,25)';   // the spec's panel colour: under the ring, the label and the preview, so no text shows through

  const CSS = `
    .mw-root { position: fixed; inset: 0; z-index: 2600; pointer-events: none; font-family: var(--mw-font, monospace); }
    /* One motion for everything: things grow out of the mascot and settle (ease-out), and go back into it. */
    .mw-dial { position: fixed; pointer-events: none; }
    .mw-dial.out { opacity: 0; transform: scale(.92); transition: opacity .2s ease, transform .24s ease-in; }
    .mw-dial.out.burst { transform: scale(1.35); transition: opacity .42s cubic-bezier(.4,0,.6,1), transform .6s cubic-bezier(.16,1,.3,1); }   /* a voice landing: it opens into the waves */
    .mw-wheel { position: absolute; left: 0; top: 0; transition: opacity .22s ease; }
    .mw-ai { position: fixed; display: grid; place-items: center; width: 28px; height: 24px; margin: -12px 0 0 -14px; cursor: pointer; pointer-events: auto;
      opacity: 0; transform: scale(.4);
      transition: left .34s ${SETTLE}, top .34s ${SETTLE}, opacity .22s ease, transform .3s ${SETTLE}, filter .3s ease; }
    .mw-ai.in { transform: scale(1); }
    /* mascot items fit the ring's band (R0..R1) with room to spare, focus and glow included */
    .mw-ai.v { width: 40px; height: 18px; margin: -9px 0 0 -20px; }
    .mw-ai canvas { display: block; }
    .mw-ai.v canvas { width: 100%; height: 100%; }
    .mw-ai.in.focus { transform: scale(1.18); filter: drop-shadow(0 0 7px var(--glow, transparent)); }
    .mw-cover { position: absolute; border-radius: 50%; animation: mw-grow .36s ${SETTLE} both; }
    .mw-cover canvas { position: absolute; left: 50%; top: 50%; translate: -50% -50%; transition: opacity .18s ease, transform .3s ${SETTLE}; }
    .mw-cover canvas.enter { opacity: 0; transform: scale(.8); }
    .mw-cover canvas.old { opacity: 0; transform: scale(1.1); }
    @keyframes mw-grow { from { opacity: 0; transform: scale(.6); } }
    /* A voice landing (the Agent Sessions panel's own effect): a blue bloom and three waves leave the mascot. */
    .mw-fx { position: fixed; inset: 0; overflow: hidden; pointer-events: none; z-index: 2601; }
    .mw-fx > * { position: absolute; opacity: 0; border-radius: 50%; will-change: transform, opacity; }
    .mw-fx span { transform: scale(0);
      background: radial-gradient(closest-side, rgba(70,160,255,.05) 0 84%, rgba(90,175,255,.35) 90%, rgba(150,212,255,.95) 94.5%, rgba(90,175,255,.3) 97.5%, rgba(70,160,255,0) 100%);
      animation-name: mw-wave-grow, mw-wave-fade; animation-fill-mode: both;
      animation-timing-function: cubic-bezier(.16,1,.3,1), cubic-bezier(.4,0,.6,1); }
    .mw-fx i { background: radial-gradient(closest-side, rgba(165,220,255,.7) 0%, rgba(80,165,255,.32) 45%, rgba(60,150,255,0) 100%);
      animation: mw-bloom 1400ms cubic-bezier(.22,1,.36,1) both; }
    @keyframes mw-wave-grow { from { transform: scale(0); } to { transform: scale(1); } }
    @keyframes mw-wave-fade { 0% { opacity: 0; } 6% { opacity: var(--strength, 1); } 45% { opacity: calc(var(--strength, 1) * .55); } 100% { opacity: 0; } }
    @keyframes mw-bloom { 0% { transform: scale(.25); opacity: 0; } 16% { opacity: 1; } 100% { transform: scale(1.3); opacity: 0; } }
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
  // ---------- a voice landing: the Agent Sessions panel's effect and chime (agent-files sessions.js voiceGot) ----------
  const VOICE_WAVES = [[0, 1900, 1], [240, 2100, .7], [560, 2300, .45]];   // start ms, length ms, strength
  // A short falling "bloop", a glassy tine as the mascot pops, one soft note per wave with a faint echo. Made here, no file.
  function voiceChime(ctx) {
    const t0 = ctx.currentTime + 0.02, out = ctx.createGain();
    out.gain.value = 0.9; out.connect(ctx.destination);
    const echo = ctx.createDelay(1), back = ctx.createGain(), wet = ctx.createGain();
    echo.delayTime.value = 0.19; back.gain.value = 0.28; wet.gain.value = 0.25;
    echo.connect(back).connect(echo); echo.connect(wet).connect(out);
    const note = (at, freq, peak, attack, decay, pan = 0, to = out) => {
      const osc = ctx.createOscillator(), gain = ctx.createGain(), where = ctx.createStereoPanner();
      osc.frequency.setValueAtTime(freq, t0 + at);
      gain.gain.setValueAtTime(0.0001, t0 + at);
      gain.gain.exponentialRampToValueAtTime(peak, t0 + at + attack);
      gain.gain.exponentialRampToValueAtTime(0.0001, t0 + at + attack + decay);
      where.pan.value = pan;
      osc.connect(gain).connect(where).connect(to);
      osc.start(t0 + at); osc.stop(t0 + at + attack + decay + 0.05);
      return osc;
    };
    note(0, 740, 0.22, 0.012, 0.16).frequency.exponentialRampToValueAtTime(370, t0 + 0.09);
    const tine = note(0.18, 659.25, 0.2, 0.004, 0.9), shake = ctx.createOscillator(), depth = ctx.createGain();
    shake.frequency.value = 659.25 * 3.5;
    depth.gain.setValueAtTime(900, t0 + 0.18); depth.gain.exponentialRampToValueAtTime(1, t0 + 0.53);
    shake.connect(depth).connect(tine.frequency); shake.start(t0 + 0.18); shake.stop(t0 + 1.2);
    const dry = ctx.createGain();
    dry.connect(out); dry.connect(echo);
    VOICE_WAVES.forEach(([start, length, strength], i) => {
      const freq = 659.25 * Math.pow(1.5, i), pan = [-0.5, 0.5, 0][i];
      for (const cents of [0, 4]) note(start / 1000, freq * Math.pow(2, cents / 1200), 0.085 * strength, 0.07, length / 1000 * 0.75, pan, dry);
    });
  }
  let chimeCtx = null;
  function voiceLanded(doc, host, x, y) {
    const win = doc.defaultView || window, fx = el('div', 'mw-fx');
    const reach = Math.min(2 * Math.hypot(Math.max(x, win.innerWidth - x), Math.max(y, win.innerHeight - y)), 820);
    const round = size => ({ left: x - size / 2 + 'px', top: y - size / 2 + 'px', width: size + 'px', height: size + 'px' });
    const bloom = el('i'); Object.assign(bloom.style, round(170)); fx.append(bloom);
    for (const [start, length, strength] of VOICE_WAVES) {
      const w = el('span');
      Object.assign(w.style, round(reach), { animationDelay: start + 'ms', animationDuration: length + 'ms' });
      w.style.setProperty('--strength', strength);
      fx.append(w);
    }
    host.append(fx);
    setTimeout(() => fx.remove(), 3000);
    try { chimeCtx ||= new AudioContext(); if (chimeCtx.state === 'suspended') chimeCtx.resume(); voiceChime(chimeCtx); } catch { }   // no sound device: the picture plays alone
  }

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
      Object.assign(agent, a); root.style.setProperty('--mw-k', k()); if (dragging && !anim) drawWheel(); if (!s.closed && s.ring) cover(agent.mascot, agent.color);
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
    Object.assign(wheel.style, { width: size + 'px', height: size + 'px' });
    // the dial holds the ring and the middle disc, so they fade out as one
    const dial = el('div', 'mw-dial');
    Object.assign(dial.style, { width: size + 'px', height: size + 'px', left: cx - size / 2 + 'px', top: cy - size / 2 + 'px' });
    dial.append(wheel); root.append(dial);
    const hideDial = () => { dial.classList.add('out'); setTimeout(() => dial.remove(), 260); };
    let sel = -1;
    const polar = (r, d) => [size / 2 + r * Math.cos(d * Math.PI / 180), size / 2 + r * Math.sin(d * Math.PI / 180)];
    // The ring: an opaque band in the terminal's own background, so no text shows through, around a clear middle
    // where the agent's mascot stays visible. It is redrawn every frame while something moves, so it stays sharp:
    // it grows out of the mascot (grow), the wedge icons come in one after another round the ring, each wedge's
    // highlight eases in and out (amt), and the wedges fade to a plain ring behind a picker (flat).
    const amt = [0, 0, 0, 0], born = performance.now(), GROW = 380;
    let grow = 0, flat = 0, flatTo = 0, anim = 0;
    const mix = (a, b, t) => { const p = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)); const x = p(a), y = p(b); return `rgb(${x.map((v, i) => Math.round(v + (y[i] - v) * t))})`; };
    const clamp = v => Math.max(0, Math.min(1, v));
    function animate() {
      if (anim) return;
      let last = performance.now();
      const step = now => {
        const f = 1 - Math.exp(-Math.min(50, now - last) / 55); last = now;
        let moving = false;
        const ease = (v, to) => { const n = v + (to - v) * f; if (Math.abs(to - n) > .01) { moving = true; return n; } return to; };
        amt.forEach((v, i) => { amt[i] = ease(v, i === sel ? 1 : 0); });
        flat = ease(flat, flatTo);
        grow = clamp((now - born) / GROW); if (grow < 1) moving = true;
        drawWheel();
        anim = moving && !s.closed ? win.requestAnimationFrame(step) : 0;
      };
      anim = win.requestAnimationFrame(step);
    }
    function drawWheel() {
      const g = wheel.getContext('2d'), c = k(), m = size / 2, vis = 1 - flat;
      const e = 1 - Math.pow(1 - grow, 4), sc = .55 + .45 * e;   // ease-out: quick start, soft landing
      g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, size, size);
      g.translate(m, m); g.scale(sc, sc); g.translate(-m, -m);
      g.globalAlpha = clamp(grow * 2.2);
      const base = g.globalAlpha;
      g.beginPath(); g.arc(m, m, R1 + 1, 0, Math.PI * 2); g.arc(m, m, R0 - 1, 0, Math.PI * 2, true);
      g.fillStyle = GROUND; g.fill();
      g.lineWidth = 1;
      for (const [col, a] of [['#2f3037', vis], [c, .38 * flat]]) {
        g.strokeStyle = col; g.globalAlpha = a * base;
        for (const r of [R1 + 1, R0 - 1]) { g.beginPath(); g.arc(m, m, r, 0, Math.PI * 2); g.stroke(); }
      }
      if (vis <= 0) return;
      SLOTS.forEach((id, i) => {
        const a = START + i * SEG, on = amt[i], a0 = (a - SEG / 2 + 2.2) * Math.PI / 180, a1 = (a + SEG / 2 - 2.2) * Math.PI / 180;
        const come = clamp((grow - .25 - i * .1) / .4);   // the icons arrive one after another, clockwise from the top
        g.beginPath(); g.arc(m, m, R1, a0, a1); g.arc(m, m, R0, a1, a0, true); g.closePath();
        if (on > 0) { g.globalAlpha = .13 * on * vis * base; g.fillStyle = c; g.fill(); }
        g.globalAlpha = (.38 + .62 * on) * vis * base; g.strokeStyle = c; g.lineWidth = 1 + .4 * on; g.stroke();
        const [x, y] = polar(ARC - 8 * (1 - come), a), rows = ICON[id], P = 2 + .4 * on, w = rows[0].length, h = rows.length;
        g.shadowBlur = 6 * on; g.shadowColor = c;
        const ink = mix('#bdb6c7', '#f4f1ec', on);
        rows.forEach((row, yy) => [...row].forEach((ch, xx) => {
          if (ch === '.') return;
          const wave = id === 'voice' && xx >= 9;   // the speaker's outer wave grows in when chosen
          g.globalAlpha = vis * come * (wave ? on : 1);
          if (g.globalAlpha <= .01) return;
          g.fillStyle = HUE[ch] || ink;
          g.fillRect(x + (xx - w / 2) * P, y + (yy - h / 2) * P, P - .5, P - .5);
        }));
        g.shadowBlur = 0;
      });
      g.globalAlpha = 1;
    }
    animate();
    let dragging = true;
    on(win, 'pointermove', e => {
      if (!dragging) return;
      const dx = e.clientX - cx, dy = e.clientY - cy;
      const i = Math.hypot(dx, dy) > DEAD ? Math.round(((Math.atan2(dy, dx) * 180 / Math.PI - START + 360) % 360) / SEG) % 4 : -1;
      if (i !== sel) { sel = i; animate(); }
    });
    on(win, 'pointerup', e => { if (dragging) { e.preventDefault(); e.stopPropagation(); release(sel); } });
    on(win, 'pointercancel', () => { if (dragging) release(-1); });
    function release(i) {
      dragging = false;
      if (SLOTS[i] && SLOTS[i] !== 'name') { sel = -1; flatTo = 1; animate(); }   // the wedges fade, the ring stays as the picker's ground
      else { hideDial(); s.ring = false; }   // the rename shows the real mascot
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
    // A new mascot or colour cross-fades in: the old one swells and fades, the new one grows into place.
    function cover(mascot, color) {
      const R = R0 - 1, cell = o.grid && o.mascotRect ? o.mascotRect.width / o.grid.cols : 8, key = mascot + ' ' + color;
      if (!s.cover) {
        s.cover = el('div', 'mw-cover');
        Object.assign(s.cover.style, { left: size / 2 - R + 'px', top: size / 2 - R + 'px', width: 2 * R + 'px', height: 2 * R + 'px', background: GROUND });
        dial.prepend(s.cover);   // under the ring
      }
      if (s.cover.dataset.k === key) return;
      const first = !s.cover.dataset.k;
      s.cover.dataset.k = key;
      for (const old of s.cover.children) { old.classList.add('old'); setTimeout(() => old.remove(), 300); }
      const c = el('canvas', first ? '' : 'enter');   // the first one grows in with the disc
      paintMascot(c, mascot, hexOf(color), fitPx(mascot, { r: R - 8, max: cell / 2 }), dpr);
      s.cover.append(c); c.getBoundingClientRect(); c.classList.remove('enter');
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
      p.first = true;
      win.requestAnimationFrame(() => { setFocus(p.focus, false); p.first = false; });   // nothing plays until the list moves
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
        d.style.transitionDelay = p.first && near ? Math.abs(off) * 45 + 'ms' : '';   // the middle first, then its neighbours
        d.classList.toggle('in', near);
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
      closePicker(true);
      if (kind !== 'voice' && it.key === agent[kind]) return close();   // already this one: nothing to write
      if (kind === 'voice') {   // the voice lands at once: the wheel opens into blue waves from the real mascot, the chime plays
        dial.classList.add('burst'); hideDial();
        voiceLanded(doc, host, cx, cy);
      }
      await apply(kind === 'voice' ? { voice: { id: it.id, name: it.name } } : { [kind]: it.key });
    }
    function closePicker(soft) {
      const p = s.picker;
      if (!p) return;
      s.picker = null; stopClip(soft);
      p.els.forEach(d => { d.style.transitionDelay = ''; d.classList.remove('in', 'focus'); d.style.opacity = 0; d.style.left = cx + 'px'; d.style.top = cy + 'px'; setTimeout(() => d.remove(), 340); });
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
      g.gain.setValueAtTime(1, t0 + Math.max(0, dur - .25)); g.gain.linearRampToValueAtTime(0, t0 + dur); g.connect(A.an); A.g = g;
      A.src = A.ctx.createBufferSource(); A.src.buffer = b; A.src.connect(g); A.src.start(t0, 0, dur);
      A.playing = it.id;
      A.src.onended = () => { if (A.playing === it.id) { A.playing = null; redrawVoices(); } };
      const loop = () => { if (!A.playing || !s.picker) { A.raf = 0; return; } redrawVoices(); A.raf = win.requestAnimationFrame(loop); };
      if (!A.raf) A.raf = win.requestAnimationFrame(loop);
    }
    // soft: fade over ~0.1 s (a pick, a cancel) instead of cutting the sound mid-word
    function stopClip(soft) {
      const A = audio;
      try {
        if (soft && A.src && A.ctx) { const t = A.ctx.currentTime; A.g.gain.cancelScheduledValues(t); A.g.gain.setTargetAtTime(0, t, .035); A.src.stop(t + .2); }
        else A.src?.stop();
      } catch { }
      A.src = null; A.playing = null;
    }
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
      const wait = setTimeout(() => note('saving…'), 800);   // only a slow save says so
      let res;
      try { res = await o.api.apply(change); } catch (e) { res = { ok: false, error: String(e && e.message || e) }; }
      clearTimeout(wait); s.msg?.remove(); s.applying = false;
      const ok = !(res && res.ok === false);
      if (ok) { Object.assign(agent, change); s.applied = true; } else note(res.error || 'could not apply');
      if (ok && change.voice) return close();   // it has landed already (choose)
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
      endRename(); stopClip(true);
      if (audio.raf) win.cancelAnimationFrame(audio.raf);
      const ac = audio.ctx; setTimeout(() => ac?.close(), 250);   // after the clip's fade
      closePicker(true);
      if (anim) win.cancelAnimationFrame(anim);
      hideDial();   // the ring and the middle fade out as one, over the real mascot (redrawn by now after a write)
      if (focused?.isConnected && (!doc.activeElement || doc.activeElement === doc.body || root.contains(doc.activeElement))) focused.focus();
      if (now) root.remove(); else setTimeout(() => root.remove(), 300);
    }
    const api = { close };
    cur = api;
    return api;
  }

  window.MascotWheel = { open, isOpen: () => !!cur, COLORS, paintMascot };
})();

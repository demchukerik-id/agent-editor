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
  const SLOTS = ['voice', 'color', 'mascot', 'name'], START = -90, SEG = 90;
  // the old ring's band; a brass-ring open sets its own (one wheel is open at a time)
  let DEAD = 26, R0 = 40, R1 = 92, ARC = (R0 + R1) / 2;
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
      transition: left .34s ${SETTLE}, top .34s ${SETTLE}, opacity .22s ease, transform .3s ${SETTLE}; }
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
  function fitPx(name, { w = Infinity, h = Infinity, r = Infinity, max = 2, tall = 2 }) {
    const b = lit(name);
    const px = Math.min(max, w / b.w, h / (b.h * tall), r / Math.hypot(b.w / 2, b.h * tall / 2));
    return px;   // not rounded to whole device pixels: at 1x that halves every sprite wider than 14
  }
  // The lit part of a mascot on its own canvas, each pixel `px` css px wide and twice as tall: centred by what is
  // drawn, not by the sprite's blank margins.
  function paintMascot(canvas, name, hex, px, dpr = devicePixelRatio || 1, tall = 2) {
    const b = lit(name), d = px * dpr;
    canvas.width = Math.ceil(b.w * d); canvas.height = Math.ceil(b.h * tall * d);
    canvas.style.width = canvas.width / dpr + 'px'; canvas.style.height = canvas.height / dpr + 'px';
    sprite(canvas.getContext('2d'), name, hex, d, tall * d, -b.x0, -b.y0);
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
  // One audio context for every wheel in this window (previews and the chime): starting one stalls a frame, so it is
  // made once, and suspended while no wheel needs it (a running context keeps the sound device busy).
  let actx = null, rest = 0;
  function sound() {
    clearTimeout(rest);
    actx ||= new AudioContext();
    if (actx.state === 'suspended') actx.resume();
    return actx;
  }
  const quiet = () => { clearTimeout(rest); rest = setTimeout(() => actx?.suspend(), 3500); };   // after the chime's last echo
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
    try { voiceChime(sound()); quiet(); } catch { }   // no sound device: the picture plays alone
  }

  // ---------- the brass ring (Erik, 2026-12-13): the upgrade wheel Starling and Dune built in upgrade-wheel/index.starling.html ----------
  // A double-click on an agent's mascot opens it in the middle of the agent's window: engraved concentric brass,
  // three plate sectors that fly in, a woven trim, and four sockets with needles for Voice (up), Color (right),
  // Mascot (down) and Name (left). The glass in the middle shows the agent's mascot under a night sky.
  // Drawn as SVG in units of the spec (needle tips at 293), centred on 0,0 and scaled by CSS. No innerHTML.
  const RING_CSS = `
    .mwr-veil { position: fixed; pointer-events: none; background: radial-gradient(closest-side, rgba(4,6,11,.18), rgba(4,6,11,.62)); opacity: 0; transition: opacity .3s ease-in; }
    .mwr-veil.open { opacity: 1; transition: opacity .25s ease-out; }
    .mwr { position: absolute; left: 0; top: 0; overflow: visible; pointer-events: none; }
    .mwr .dial, .mwr .piece, .mwr .branch, .mwr .trim { transform-box: view-box; transform-origin: 300px 300px; opacity: 0;
      transition: opacity .22s ease-in, transform .32s cubic-bezier(.42,0,.82,.45); }
    .mwr .dial { transform: scale(.935); }
    .mwr.open .dial { transform: none; opacity: 1; transition: opacity .31s ease-out, transform .52s cubic-bezier(.18,.72,.28,1); }
    .mwr .piece { transform: translate(var(--x), var(--y)) rotate(-8deg); }
    .mwr.open .piece { opacity: 1; transform: none; transition: transform .45s cubic-bezier(.2,.8,.22,1.035) var(--delay), opacity .19s ease-out var(--delay); }
    .mwr .trim { transform: rotate(13deg) scale(.97); }
    .mwr.open .trim { opacity: 1; transform: none; transition: opacity .32s .13s, transform .57s cubic-bezier(.18,.76,.19,1) .09s; }
    .mwr .branch { transform: scale(.9); }
    .mwr.open .branch { opacity: 1; transform: none; transition: transform .35s cubic-bezier(.2,.8,.25,1.09) var(--delay), opacity .18s ease-out var(--delay); }
    .mwr.open.flat .branch:not(.lit) { opacity: .45; transition: opacity .25s ease; }
    .mwr .lightUp, .mwr .litNode { opacity: 0; transition: opacity .24s ease-out; }
    .mwr .branch.lit :is(.lightUp, .litNode) { opacity: 1; }
    .mwr .trace { stroke-dasharray: 44; stroke-dashoffset: 44; transition: stroke-dashoffset .3s cubic-bezier(.35,0,.22,1); }
    .mwr .branch.lit .trace { stroke-dashoffset: 0; }
    .mwr .sigil { transition: stroke .18s; } .mwr .branch.lit .sigil { stroke: #141420; }
    .mwr .hit { pointer-events: all; cursor: pointer; fill: transparent; }
    .mwr .cap { font: 600 13px var(--mw-font, monospace); letter-spacing: 2px; fill: #d4b67b; opacity: 0; transition: opacity .15s; }
    .mwr .branch.lit .cap { opacity: 1; } .mwr.flat .cap { opacity: 0 !important; }   /* behind a picker the socket stays lit, its name goes */
    /* the centre picker (Erik, 2026-12-13): the mascot in the glass changes in place; arrows step, the name shows below */
    .mwr-arrow { position: fixed; width: 32px; height: 34px; margin: -17px 0 0 -16px; display: grid; place-items: center; pointer-events: auto; cursor: pointer;
      opacity: 0; transform: scale(.6); transition: opacity .2s ease, transform .28s cubic-bezier(.22,1,.36,1); }
    .mwr-arrow:before { content: ""; position: absolute; inset: 7.5px 6.5px; transform: rotate(45deg); border: 1px solid #b59c68; background: #101721;
      transition: background .12s, scale .12s, box-shadow .15s; }
    .mwr-arrow i { position: relative; width: 0; height: 0; border-top: 3.5px solid transparent; border-bottom: 3.5px solid transparent; }
    .mwr-arrow.l i { border-right: 5px solid #ffe7ae; margin-left: -1.5px; } .mwr-arrow.r i { border-left: 5px solid #ffe7ae; margin-left: 1.5px; }
    .mwr-arrow.in { opacity: 1; transform: none; }
    .mwr-arrow:hover:before { background: #564027; box-shadow: 0 0 13px #fcd07d45; border-color: #f8daa1; scale: 1.08; }
    .mwr-arrow:active:before { scale: .86; }
    .mwr-pick { position: fixed; transform: translateX(-50%); text-align: center; pointer-events: none; font: 13px var(--mw-font, monospace); color: #e8dcc0;
      text-shadow: 0 1px 3px #000; opacity: 0; transition: opacity .2s ease; white-space: nowrap; }
    .mwr-pick.in { opacity: 1; } .mwr-pick b { color: #f0d79a; font-weight: 700; letter-spacing: 1px; } .mwr-pick small { display: block; color: #8d8a80; font-size: 10px; }
    .mwr-pick.v { font-size: 11px; } .mwr-pick.v b { letter-spacing: .5px; }
    .mw-cover.pickable { pointer-events: auto; cursor: pointer; }
    /* the camera slot's soul: a small flame in the agent's colours that flickers beyond the camera's needle */
    .mwr-soul { position: fixed; width: 51px; height: 66px; margin: -33px 0 0 -25.5px; overflow: hidden; pointer-events: none; opacity: 0;
      transform: translateY(6px) scale(.8); transition: opacity .18s ease, transform .25s cubic-bezier(.22,1,.36,1); filter: drop-shadow(0 0 6px rgba(255,214,140,.35)); }
    .mwr-soul.in { opacity: 1; transform: none; pointer-events: auto; cursor: grab; }
    .mwr-soul canvas { display: block; width: 800%; height: 100%; image-rendering: pixelated; animation: mwr-flicker 1.12s steps(8) infinite; }
    @keyframes mwr-flicker { to { transform: translateX(-100%); } }`;
  const RING_SLOTS = { voice: -90, color: 0, mascot: 90, name: 180, camera: 135 };
  const RING_ICONS = {
    voice: 'M-9-3.5H-4.5L2-8.5V8.5L-4.5 3.5H-9Z M5.5-4Q8.5 0 5.5 4 M8.5-7.5Q13.5 0 8.5 7.5',
    color: 'M0-9.5Q10.5-9.5 10.5 0Q10.5 5 5.5 5H2.5Q0 5 0.5 7.5Q1 10-1.5 9.5Q-10.5 8.5-10.5 0Q-10.5-9.5 0-9.5Z M-5.5-2.5h.01 M-1-5.8h.01 M4-4.2h.01',
    mascot: 'M-10.5 1.5Q-10.5-9.5 0-9.5Q10.5-9.5 10.5 1.5Z M-4.5 1.5V7Q-4.5 9.5-2 9.5H2Q4.5 9.5 4.5 7V1.5 M-3.5-3.5h.01 M3.5-3.5h.01',
    name: 'M-10.5-6.5H2.5L9.5 0L2.5 6.5H-10.5Z M-7-1.5H-1 M-7 2H1.5',
    camera: 'M-8-6H1Q3.5-6 3.5-3.5V3.5Q3.5 6 1 6H-8Q-10 6-10 4V-4Q-10-6-8-6Z M3.5-2L10-5.5V5.5L3.5 2Z M-6.5-2.5H-4',
  };
  // the soul's pixels (the design page's Defense soul): b body, d darker, l lighter, w the agent's stem colour
  const SOUL = ['.........l.......', '........bl.......', '.......bbl.......', '......bbl........', '......bbl........', '.....dbbbl.......', '.....dbbbl..b....', '...b.dbbbbl.bb...', '...bbdbbbblbbb...', '..dbbbbbllbbbd...', '..dbbbblwlbbbdb..', '.dbbbblwwllbbbd..', '.dbbblwwwwllbbd..', '.dbblwwwwwwwlbbd.', '.dbblwkwwwkwlbbd.', '.ddblwkwwwkwlbbd.', '..dbblwwwwwlbbd..', '..ddbblwwwlbbdd..', '...ddbblllbbdd...', '.....ddbbbdd.....', '.......ddd.......'];
  function soulSheet(canvas, hex) {
    const pal = { b: shade(hex, 1.18), d: shade(hex, .72), l: shade(hex, 1.5), k: '#1a1a1e', w: '#d8c7a0' }, g = canvas.getContext('2d');
    canvas.width = 17 * 8; canvas.height = 22;
    for (let f = 0; f < 8; f++) {
      const wind = [0, 1, 2, 1, 0, -1, -2, -1][f], rise = [0, 0, 1, 1, 1, 0, 0, 0][f];
      SOUL.forEach((row, y) => { const shift = Math.round(wind * Math.max(0, 1 - y / 7));
        for (let x = 0; x < row.length; x++) { const c = pal[row[x]]; if (!c) continue; g.fillStyle = c; g.fillRect(f * 17 + x + shift, y + 1, 1, 1); if (rise && y === 0) g.fillRect(f * 17 + x + shift, 0, 1, 1); } });
      g.fillStyle = pal.b; g.fillRect(f * 17 + 3, f < 4 ? 6 : 7, 1, 1); g.fillRect(f * 17 + 12, f < 4 ? 6 : 5, 1, 1);
    }
  }
  function brassRing(doc, px) {
    const NS = 'http://www.w3.org/2000/svg', P = 'mwr' + Math.random().toString(36).slice(2, 7);
    const svg = (tag, attrs, parent) => { const n = doc.createElementNS(NS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); parent?.append(n); return n; };
    const rad = a => a * Math.PI / 180, xy = (a, r) => [Math.cos(rad(a)) * r, Math.sin(rad(a)) * r];
    const pt = (a, r) => xy(a, r).map(n => (n + 300).toFixed(2)).join(' ');
    const arc = (a, b, r) => 'M' + pt(a, r) + 'A' + r + ' ' + r + ' 0 0 1 ' + pt(b, r);
    const path = (g, d, stroke, w = 1, fill = 'none') => svg('path', { d, stroke, 'stroke-width': w, fill }, g);
    const circle = (g, r, stroke, w = 1, fill = 'none', a = 0, dist = 0) => { const [x, y] = xy(a, dist); return svg('circle', { cx: 300 + x, cy: 300 + y, r, stroke, 'stroke-width': w, fill }, g); };
    const brass = '#d3b580', pale = '#fff0cb', bronze = '#977c55', ink = '#10121d', night = '#161c2b';
    const root = svg('svg', { class: 'mwr', viewBox: '0 0 600 600', width: 600 * px, height: 600 * px, 'aria-hidden': 'true' });
    const defs = svg('defs', {}, root);
    const grad = (tag, id, attrs, stops) => { const g = svg(tag, { id: P + id, ...attrs }, defs); stops.forEach(([o, c, a]) => svg('stop', { offset: o, 'stop-color': c, ...(a != null ? { 'stop-opacity': a } : {}) }, g)); return g; };
    const metal = grad('linearGradient', 'metal', { gradientUnits: 'userSpaceOnUse', x1: 195, y1: 54, x2: 360, y2: 555 }, [[0, '#e3c995'], [.32, '#cdaf77'], [.66, '#b3986a'], [1, '#8a704b']]);
    grad('linearGradient', 'edge', { gradientUnits: 'userSpaceOnUse', x1: 185, y1: 80, x2: 405, y2: 538 }, [[0, '#f7dfac'], [.56, '#bca173'], [1, '#e2c592']]);
    grad('linearGradient', 'enamel', { x1: 0, y1: 0, x2: 0, y2: 1 }, [[0, '#20293b'], [1, '#111624']]);
    grad('radialGradient', 'socket', {}, [[0, '#202634'], [1, '#10141e']]);
    grad('radialGradient', 'sky', { cx: .5, cy: .3, r: .75 }, [[0, '#2b4466'], [.55, '#15233a'], [1, '#070c16']]);
    grad('radialGradient', 'vignette', {}, [[.55, '#0c1b29', 0], [1, '#030813', .9]]);
    grad('radialGradient', 'glow', {}, [[0, '#fff6d9'], [.18, '#fed58c', .7], [1, '#f9b148', 0]]);
    const url = id => 'url(#' + P + id + ')';
    // the ground: no terminal text shows through the ring or the glass
    const dial = svg('g', { class: 'dial' }, root);
    circle(dial, 258, 'none', 0, 'rgba(9,11,17,.94)');
    circle(dial, 178, 'none', 0, url('sky'));
    // stars in the glass, fixed per ring
    let seed = 417; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < 46; i++) { const a = rnd() * 360, r = Math.sqrt(rnd()) * 168; const [x, y] = xy(a, r); svg('circle', { cx: 300 + x, cy: 300 + y, r: .5 + rnd() * .9, fill: '#e8eefc', opacity: (.25 + rnd() * .6).toFixed(2) }, dial); }
    circle(dial, 178, 'none', 0, url('vignette'));
    // the six hairlines Erik kept (E5.3, E5.4, E5.6, E5.8, E5.9, E5.10)
    for (const [r, c, w] of [[177, brass, 1.15], [191, bronze, .9], [207, brass, 1.25], [227, bronze, .85], [245, brass, 1.05], [253, bronze, .8]]) circle(dial, r, c, w);
    // three plate sectors fly in; the plate ends follow the radius
    const tile = (s, e) => { const p = pt; return 'M' + p(s + .65, 243) + 'A243 243 0 0 1 ' + p(e - .65, 243) + 'Q' + p(e, 243) + ' ' + p(e, 240.3) + 'L' + p(e, 231.7) +
      'Q' + p(e, 229) + ' ' + p(e - .65, 229) + 'A229 229 0 0 0 ' + p(s + .65, 229) + 'Q' + p(s, 229) + ' ' + p(s, 231.7) + 'L' + p(s, 240.3) + 'Q' + p(s, 243) + ' ' + p(s + .65, 243) + 'Z'; };
    for (let i = 0; i < 3; i++) {
      const a = -150 + i * 120, g = svg('g', { class: 'piece' }, root), [x, y] = xy(a + 60, 82);
      g.setAttribute('style', `--x:${x}px;--y:${y}px;--delay:${55 + i * 68}ms`);
      for (let j = 0; j < 8; j++) {
        const s = a + j * 15, inlay = [2, 5, 8, 14, 17, 23].includes(i * 8 + j);
        path(g, tile(s + .28, s + 14.72), inlay ? '#d2b580' : url('edge'), .85, inlay ? url('enamel') : url('metal'));
      }
    }
    // the woven trim and its beads, and the inner dotted scale
    const trim = svg('g', { class: 'trim' }, root);
    let dots = ''; for (let a = 0; a < 360; a += 3) dots += 'M' + pt(a, 169) + 'L' + pt(a, 169.45);
    path(trim, dots, '#cbb383', 1.2).setAttribute('stroke-linecap', 'round');
    for (let a = 0; a < 360; a += 15) {
      for (const k of [-1, 1]) {
        const q = (t, h) => pt(a + t, 184 + k * h);
        path(trim, 'M' + q(0, 0) + 'C' + q(1.8, 0) + ' ' + q(2.5, 5) + ' ' + q(4.5, 4.6) + 'C' + q(6.8, 4.3) + ' ' + q(6.7, -2.4) + ' ' + q(5, -1.8) +
          'C' + q(3.5, -1.2) + ' ' + q(5.1, 2.8) + ' ' + q(7.5, 2.8) + 'S' + q(11.5, -1.2) + ' ' + q(10, -1.8) + 'C' + q(8.3, -2.4) + ' ' + q(8.2, 4.3) + ' ' + q(10.5, 4.6) +
          'C' + q(12.5, 5) + ' ' + q(13.2, 0) + ' ' + q(15, 0), k === 1 ? '#c3a471' : '#aa8b60', .82);
      }
      circle(trim, 2.2, brass, .95, ink, a, 184);
      if (a % 30 === 0) { circle(trim, a % 60 ? 4.15 : 2.65, brass, 1.25, a % 60 ? ink : brass, a, 207); circle(trim, 2.45, brass, 1, ink, a, 253); }
    }
    // four sockets with needles
    const branches = Object.entries(RING_SLOTS).map(([id, a], i) => {
      const g = svg('g', { class: 'branch' }, root);
      g.setAttribute('style', `--delay:${338 + i * 52}ms`);
      const [x, y] = xy(a, 236);
      const spike = 'M' + pt(a - 2.5, 250) + 'C' + pt(a - 2.6, 261) + ' ' + pt(a - .75, 264) + ' ' + pt(a, 293) + 'C' + pt(a + .75, 264) + ' ' + pt(a + 2.6, 261) + ' ' + pt(a + 2.5, 250) + 'Z';
      // every needle shaded as one (the spec's Defense needle, at 120 degrees), turned with it round the centre
      const turn = rad(a - 120), rot = (X, Y) => { X -= 300; Y -= 300; return [300 + X * Math.cos(turn) - Y * Math.sin(turn), 300 + X * Math.sin(turn) + Y * Math.cos(turn)]; };
      const sh = metal.cloneNode(true), [gx1, gy1] = rot(195, 54), [gx2, gy2] = rot(360, 555);
      Object.entries({ id: P + 'needle' + i, x1: gx1, y1: gy1, x2: gx2, y2: gy2 }).forEach(([k, v]) => sh.setAttribute(k, v)); defs.append(sh);
      // needles and branch lines end under the socket's opaque face, so none shows through it
      const masked = n => n;
      masked(path(g, spike, brass, .85, url('needle' + i)));
      masked(path(g, 'M' + pt(a, 259) + 'L' + pt(a - .55, 264) + 'L' + pt(a, 286) + 'L' + pt(a + .55, 264) + 'Z', 'none', 0, '#5d492f'));
      const connector = s => pt(a, 236) + 'C' + pt(a + s * 5.2, 222) + ' ' + pt(a + s * 5, 207) + ' ' + pt(a + s * 12, 207);
      for (const s of [-1, 1]) { masked(path(g, 'M' + connector(s), brass, 1.1)); circle(g, 4.3, brass, 1.2, night, a + s * 12, 207); }
      const light = svg('g', { class: 'lightUp' }, g);
      masked(path(light, spike, '#fff4d4', 1.2, '#ffbd68'));
      path(light, 'M' + pt(a, 207) + 'A207 207 0 0 0 ' + pt(a - 12, 207) + arc(a, a + 12, 207), '#fff2cb', 1.6).setAttribute('class', 'trace');
      for (const s of [-1, 1]) { masked(path(light, 'M' + connector(s), pale, 1.7)); circle(light, 4.3, pale, 1.2, pale, a + s * 12, 207); }
      circle(g, 23, url('edge'), 1.65, ink, a, 236); circle(g, 19.8, bronze, .8, url('socket'), a, 236); circle(g, 16.7, '#b09b73', .6, 'none', a, 236);
      const glow = circle(g, 31, 'none', 0, url('glow'), a, 236); glow.setAttribute('class', 'litNode'); glow.style.mixBlendMode = 'screen';
      circle(g, 17, '#fff7da', 1, '#ffebba', a, 236).setAttribute('class', 'litNode');
      const sigil = path(g, RING_ICONS[id], '#efe2c4', 1.55);
      Object.entries({ class: 'sigil', 'stroke-linejoin': 'round', 'stroke-linecap': 'round', transform: `translate(${300 + x} ${300 + y})` }).forEach(([k, v]) => sigil.setAttribute(k, v));
      // the slot's name beyond its needle tip
      const [tx, ty] = xy(a, a === 90 ? 316 : a === -90 ? 312 : 322), cap = svg('text', { class: 'cap', x: 300 + tx, y: 300 + ty + 4.5, 'text-anchor': a === 0 ? 'start' : a === 180 ? 'end' : 'middle' }, g);
      cap.textContent = id.toUpperCase();
      const hit = svg('circle', { class: 'hit', cx: 300 + x, cy: 300 + y, r: 30 }, g);
      return { id, g, hit };
    });
    const ring = {
      el: root, branches,
      lit(i) { branches.forEach((b, j) => b.g.classList.toggle('lit', j === i)); },
      open() { root.getBoundingClientRect(); root.classList.add('open'); },
      flat(on) { root.classList.toggle('flat', on); },
      close() { root.classList.remove('open'); },
    };
    return ring;
  }
  // The ring's own sounds (the spec's open and pick notes), made here; no file.
  function ringTone(ctx, hz, vol, tail, delay = 0, end = hz, type = 'sine') {
    const t = ctx.currentTime + delay, o = ctx.createOscillator(), env = ctx.createGain();
    o.type = type; o.frequency.setValueAtTime(hz, t); o.frequency.exponentialRampToValueAtTime(end, t + tail * .65);
    env.gain.setValueAtTime(.0001, t); env.gain.exponentialRampToValueAtTime(vol * .32, t + .006); env.gain.exponentialRampToValueAtTime(.0001, t + tail);
    o.connect(env); env.connect(ctx.destination); o.start(t); o.stop(t + tail + .01);
  }
  const ringSound = {
    open(ctx) { ringTone(ctx, 110, .23, .64, 0, 220, 'triangle'); [392, 493.88, 587.33].forEach((hz, i) => ringTone(ctx, hz, .14, .35, .345 + i * .068)); ringTone(ctx, 1174.66, .065, .46, .62); },
    hover(ctx) { ringTone(ctx, 1175, .12, .1, 0, 1318); },
    pick(ctx) { ringTone(ctx, 146.83, .31, .66, 0, 110, 'triangle'); [293.66, 440, 587.33].forEach((f, i) => ringTone(ctx, f, .18, .7, .08 + i * .06)); },
    close(ctx) { ringTone(ctx, 392, .13, .22, 0, 196); },
  };

  // ================= the flame recorder (Erik, 2026-12-13/14) =================
  // Grab the soul by the ring's camera and drop it on what to record: one of the editor's windows, one browser tab
  // (its page, outlined together with its label), or the screen's edge (the whole screen). Hold Shift to pick several
  // (rest the flame on each, or let go over each; release Shift to record them). The recording belongs to the ring's
  // agent: the recorder extension records the area (agentRecorder.start, screenArea, through window.agentFlameRecord
  // from mascotWheel.contribution.ts) and makes its note as for any recording. While it records, each place keeps a
  // thin outline in the agent's colour and a pill at the top of the window shows the soul and the time; a click stops.
  // The flight of an agent's soul (the flame by the ring's camera) to what it will record. Ported from the flame
  // recorder presentation (upgrade-wheel/flame-recorder, built by a Fable 5.2 subagent, Erik 2026-12-13): a soft spring
  // body with a code-character disk; a thin golden outline (the editor's drop-highlight gold) glides to the target and
  // the flame to its middle; on the drop the flame melts into a line in its own colour. Viewport coordinates.
  function makeFlight(stage, doc, workRect) {
    const document = doc, el = (t, c, p, txt) => { const e = doc.createElement(t); if (c) e.className = c; if (txt != null) e.textContent = txt; if (p) p.append(e); return e; };
    const win = doc.defaultView || window, VW = () => win.innerWidth, VH = () => win.innerHeight;
    const SUB = 1 / 240, TAU = Math.PI * 2, GL = '{}()[];=+*<>/.:01#~', BH = ['#a9b7c6', '#cc7832', '#6a8759', '#6897bb', '#ffc66d'], EYE = '#1a1a1e';
    const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), rnd = (a, b) => a + Math.random() * (b - a), f2 = v => Math.round(v * 100) / 100;
    const S = x => ({ x, v: 0 });
    const sp = (q, to, r, z, dt) => { const k = (TAU / r) ** 2, c = 2 * TAU * z / r; for (let s = dt; s > 1e-6; s -= SUB) { const h = Math.min(SUB, s); q.v += (-k * (q.x - to) - c * q.v) * h; q.x += q.v * h; } };
    const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), rgba = (h, a) => `rgba(${rgb(h)},${a})`, lum = h => { const c = rgb(h); return c[0] * .3 + c[1] * .59 + c[2] * .11; };
    const mix = (a, b, k) => { const p = rgb(a), q = rgb(b); return '#' + p.map((v, i) => Math.round(v + (q[i] - v) * k).toString(16).padStart(2, '0')).join(''); };

    // an outline: a 1.5 px line, a glow that fades out on both sides, no radius. Aiming: the editor's drop-highlight gold.
    // Recording: the flame's own colour (--fl-l line, --fl-g glow), like the page's .rec.
    // (Erik 2026-12-14: the line sits just inside the window and its glow fades inward only, so nothing spills on the
    // windows around it; 1 px; the agent's own colour while aiming too)
    const edge = (d, l, g) => `linear-gradient(to ${d},transparent 14px,rgb(${l}) 14px,rgb(${l}) 15px,rgba(${g},.3) 15px,rgba(${g},.1) 22px,transparent 30px)`;
    const GOLD = '233,196,143', sides = [['t', 'bottom'], ['b', 'top'], ['l', 'right'], ['r', 'left']];
    const band = d => `linear-gradient(to ${d},rgba(var(--fl-l),.6),rgba(var(--fl-g),.26) 12px,rgba(var(--fl-g),.08) 24px,transparent)`;
    el('style', '', document.head, `
      .fl-cv{position:fixed;left:0;top:0;width:100vw;height:100vh;z-index:2610;pointer-events:none}
      .fl-fx{position:fixed;left:0;top:0;width:0;height:0;z-index:2609;pointer-events:none;--fl-l:196,172,190;--fl-g:149,107,136}
      .fl-fx>*{position:absolute;left:0;top:0;transform-origin:0 0;opacity:0;will-change:transform,opacity;pointer-events:none}
      .fl-a-t,.fl-a-b,.fl-e-t,.fl-e-b{width:100px;height:38px} .fl-a-l,.fl-a-r,.fl-e-l,.fl-e-r{width:38px;height:100px}
      ${sides.map(([s, d]) => `.fl-a-${s}{background:${edge(d, 'var(--fl-l)', 'var(--fl-g)')}} .fl-e-${s}{background:${edge(d, 'var(--fl-l)', 'var(--fl-g)')}}`).join(' ')}
      .fl-z-t,.fl-z-b{width:100px;height:36px} .fl-z-l,.fl-z-r{width:36px;height:100px}
      .fl-z-t{background:${band('bottom')}} .fl-z-b{background:${band('top')}} .fl-z-l{background:${band('right')}} .fl-z-r{background:${band('left')}}
      .fl-tint{width:100px;height:100px;background:rgba(var(--fl-g),.3)} .fl-bridge{width:100px;height:100px;background:#65584a}
      .fl-dim{width:100px;height:100px;background:rgba(6,7,10,.66)}`);

    // ---- the canvas: the body, its glow, the characters, the sparks ----
    const cv = el('canvas', 'fl-cv', stage), ctx = cv.getContext('2d');
    const fit = () => { const d = win.devicePixelRatio || 1; cv.width = Math.ceil(VW() * d); cv.height = Math.ceil(VH() * d); ctx.setTransform(d, 0, 0, d, 0, 0); ctx.imageSmoothingEnabled = false; };
    fit(); win.addEventListener('resize', fit);
    let bb = null; const spots = [];   // what was drawn in this frame (one box, and small spots far from it); only that is cleared in the next
    const mark = (x, y, r) => { if (!bb) { bb = [x - r, y - r, x + r, y + r]; return; } if (x - r < bb[0]) bb[0] = x - r; if (y - r < bb[1]) bb[1] = y - r; if (x + r > bb[2]) bb[2] = x + r; if (y + r > bb[3]) bb[3] = y + r; };
    const spot = (x, y) => { spots.push(x, y); };
    const wipe = () => { if (bb) ctx.clearRect(bb[0] - 2, bb[1] - 2, bb[2] - bb[0] + 4, bb[3] - bb[1] + 4); bb = null;
      for (let i = 0; i < spots.length; i += 2) ctx.clearRect(spots[i] - 5, spots[i + 1] - 5, 10, 10); spots.length = 0; };
    const blob = (c0, c1) => { const c = document.createElement('canvas'); c.width = c.height = 96; const g = c.getContext('2d'), gr = g.createRadialGradient(48, 48, 0, 48, 48, 48);
      gr.addColorStop(0, rgba(c0, .5)); gr.addColorStop(.28, rgba(c1, .34)); gr.addColorStop(.6, rgba(c1, .1)); gr.addColorStop(1, rgba(c1, 0)); g.fillStyle = gr; g.fillRect(0, 0, 96, 96); return c; };
    const SHADOW = blob('#000000', '#000000');

    let C = null, raf = 0, last = 0, P = { x: 0, y: 0 }, clock = 0, M = null;   // C: the carried flame; M: the melt after a drop
    const parts = [];

    function anatomy(px) {
      const H = px.length, W = px[0].length, eyes = [], n = {}, b = document.createElement('canvas'); b.width = W; b.height = H; const g = b.getContext('2d');
      px.forEach((row, y) => row.forEach((c, x) => { if (!c) return;
        if (c === EYE) { eyes.push({ x, y, low: (px[y + 1] || [])[x] !== EYE }); c = [row[x - 1], row[x + 1]].find(v => v && v !== EYE) || c; } else n[c] = (n[c] || 0) + 1;
        g.fillStyle = c; g.fillRect(x, y, 1, 1); }));
      const cols = Object.keys(n).sort((p, q) => lum(q) - lum(p));   // brightest first
      const tint = Object.keys(n).sort((p, q) => n[q] - n[p])[0] || '#e9c48f';   // the flame's main colour
      return { b, W, H, eyes, cols, tint, line: mix(tint, '#ffffff', .42) };
    }
    const flush = () => { const d = (C && C.done) || (M && M.done); if (C && C.done) C = null; if (M) M.done = null; outs.forEach(o => { o.to = 0; }); if (d) d(); };   // a landing that is still running: finish it first

    function start(px, from, p) {
      flush();
      const A = anatomy(px), PW = from.width / A.W, hx = from.left + from.width / 2, foot = from.top + from.height;
      P = { x: p.x, y: p.y }; aim = null; lostAt = 0;
      work = R(workRect());
      fx.style.setProperty('--fl-l', rgb(A.line)); fx.style.setProperty('--fl-g', rgb(A.tint));
      C = { A, PW, bx: S(hx), by: S(foot), sc: S(1), rows: px.map(() => ({ x: S(0), y: S(0) })), look: S(0), t: 0, t0: 0, blinkAt: rnd(1.4, 2.8), spin: 0, eject: 0, ember: .4,
        phase: 'carry', asm: true, held: 0, calm: 1, g: 0, home: { x: hx, foot, s: 1 }, done: null, glow: blob(A.cols[0] || A.tint, A.tint) };
      C.orb = Array.from({ length: 18 }, () => { const r = 13 + Math.pow(Math.random(), .8) * 27;
        return { a: rnd(0, TAU), r, dir: Math.random() < .72 ? 1 : -1, sp: .42 + 12 / r, ph: rnd(0, TAU), ch: GL[(Math.random() * GL.length) | 0],
          col: Math.random() < .25 ? A.cols[1] || A.tint : BH[(Math.random() * BH.length) | 0], al: rnd(.26, .56), X: S(hx), Y: S(foot), resp: .2 + r / 160, swap: rnd(1, 5) }; });
      // every pixel starts on the cell where the flame sat; the ones nearest the pointer let go first
      C.pix = [];
      px.forEach((row, y) => row.forEach((c, x) => { if (!c) return; const wx = from.left + (x + .5) * PW, wy = foot - (A.H - y - .5) * PW;
        C.pix.push({ x, y, c, wx, wy, ox: S(0), oy: S(0), go: false, ok: false, r: rnd(.3, .46), wait: Math.hypot(wx - p.x, wy - p.y) * .0042 + rnd(0, .07) }); }));
      kick();
    }
    function move(p, t) {
      if (!C || C.phase !== 'carry') return;
      P = { x: p.x, y: p.y };
      if (t) { aim = t; lostAt = 0; } else if (aim && !lostAt) lostAt = clock;   // a short gap (between two windows) keeps the outline, so it glides
    }
    function fly(T, done, r, z, sway, decay) { C.phase = 'fly'; C.T = T; C.t1 = C.t; C.done = done; C.r = r; C.z = z; C.sway = sway; C.decay = decay; }
    function drop(t, done, targets) {
      if (!C) return done();
      if (C.phase !== 'carry') return;   // already landing: that landing calls its own done
      aim = t; lostAt = 0; C.rec = true; C.targets = targets && targets.length ? targets : [t];
      // the outlines of the other places appear at once (the page has just taken its picks away), the flame goes to the middle of this one
      for (const o of C.targets) if (o !== t && idOf(o) !== idOf(t)) { const q = { box: freeBox(), r: frameOf(o), o: .7, to: 1, at: o.kind === 'tab' && o.at }; if (q.at) q.pl = tabOut(q); outs.push(q); }
      C.own = t;
      const m = frameOf(t);
      fly({ x: m.l + m.w / 2, foot: m.t + m.h / 2 + C.A.H * C.PW * .57, s: 1.26 }, done, .64, 1, 0, 1);
    }
    function cancel(done) {
      if (!C) return done();
      if (C.phase !== 'carry') return;
      aim = null; lostAt = 0; C.rec = false;
      fly(C.home, done, 1, 1, 12, 1.1);
    }

    const geom = () => { const pw = C.PW * C.sc.x; return { pw, rowH: pw * (1 + .022 * C.calm * Math.sin(C.t * TAU / 3.4)), w: C.A.W * pw, x0: C.bx.x, foot: C.by.x }; };
    // the top-left corner of a pixel's cell; the top rows sway like the flame's tip
    function cell(x, y, G) {
      const r = C.rows[y], fl = Math.sin(C.t * TAU / 1.3 - y * .45) * 1.6 * Math.max(0, 1 - y / 8) * C.sc.x;
      return { x: Math.round((G.x0 - G.w / 2 + (r.x.x + fl) * C.calm) * 2) / 2 + x * G.pw, y: G.foot - (C.A.H - y) * G.rowH + r.y.x * C.calm };
    }
    function physics(dt, tx, ty, r, z) {
      const H = C.A.H, k = (TAU / r) ** 2, c = 2 * TAU * z / r;
      for (let s = dt; s > 1e-6; s -= SUB) {
        const h = Math.min(SUB, s), px = C.bx.x, py = C.by.x, lim = C.PW * C.sc.x * .55;
        C.bx.v += (-k * (px - tx) - c * C.bx.v) * h; C.bx.x += C.bx.v * h; C.by.v += (-k * (py - ty) - c * C.by.v) * h; C.by.x += C.by.v * h;
        const dx = C.bx.x - px, dy = C.by.x - py;
        for (let i = 0; i < H; i++) { const row = C.rows[i], up = 1 - i / (H - 1);
          row.x.x -= dx * up * .3; row.y.x -= dy * up * .16; sp(row.x, 0, .24 + up * .2, .62, h); sp(row.y, 0, .22 + up * .16, .66, h); }
        for (let i = H - 2; i >= 0; i--) {   // one body: a row never slides more than half a pixel past the row under it
          const row = C.rows[i], below = C.rows[i + 1].x.x;
          if (row.x.x > below + lim) { row.x.x = below + lim; row.x.v *= .5; } else if (row.x.x < below - lim) { row.x.x = below - lim; row.x.v *= .5; }
          row.y.x = clamp(row.y.x, -lim * .65, lim * .65);
        }
        sp(C.look, C.asm ? 0 : clamp(C.bx.v / 220, -1, 1), .18, .95, h);   // it looks where it goes
      }
      C.t += dt;
    }
    const mid = G => G.foot - C.A.H * G.rowH * .5;
    function disk(dt, G) {
      const cy = mid(G), k = C.sc.x;
      for (const o of C.orb) {
        o.a += o.dir * o.sp * dt; const r = (o.r * C.spin + Math.sin(C.t * .8 + o.ph) * 2.5) * k;
        sp(o.X, C.bx.x + Math.cos(o.a) * r * 1.45, o.resp, .8, dt); sp(o.Y, cy + Math.sin(o.a) * r * .38 + Math.cos(o.a) * r * .1, o.resp, .8, dt);
        if ((o.swap -= dt) < 0) { o.swap = rnd(1.5, 5.5); o.ch = GL[(Math.random() * GL.length) | 0]; }
      }
      if (C.phase !== 'carry' || C.spin < .5) return;
      if ((C.eject += dt) > .6) {   // a character slips off the disk
        C.eject = 0; const o = C.orb[(Math.random() * C.orb.length) | 0], tang = o.a + o.dir * Math.PI / 2, v = rnd(24, 52);
        parts.push({ x: o.X.x, y: o.Y.x, vx: Math.cos(tang) * v * 1.45, vy: Math.sin(tang) * v * .5 - 8, life: 0, max: rnd(1.1, 1.8), color: o.col, ch: o.ch, drag: 1.2, curl: rnd(0, TAU) });
      }
      if ((C.ember -= dt) < 0) {   // a spark leaves the tip
        C.ember = rnd(.2, .5); const c = cell(8, 0, G);
        parts.push({ x: c.x + rnd(-2, 4), y: c.y + rnd(0, 6), vx: rnd(-10, 10) - C.bx.v * .05, vy: rnd(-36, -18), life: 0, max: rnd(.7, 1.3), color: C.A.cols[(Math.random() * Math.min(3, C.A.cols.length)) | 0], drag: 1, curl: rnd(0, TAU), tw: rnd(0, TAU), s: 2 });
      }
    }
    function orbit(front) {
      if (C.spin < .01) return;
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.font = (front ? 10 : 8) + 'px Consolas, monospace';
      for (const o of C.orb) {
        if ((Math.sin(o.a) > 0) !== front) continue;
        ctx.globalAlpha = clamp(o.al * (front ? .9 : .45) * (.75 + .25 * Math.sin(C.t * 1.3 + o.ph)) * (aim ? 1.1 : .85) * C.spin, 0, 1);
        ctx.fillStyle = o.col; ctx.fillText(o.ch, o.X.x, o.Y.x); spot(o.X.x, o.Y.x);
      }
      ctx.globalAlpha = 1;
    }
    function draw(dt, G) {
      const A = C.A, cy = mid(G), k = C.sc.x, lift = clamp((k - 1) / .14, 0, 1.6);
      mark(G.x0, cy, 96);
      ctx.imageSmoothingEnabled = true;
      if (lift > .02) { const sw = G.w * .5; ctx.globalAlpha = .26 * lift; ctx.drawImage(SHADOW, G.x0 - sw, G.foot + 9 + 6 * lift - sw * .22, sw * 2, sw * .44); }
      const gr = (62 + 5 * Math.sin(C.t * 3.1)) * k, ga = C.g * (.8 + .12 * Math.sin(C.t * 5.3) + .08 * Math.sin(C.t * 13.7));
      if (ga > .01) { ctx.globalAlpha = ga; ctx.drawImage(C.glow, G.x0 - gr, cy - gr * .96, gr * 2, gr * 2); }
      ctx.imageSmoothingEnabled = false; ctx.globalAlpha = 1;
      orbit(false);
      if (C.asm) {   // the pixels on their way from where the flame sat to their cells in the body
        let all = true; const late = C.t0 > 1 ? .5 : 1;
        for (const p of C.pix) {
          const c = cell(p.x, p.y, G), tx = c.x + G.pw / 2, ty = c.y + G.rowH / 2;
          ctx.fillStyle = p.c;
          if (p.ok) { ctx.fillRect(c.x, c.y, G.pw + .3, G.rowH + .5); continue; }
          all = false;
          if (!p.go) {
            if (C.t0 < p.wait) { ctx.fillRect(p.wx - C.PW / 2, p.wy - C.PW / 2, C.PW, C.PW); spot(p.wx, p.wy); continue; }
            p.go = true; p.ox.x = p.wx - tx; p.oy.x = p.wy - ty; p.ox.v = rnd(-26, 26) - C.bx.v; p.oy.v = rnd(-80, -30) - C.by.v;
          }
          sp(p.ox, 0, p.r * late, .86, dt); sp(p.oy, 0, p.r * late, .86, dt);
          if (Math.hypot(p.ox.x, p.oy.x) < .7 && Math.hypot(p.ox.v, p.oy.v) < 40) { p.ok = true; ctx.fillRect(c.x, c.y, G.pw + .3, G.rowH + .5); continue; }
          ctx.fillRect(tx + p.ox.x - G.pw / 2, ty + p.oy.x - G.pw / 2, G.pw, G.pw); spot(tx + p.ox.x, ty + p.oy.x);
        }
        if (all || C.t0 > 1.7) solid();
      } else {
        for (let i = 0; i < A.H; i++) { const c = cell(0, i, G); ctx.drawImage(A.b, 0, i, A.W, 1, c.x, c.y, G.w, G.rowH + .5); }
        const bt = C.t - C.blinkAt, closed = bt > 0 && bt < .15; if (bt > .15) C.blinkAt = C.t + rnd(2.4, 5.5);
        const sh = Math.round(C.look.x * C.calm); ctx.fillStyle = EYE;
        for (const e of A.eyes) { const c = cell(e.x + sh, e.y, G); if (!closed) ctx.fillRect(c.x, c.y, G.pw, G.rowH + .5); else if (e.low) ctx.fillRect(c.x, c.y + G.rowH * .45, G.pw, G.rowH * .4); }
      }
      orbit(true);
    }
    function solid() {   // the last pixel is in: one body from here
      if (!C.asm) return; C.asm = false;
      C.rows.forEach((r, i) => { r.y.v -= 26 * (1 - i / C.A.H); });
      const G = geom(); C.orb.forEach(o => { o.X.x = C.bx.x; o.Y.x = mid(G); o.X.v = o.Y.v = 0; });
    }

    function stepBody(dt) {
      C.t0 += dt;
      const ease = (v, to, rate) => v + (to - v) * (1 - Math.exp(-dt * rate));
      if (C.phase === 'carry') {
        // free: it floats just above the pointer. Over a target it goes to the middle of what will be recorded and the
        // pointer still steers it a little, so its place says "this one".
        const m = aim && frameOf(aim), bob = Math.sin(C.t * TAU * .46) * 2.6 + Math.sin(C.t * TAU * .46 * 1.618) * 1.1;
        let tx = P.x, ty = P.y - 10;
        if (m) { const cx = m.l + m.w / 2, cy = m.t + m.h / 2; tx = cx + clamp((P.x - cx) * .1, -26, 26); ty = cy + C.A.H * C.PW * .57 + clamp((P.y - cy) * .1, -18, 18); }
        C.held = ease(C.held, m ? 1 : 0, 3.5);
        physics(dt, tx, ty + bob, .5 + .3 * C.held, .98); sp(C.sc, 1.14 + .12 * C.held, .55, .82, dt);
        C.g = ease(C.g, 1, 3); if (!C.asm) C.spin = Math.min(1, C.spin + dt * 1.2);
      } else if (C.phase === 'fly') {
        const u = C.t - C.t1, T = C.T, leaf = Math.sin(u * 3.6) * C.sway * Math.exp(-u * C.decay);
        physics(dt, T.x + leaf, T.foot, C.r, C.z); sp(C.sc, T.s, .55, 1, dt);
        C.g = ease(C.g, 1, 3);
        if (C.rec) { if (!C.asm) C.spin = Math.min(1, C.spin + dt * 1.2); if ((Math.hypot(C.bx.x - T.x, C.by.x - T.foot) < 2.5 && Math.hypot(C.bx.v, C.by.v) < 26 && u > .18) || u > 1.8) return melt(); }
        else { C.spin = Math.max(0, C.spin - dt / .9);
          if ((Math.abs(C.by.x - T.foot) < 1.2 && Math.abs(C.bx.x - T.x) < 6 && Math.hypot(C.bx.v, C.by.v) < 24 && u > .6) || u > 2.8) land(); }
      } else {   // settle at home: come to rest exactly where the page draws the flame next
        const u = C.t - C.t1, T = C.T, len = .42;
        physics(dt, T.x, T.foot, .26, 1); sp(C.sc, T.s, .26, 1, dt);
        C.calm = 1 - clamp((u - .1) / (len - .12), 0, 1) ** 2; C.spin = 0; C.g = ease(C.g, .3, 6);
        if (u >= len) { const d = C.done; C = null; d && d(); return; }
      }
      const G = geom(); disk(dt, G); draw(dt, G);
    }
    function land() {   // home again: a small puff
      solid();
      const T = C.T, cy = T.foot - C.A.H * C.PW * T.s * .5, cols = C.A.cols;
      C.rows.forEach((r, i) => { r.y.v += 60 * (i / C.A.H); });
      for (let i = 0; i < 10; i++) { const a = i / 10 * TAU + rnd(-.1, .1); parts.push({ x: T.x, y: cy + 14, vx: Math.cos(a) * 46, vy: Math.sin(a) * 16, life: 0, max: .7, color: cols[i % cols.length], drag: 2.4, s: 2 }); }
      C.phase = 'settle'; C.t1 = C.t;
    }
    // the drop: the flame melts into the outlines. Its pixels let go from the outside in, drift out to the edges of
    // everything that will be recorded, shrink and fade into the line.
    function melt() {
      solid();
      const G = geom(), A = C.A, cx = C.bx.x, cy = mid(G), rs = C.targets.map(frameOf), n = rs.length, px = [], far = Math.hypot(G.w, A.H * G.rowH) / 2;
      let i = 0, end = 0;
      for (const p of C.pix) {
        const c = cell(p.x, p.y, G), sx = c.x + G.pw / 2, sy = c.y + G.rowH / 2, r = rs[i++ % n]; let ex, ey;
        if (cx > r.l && cx < r.l + r.w && cy > r.t && cy < r.t + r.h) {   // its own rect: straight out, so the edges fill evenly all around
          const a = Math.atan2(sy - cy, sx - cx) + rnd(-.3, .3), dx = Math.cos(a), dy = Math.sin(a);
          const k = Math.min(dx > 0 ? (r.l + r.w - cx) / dx : dx < 0 ? (r.l - cx) / dx : 1e9, dy > 0 ? (r.t + r.h - cy) / dy : dy < 0 ? (r.t - cy) / dy : 1e9);
          ex = cx + dx * k; ey = cy + dy * k;
        } else {   // another place: anywhere along its edges
          let s = Math.random() * 2 * (r.w + r.h);
          if (s < r.w) { ex = r.l + s; ey = r.t; } else if ((s -= r.w) < r.h) { ex = r.l + r.w; ey = r.t + s; } else if ((s -= r.h) < r.w) { ex = r.l + r.w - s; ey = r.t + r.h; } else { ex = r.l; ey = r.t + r.h - (s - r.w); }
        }
        const d = Math.hypot(ex - sx, ey - sy), q = { sx, sy, ex, ey, c: p.c, s: G.pw, t: -((1 - Math.hypot(sx - cx, sy - cy) / far) * .34 + rnd(0, .1)), dur: .72 + Math.min(.5, d * .0006) + rnd(0, .22), bend: rnd(-1, 1) * Math.min(46, d * .14), nx: -(ey - sy) / (d || 1), ny: (ex - sx) / (d || 1) };
        px.push(q); end = Math.max(end, q.dur - q.t);
      }
      for (const o of C.orb) {   // the code characters unwind off the disk
        const tang = o.a + o.dir * Math.PI / 2, v = rnd(26, 60);
        parts.push({ x: o.X.x, y: o.Y.x, vx: Math.cos(tang) * v * 1.4 + (o.X.x - cx) * .5, vy: Math.sin(tang) * v * .5 + (o.Y.x - cy) * .5, life: 0, max: rnd(.9, 1.5), color: o.col, ch: o.ch, drag: 1.6, curl: rnd(0, TAU) });
      }
      { const q = { box: freeBox(), r: frameOf(C.own), o: 0, to: 1, at: C.own.kind === 'tab' && C.own.at }; if (q.at) q.pl = tabOut(q); outs.push(q); } aim = null; lostAt = 0;   // the golden line hands over to the flame's own colour
      M = { px, t: 0, end, at: Math.max(.5, end - .42), done: C.done, line: A.line, glow: C.glow, x: cx, y: cy, r: 66 * C.sc.x, g: C.g };
      C = null;
    }
    function stepMelt(dt) {
      M.t += dt; const fade = rgb(M.line);
      const ga = M.g * Math.max(0, 1 - M.t / .7) ** 2;
      if (ga > .01) { ctx.imageSmoothingEnabled = true; ctx.globalAlpha = ga; ctx.drawImage(M.glow, M.x - M.r, M.y - M.r, M.r * 2, M.r * 2); ctx.imageSmoothingEnabled = false; mark(M.x, M.y, M.r + 2); }
      for (const p of M.px) {
        p.t += dt; if (p.t >= p.dur) continue;
        const u = clamp(p.t / p.dur, 0, 1), e = u < .5 ? 4 * u * u * u : 1 - (-2 * u + 2) ** 3 / 2, w = Math.sin(Math.PI * e) * p.bend;
        const x = p.sx + (p.ex - p.sx) * e + p.nx * w, y = p.sy + (p.ey - p.sy) * e + p.ny * w, s = p.s + (1.8 - p.s) * e;
        ctx.globalAlpha = u < .7 ? 1 : 1 - (u - .7) / .3; ctx.fillStyle = e > .6 ? `rgb(${fade})` : p.c;
        ctx.fillRect(Math.round((x - s / 2) * 2) / 2, Math.round((y - s / 2) * 2) / 2, s, s); spot(x, y);
      }
      ctx.globalAlpha = 1;
      if (M.done && M.t >= M.at) { const d = M.done; M.done = null; outs.forEach(o => { o.to = 0; }); d(); }   // the page's own outlines fade in now, these fade out under them
      if (M && M.t >= M.end && !M.done) M = null;
    }
    function stepParts(dt) {
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.font = '9px Consolas, monospace';
      for (let i = parts.length - 1; i >= 0; i--) {
        const p = parts[i]; p.life += dt; if (p.life >= p.max) { parts.splice(i, 1); continue; }
        if (p.life < 0) continue;
        if (p.curl != null) { p.curl += dt; p.vx += Math.sin(p.y * .045 + p.curl * 1.7) * 30 * dt; p.vy += Math.cos(p.x * .04 + p.curl * 1.3) * 18 * dt; }
        const k = Math.exp(-p.drag * dt); p.vx *= k; p.vy *= k; p.x += p.vx * dt; p.y += p.vy * dt;
        const u = p.life / p.max; spot(p.x, p.y); ctx.fillStyle = p.color;
        if (p.ch) { ctx.globalAlpha = Math.pow(1 - u, 1.4) * (.6 + .4 * Math.sin(p.life * 14)) * .5; ctx.fillText(p.ch, p.x, p.y); }
        else { ctx.globalAlpha = Math.pow(1 - u, 1.3) * (p.tw != null ? .65 + .35 * Math.sin(p.life * 13 + p.tw) : 1); ctx.fillRect(Math.round(p.x * 2) / 2 - p.s / 2, Math.round(p.y * 2) / 2 - p.s / 2, p.s, p.s); }
      }
      ctx.globalAlpha = 1;
    }

    // ---- what will be recorded: DOM parts that only change transform and opacity ----
    const fx = el('div', 'fl-fx', stage);
    const N = c => ({ e: el('div', c, fx), tf: '', op: 0 });
    const put = (n, tf, op) => { if (op < .004) op = 0; else op = Math.round(op * 400) / 400; if (op && n.tf !== tf) n.e.style.transform = n.tf = tf; if (n.op !== op) n.e.style.opacity = n.op = op; };
    const box = (pre, th, out) => ({ th, out, n: ['t', 'r', 'b', 'l'].map(s => N(pre + '-' + s)) });
    function putBox(b, r, op, open) {   // four bars around r; each is only stretched along its length, so the line keeps its width
      const [t, rt, bt, l] = b.n, sx = f2(r.w / 100), sy = f2(r.h / 100), x = f2(r.l), y = f2(r.t);
      put(t, `translate(${x}px,${f2(r.t - b.out)}px) scaleX(${sx})`, op); put(bt, `translate(${x}px,${f2(r.t + r.h - b.th + b.out)}px) scaleX(${sx})`, open ? 0 : op);
      put(l, `translate(${f2(r.l - b.out)}px,${y}px) scaleY(${sy})`, op); put(rt, `translate(${f2(r.l + r.w - b.th + b.out)}px,${y}px) scaleY(${sy})`, op);
    }
    const fill = (n, r, op) => put(n, `translate(${f2(r.l)}px,${f2(r.t)}px) scale(${f2(Math.max(0, r.w) / 100)},${f2(Math.max(0, r.h) / 100)})`, op);
    const R = r => ({ l: r.left, t: r.top, w: r.width, h: r.height });
    const R4 = () => ({ l: S(0), t: S(0), w: S(0), h: S(0) });
    const setR = (q, r) => { for (const k in q) { q[k].x = r[k]; q[k].v = 0; } };
    const stepR = (q, r, rr, z, dt) => { for (const k in q) sp(q[k], r[k], rr, z, dt); };
    const cur = q => ({ l: q.l.x, t: q.t.x, w: q.w.x, h: q.h.x });
    const grow = (r, d) => ({ l: r.l - d, t: r.t - d, w: r.w + 2 * d, h: r.h + 2 * d });
    const idOf = t => t.key || t.kind + '|' + t.label;
    // what a target records (the page's recRect rule): for one tab the page under the tab bar, else the whole rect
    function frameOf(t) {
      const r = R(t.rect);
      if (t.kind === 'tab' && t.at) { const y = t.at.top + t.at.height; return { l: r.l, t: y, w: r.w, h: r.t + r.h - y }; }
      return r;
    }

    let aim = null, lostAt = 0, work = { l: 0, t: 0, w: VW(), h: VH() }, tabBox = null;
    const zone = { box: box('fl-z', 36, 0), R: R4(), o: 0 };
    const dimL = N('fl-dim'), dimR = N('fl-dim');
    const main = { box: box('fl-a', 38, 14), R: R4(), o: 0 };
    const bridge = N('fl-bridge'), cap = { tint: N('fl-tint'), box: box('fl-a', 38, 14), R: R4(), o: 0 };
    const outs = [], spare = [];   // the outlines of the other places of a drop with several targets
    // a tab and its page: one joined path (gold while aiming, the flame's colour for the drop's handover)
    const tabAim = pathLine(fx, 'rgb(var(--fl-l))', 'rgba(var(--fl-g),.45)'); tabAim.op(0);
    const tabOuts = [];
    const tabOut = (o) => { const pl = pathLine(fx, 'rgb(var(--fl-l))', 'rgba(var(--fl-g),.6)'); pl.set(tabShape({ left: o.r.l, top: o.r.t, width: o.r.w, height: o.r.h }, o.at)); pl.op(0); return pl; };
    const freeBox = () => spare.pop() || box('fl-e', 38, 14);

    function stepFx(dt) {
      clock += dt;
      if (lostAt && clock - lostAt > .09) { aim = null; lostAt = 0; }
      const t = aim, carry = !!C && C.phase === 'carry', landing = !carry && !!t, ease = (v, to, rate) => v + (to - v) * (1 - Math.exp(-dt * rate));
      // the screen's edge: a faint band while carrying (where to drop for the whole screen), full when it is the target
      const scr = t && t.kind === 'screen';
      if (zone.o < .02) setR(zone.R, work);
      stepR(zone.R, scr ? R(t.rect) : work, .5, 1, dt);
      zone.o = ease(zone.o, scr ? 1 : carry ? (t ? .28 : .4) : 0, 4.5);
      putBox(zone.box, cur(zone.R), zone.o * (.88 + .12 * Math.sin(clock * 1.9)));
      // the outline: like the recording's, a little brighter; it breathes while aiming and holds still while the flame melts into it
      if (t) { const m = frameOf(t); if (main.o < .04) setR(main.R, scr && zone.o > .04 ? cur(zone.R) : grow(m, 7)); stepR(main.R, m, .6, .96, dt); }
      main.o = ease(main.o, t ? 1 : 0, t ? 6 : M ? 3 : 4.6);
      const breath = main.o * (landing ? 1 : .86 + .14 * Math.sin(clock * TAU / 2.4));
      putBox(main.box, cur(main.R), breath * (1 - cap.o)); tabAim.op(breath * cap.o);   // a tab: the joined path instead of the box
      for (let i = outs.length - 1; i >= 0; i--) { const o = outs[i]; o.o = ease(o.o, o.to, o.to ? 3.2 : 4.6); if (o.pl) { o.pl.op(o.o); putBox(o.box, o.r, 0); } else putBox(o.box, o.r, o.o); if (!o.to && o.o < .004) { o.pl?.el.remove(); spare.push(o.box); outs.splice(i, 1); } }
      // one tab: its label lights up and lifts, joined to the outline; the other tabs dim
      const tab = t && t.kind === 'tab' && t.at;
      if (tab) { tabBox = R(t.rect); const a = R(t.at), up = a;
        if (cap.o < .04) setR(cap.R, a); stepR(cap.R, up, .6, .94, dt); }
      cap.o = ease(cap.o, tab ? 1 : 0, tab ? 6 : M ? 3 : 4.6);
      if (tabBox) { const c = cur(cap.R), b = tabBox, h = c.t + c.h - b.t;
        fill(cap.tint, c, cap.o * .55); putBox(cap.box, c, 0);
        const m = cur(main.R); tabAim.set(tabShape({ left: m.l, top: c.t + c.h, width: m.w, height: m.t + m.h - c.t - c.h }, { left: c.l, top: c.t, width: c.w, height: c.h }));
        fill(dimL, { l: b.l, t: b.t, w: c.l - b.l, h }, cap.o); fill(dimR, { l: c.l + c.w, t: b.t, w: b.l + b.w - c.l - c.w, h }, cap.o); }
      return !!t || carry || outs.length > 0 || zone.o > .004 || main.o > .004 || cap.o > .004;
    }

    function frame(now) {
      const dt = Math.min(.04, (now - (last || now)) / 1000); last = now;
      wipe(); stepParts(dt);
      if (C) stepBody(dt);
      if (M) stepMelt(dt);
      const busy = stepFx(dt);
      if (C || M || parts.length || busy) raf = win.requestAnimationFrame(frame); else { raf = 0; last = 0; wipe(); }
    }
    const kick = () => { if (!raf) { last = 0; raf = win.requestAnimationFrame(frame); } };
    // once, at load: let the browser set up the canvas and the outline's layers, so the first grab has no hitch
    ctx.fillRect(0, 0, 1, 1); ctx.clearRect(0, 0, 1, 1);
    const all = [...fx.children]; all.forEach(e => { e.style.opacity = .01; });
    win.requestAnimationFrame(() => win.requestAnimationFrame(() => all.forEach(e => { if (+e.style.opacity === .01) e.style.opacity = 0; })));
    return { start, move, drop, cancel };
  }

  function tabShape(page, tab) {
    // half a pixel in on every side, so the 1 px line stays inside the window
    const L = page.left + .5, T = page.top, R = page.left + page.width - .5, B = page.top + page.height - .5, a = Math.max(L, tab.left + .5), b = Math.min(R, tab.left + tab.width - .5), u = tab.top + .5;
    return `M${L} ${T}H${a}V${u}H${b}V${T}H${R}V${B}H${L}Z`;
  }
  // an outline drawn as one path: a 1.5 px line and a soft glow that fades out, sharp corners
  function pathLine(parent, line, glow, z) {
    const NS = 'http://www.w3.org/2000/svg', sv = document.createElementNS(NS, 'svg');
    sv.setAttribute('width', innerWidth); sv.setAttribute('height', innerHeight); sv.setAttribute('class', 'pl');
    Object.assign(sv.style, { position: 'absolute', left: 0, top: 0, overflow: 'visible', pointerEvents: 'none', zIndex: z || 'auto' });
    const fid = 'pl' + Math.random().toString(36).slice(2, 8), f = document.createElementNS(NS, 'filter');
    f.setAttribute('id', fid); f.setAttribute('x', '-10%'); f.setAttribute('y', '-10%'); f.setAttribute('width', '120%'); f.setAttribute('height', '120%');
    const bl = document.createElementNS(NS, 'feGaussianBlur'); bl.setAttribute('stdDeviation', 3); f.append(bl); sv.append(f);
    const mk = (w, c, extra) => { const q = document.createElementNS(NS, 'path'); q.setAttribute('fill', 'none'); q.style.stroke = c; q.setAttribute('stroke-width', w); q.setAttribute('stroke-linejoin', 'miter'); if (extra) q.setAttribute('filter', 'url(#' + fid + ')'); sv.append(q); return q; };
    const g1 = mk(4, glow, true), ln = mk(1, line);
    parent.append(sv);
    return { el: sv, set(d) { g1.setAttribute('d', d); ln.setAttribute('d', d); }, op(o) { sv.style.opacity = o; } };
  }
  // what a target records: a tab only its page under the tab bar, anything else its whole rect
  function recRect(t) {
    if (t.kind !== 'tab' || !t.at) return t.rect;
    const y = t.at.top + t.at.height; return { left: t.rect.left, top: y, width: t.rect.width, height: t.rect.top + t.rect.height - y };
  }

  const FlameRec = (() => {
    let stage = null, layer = null, flight = null, press = null, live = null, poll = 0, follow = 0, badgeEl = null;
    const picks = new Map();
    const NS = 'http://www.w3.org/2000/svg';
    const sv = (t, at, p) => { const n = document.createElementNS(NS, t); for (const k in at) n.setAttribute(k, at[k]); if (p) p.append(n); return n; };
    const sleep = ms => new Promise(r => setTimeout(r, ms));
    const CSS2 = `
      .fr-stage { position: fixed; inset: 0; z-index: 2608; pointer-events: none; }
      .fr-recs { position: fixed; inset: 0; z-index: 2606; pointer-events: none; }
      .fr-recs > svg { position: absolute; left: 0; top: 0; overflow: visible; pointer-events: none; transition: opacity .4s; }
      /* the sweep lights: a dash that runs once round the shape (Erik, 2026-12-14: slow, thinning out at both ends) */
      .fr-sweep { animation: fr-sweep var(--dur, 9s) linear infinite; }
      @keyframes fr-sweep { from { stroke-dashoffset: var(--o0, 0px); } to { stroke-dashoffset: calc(var(--o0, 0px) - var(--len)); } }
      /* the recording's flame on the recorded window's tab: grab it to move the recording */
      .fr-badge { position: fixed; width: 15px; height: 18px; overflow: hidden; cursor: grab; pointer-events: auto; z-index: 2607; filter: drop-shadow(0 0 4px var(--bc)); }
      .fr-badge canvas { display: block; width: 800%; height: 100%; image-rendering: pixelated; animation: fr-flick 1.12s steps(8) infinite; }
      @keyframes fr-flick { to { transform: translateX(-100%); } }
`;
    const docOf = () => document, win = () => window;
    function ensure() {
      const doc = docOf(), host = doc.querySelector('.monaco-workbench') || doc.body;
      if (!doc.getElementById('flame-rec-css')) doc.head.append(el('style', '', { id: 'flame-rec-css', textContent: CSS2 }));
      if (!layer || !layer.isConnected) { layer = el('div', 'fr-recs'); host.append(layer); }
      if (!stage || !stage.isConnected) { stage = el('div', 'fr-stage'); host.append(stage); flight = null; }
      if (!flight) flight = makeFlight(stage, doc, workRect);
    }
    const R0 = n => { const r = n.getBoundingClientRect(); return { left: r.left, top: r.top, width: r.width, height: r.height }; };
    function workRect() { const p = docOf().querySelector('.part.editor'); return p ? R0(p) : { left: 0, top: 0, width: innerWidth, height: innerHeight }; }
    const labelOf = g => (g.querySelector('.tab.active .label-name') || g.querySelector('.tab .label-name'))?.textContent?.trim() || 'window';
    const isBrowser = n => !!n.closest('.agent-browser-page, .agent-browser-chrome, .agent-browser-float');
    const tabKey = tab => tab.getAttribute('aria-label') || tab.textContent;
    const activeTab = g => { const t = g.querySelector('.tab.active'); return t && t.getBoundingClientRect().width > 4 ? t : null; };
    // what is under the pointer: a browser tab, the screen's edge, a window (an editor group, drawn as its tab and body)
    function targetAt(x, y) {
      const doc = docOf(), W = innerWidth, H = innerHeight, EDGE = 16;
      const stack = doc.elementsFromPoint(x, y).filter(n => !n.closest('.fr-stage, .fr-recs, .mw-root, .fr-isl'));
      const tab = stack.map(n => n.closest?.('.tab')).find(Boolean);
      if (tab && isBrowser(tab)) {
        const g = tab.closest('.editor-group-container');
        if (g) return tabTarget(g, tab);
      }
      if (x < EDGE || y < EDGE || x > W - EDGE || y > H - EDGE) return { kind: 'screen', key: 'screen', label: 'Whole screen', rect: { left: 0, top: 0, width: W, height: H } };
      if (browser?.window && inR(browser.window, x, y)) {   // over the browser (measured when the grab started)
        const h = browserHost(browser);
        if (h && !h.el.closest('.agent-browser-min')) return browserTarget(h, browser.front && inR(pageOf(hostRect(h), browser.page.top - browser.window.top, 1), x, y) ? 'tab' : 'whole');
      }
      const g = stack.map(n => n.closest?.('.editor-group-container')).find(Boolean);
      return g ? windowTarget(g) : null;
    }
    // The editor's own browser (Tern, a native window over the panel's .browser-container): its tab strip and toolbar
    // are not in this page, so over the page = the tab in front, anywhere else on the panel = the whole browser
    // (Erik, 2026-12-17: "record the whole window or separate tabs"). browser: the extension's answer, measured once a grab starts.
    let browser = null;
    const inR = (r, x, y) => x >= r.left && x <= r.left + r.width && y >= r.top && y <= r.top + r.height;
    // The browser's window is native, so it is found by where the extension says it is (b.window, CSS px): the host is
    // the editor element under it that moves with it (the window's group), and off is how the native window sits on it.
    function browserHost(b) {
      if (!b?.window) return null;
      const w = b.window, area = r => Math.max(0, Math.min(r.right, w.left + w.width) - Math.max(r.left, w.left)) * Math.max(0, Math.min(r.bottom, w.top + w.height) - Math.max(r.top, w.top));
      let best = null, bestA = 0;
      for (const el of document.querySelectorAll('.browser-container, .editor-group-container')) { const a = area(el.getBoundingClientRect()); if (a > bestA * 1.02 || (a >= bestA * .98 && best && best.contains(el))) { best = el; bestA = a; } }
      if (!best || bestA < w.width * w.height * .5) return null;
      const r = best.getBoundingClientRect();
      return { el: best, off: { l: w.left - r.left, t: w.top - r.top, r: w.left + w.width - r.right, b: w.top + w.height - r.bottom } };
    }
    const hostRect = h => { const r = h.el.getBoundingClientRect(); return { left: r.left + h.off.l, top: r.top + h.off.t, width: r.width - h.off.l + h.off.r, height: r.height - h.off.t + h.off.b }; };
    // the page: under the bar (from the page's own height), 2 px in (the bar's height is rounded at odd zooms), left-aligned
    function pageOf(win, bar, wk) { return { left: win.left, top: win.top + bar + 2, width: win.width * wk, height: win.height - bar - 2 }; }
    function browserTarget(h, mode, b = browser) {
      const win = hostRect(h);
      if (mode === 'tab' && b?.front) {
        const bar = Math.max(0, b.page.top - b.window.top), wk = Math.min(1, b.page.width / b.window.width);
        return { kind: 'btab', key: 'btab:' + b.front.id, tabId: b.front.id, host: h, bar, wk, label: 'Browser tab · ' + (b.front.title || 'tab'), rect: pageOf(win, bar, wk), els: { g: h.el } };
      }
      return { kind: 'browser', key: 'browser', host: h, label: 'Browser', rect: win, els: { g: h.el } };
    }
    async function loadBrowser() { browser = await window.agentFlameRecord?.browser?.().catch(() => null) || null; if (browser && browser.ok === false) browser = null; return browser; }
    function windowTarget(g) {
      const at = activeTab(g);
      return { kind: at ? 'tab' : 'window', whole: true, browser: isBrowser(g), key: 'win:' + labelOf(g) + ':' + [...g.parentElement.children].indexOf(g), label: (isBrowser(g) ? 'Browser · ' : '') + labelOf(g), rect: R0(g), at: at ? R0(at) : null, els: { g } };
    }
    function tabTarget(g, tab) {
      return { kind: 'tab', key: 'tab:' + tabKey(tab), tabKey: tabKey(tab), label: 'Browser tab · ' + (tab.querySelector('.label-name')?.textContent?.trim() || 'tab'), rect: R0(g), at: R0(tab), els: { g, tab } };
    }
    // re-measure a place (windows move and resize while recording; a window's active tab can change)
    function liveTab(t) {
      const g = t.els.g;
      if (t.whole) return activeTab(g);
      if (t.els.tab?.isConnected) return t.els.tab;
      return (t.els.tab = [...g.querySelectorAll('.tab')].find(n => tabKey(n) === t.tabKey) || null);
    }
    function fresh(t) {
      if (t.kind === 'screen') return { ...t, rect: { left: 0, top: 0, width: innerWidth, height: innerHeight } };
      if (t.kind === 'browser' || t.kind === 'btab') return t.els.g.isConnected ? { ...t, rect: t.kind === 'btab' ? pageOf(hostRect(t.host), t.bar, t.wk) : hostRect(t.host) } : t;
      const g = t.els?.g; if (!g?.isConnected) return t;
      const tab = liveTab(t);
      return { ...t, kind: tab ? 'tab' : t.whole ? 'window' : t.kind, rect: R0(g), at: tab ? R0(tab) : null };
    }
    const gone = t => t.kind !== 'screen' && !!t.els && (!t.els.g.isConnected || (t.kind !== 'browser' && t.kind !== 'btab' && !t.whole && !liveTab(t)));
    // what a place records: a browser tab only its page under the tab bar, a window or the screen all of it
    // What is recorded is what the outline holds: below the tab bar (no tab, no flame, no empty bar beside them) and
    // 6 px in from the outline's line on every side, so neither the line nor its lights end up in the video
    // (Erik, 2026-12-16: "I should literally record what is outlined"). The whole screen is recorded whole.
    const IN = 6;
    // The part of a window that is really shown: its box cut to what its split view, the editor area and the status bar
    // show, and its bottom where its own content is still the topmost thing (some layouts draw a card border and a
    // strip under the window inside its box). The outline is drawn on this box and the recording is cut from it, so
    // both match the window as the user sees it (Erik, 2026-12-20: "the outline should completely match the window").
    const shownCache = new WeakMap();
    function shownBox(t) {
      const r0 = t.rect, key = [r0.left, r0.top, r0.width, r0.height, innerWidth, innerHeight].map(Math.round).join(',');
      const c = t.els?.g && shownCache.get(t.els.g);
      if (c && c.key === key && performance.now() - c.at < 500) return c.box;
      let x0 = Math.max(0, r0.left), y0 = Math.max(0, r0.top), x1 = Math.min(innerWidth, r0.left + r0.width), y1 = Math.min(innerHeight, r0.top + r0.height);
      for (let n = t.els?.g?.parentElement; n && n !== document.body; n = n.parentElement) {
        const b = n.getBoundingClientRect(); x0 = Math.max(x0, b.left); y0 = Math.max(y0, b.top); x1 = Math.min(x1, b.right); y1 = Math.min(y1, b.bottom);
        if (n.classList.contains('part')) break;
      }
      const sb = document.querySelector('.part.statusbar')?.getBoundingClientRect();
      if (sb && sb.height > 0 && sb.top < y1 && sb.bottom > y0) y1 = sb.top;
      const ec = t.els?.g?.querySelector('.editor-container'), xm = (x0 + x1) / 2;
      if (ec) for (let y = Math.floor(y1) - 1; y > y1 - 24; y--) { const n = document.elementFromPoint(xm, y); if (n && ec.contains(n)) { y1 = y + 1; break; } }
      const box = { left: x0, top: y0, width: x1 - x0, height: y1 - y0 };
      if (t.els?.g) shownCache.set(t.els.g, { key, at: performance.now(), box });
      return box;
    }
    const area = t => {
      if (t.kind === 'screen') return t.rect;
      // the browser's native window sits a few px inside the rect Windows reports (measured 2026-12-17: 4 px of editor on
      // the left and bottom, 2 on the right) and draws its own 4 px border: whole = the window with its border, tab = the page alone
      if (t.kind === 'browser') return { left: t.rect.left + 4, top: t.rect.top, width: t.rect.width - 6, height: t.rect.height - 4 };
      if (t.kind === 'btab') return { left: t.rect.left + 8, top: t.rect.top, width: t.rect.width - 14, height: t.rect.height - 8 };
      // exactly what the outline holds: inside its line (the line and its lights are LINE px wide, drawn on the box's edge)
      const r = bodyBox(t);
      return { left: r.left + LINE, top: r.top + LINE, width: Math.max(2, r.width - 2 * LINE), height: Math.max(2, r.height - 2 * LINE) };
    };

    // ---- a place's own shape: its tab on top of its body, the tab's corners rounded (Erik, 2026-12-14) ----
    // The outline is drawn on the box that is recorded (Erik, 2026-12-20: "what's outlined is exactly what I want
    // recorded"): a window's body under its tab bar, as it is shown; the browser 3 px outside its native window.
    const LINE = 4;
    function bodyBox(t) {
      const b = shownBox(t), y0 = t.kind === 'tab' && t.at ? Math.max(b.top, t.at.top + t.at.height) : b.top;
      return { left: b.left, top: y0, width: b.width, height: b.top + b.height - y0 };
    }
    function geomOf(t) {
      const o = t.kind === 'browser' || t.kind === 'btab' ? 3 : 0, sh = t.kind === 'tab' || t.kind === 'window' ? bodyBox(t) : t.rect;
      const r = { left: sh.left - o, top: sh.top - o, width: sh.width + 2 * o, height: sh.height + 2 * o };
      return { x0: r.left, y0: r.top, x1: r.left + r.width, y2: r.top + r.height };
    }
    function shapeD(g, i = .5) {
      const r = 3, x0 = g.x0 + i, x1 = g.x1 - i, y2 = g.y2 - i, y0 = g.y0 + i, A = (rr, x, y) => `A${rr} ${rr} 0 0 1 ${x} ${y}`;
      const tail = `V${y2 - r}${A(r, x1 - r, y2)}H${x0 + r}${A(r, x0, y2 - r)}Z`;
      if (g.tx1 == null) return `M${x0} ${y2 - r}V${y0 + r}${A(r, x0 + r, y0)}H${x1 - r}${A(r, x1, y0 + r)}` + tail;
      const y1 = g.y1, a = Math.max(x0, g.tx0 + i), b = Math.min(x1, g.tx1 - i), rt = Math.max(0, Math.min(7, (b - a) / 2, (y1 - y0) / 2));
      let d = `M${x0} ${y2 - r}`;
      d += a - x0 < 2 ? `V${y0 + rt}${A(rt, x0 + rt, y0)}` : `V${y1 + r}${A(r, x0 + r, y1)}H${a}V${y0 + rt}${A(rt, a + rt, y0)}`;
      d += x1 - b < 2 ? `H${x1 - rt}${A(rt, x1, y0 + rt)}` : `H${b - rt}${A(rt, b, y0 + rt)}V${y1}H${x1 - r}${A(r, x1, y1 + r)}`;
      return d + tail;
    }
    const mixG = (a, b, k) => { const o = {}; for (const key in b) o[key] = a[key] == null ? b[key] : a[key] + (b[key] - a[key]) * k; return o; };
    const sameG = (a, b) => !!a && Object.keys(b).every(k => Math.abs((a[k] ?? -1e9) - b[k]) < .25) && Object.keys(a).length === Object.keys(b).length;
    // a recording's outline: a still glow inside the shape, the 1 px line, two slow sweep lights along it
    function makeOutline(hex, glow = true) {
      const id = 'frc' + Math.random().toString(36).slice(2, 8), svg = sv('svg', { width: innerWidth, height: innerHeight }, layer);
      const defs = sv('defs', {}, svg), clip = sv('clipPath', { id }, defs), cp = sv('path', {}, clip);
      const f = sv('filter', { id: id + 'b', x: '-20%', y: '-20%', width: '140%', height: '140%' }, defs); sv('feGaussianBlur', { stdDeviation: 11 }, f);
      const f2 = sv('filter', { id: id + 's', x: '-20%', y: '-20%', width: '140%', height: '140%' }, defs); sv('feGaussianBlur', { stdDeviation: 4 }, f2);
      const g = sv('g', { 'clip-path': `url(#${id})` }, svg); if (!glow) g.style.display = 'none';   // an agent's recording: nothing drawn over the window it records
      const wash = sv('path', { fill: 'none', stroke: hex, 'stroke-width': 90, opacity: .16, filter: `url(#${id}b)` }, g);
      const haze = sv('path', { fill: 'none', stroke: shade(hex, 1.3), 'stroke-width': 26, opacity: .38, filter: `url(#${id}s)` }, g);
      const rim = sv('path', { fill: 'none', stroke: shade(hex, 1.7), 'stroke-width': 4, opacity: .55, filter: `url(#${id}s)` }, g);
      const line = sv('path', { fill: 'none', stroke: shade(hex, 1.45), 'stroke-width': 1 }, svg);
      // each light: five dashes round one centre, the longer ones thinner and fainter, so it thins out at both ends
      const LAYERS = [[1, .5, .35, shade(hex, 1.5)], [.7, .9, .5, shade(hex, 1.7)], [.45, 1.3, .7, '#fff'], [.25, 1.8, .85, '#fff'], [.1, 2.3, 1, '#fff']];
      const sw = [];
      [0, 1].forEach(i => LAYERS.forEach(([k, w, op, col]) => { const s = sv('path', { fill: 'none', stroke: col, 'stroke-width': w, 'stroke-linecap': 'round', opacity: op, class: 'fr-sweep' }, svg);
        s.style.filter = `drop-shadow(0 0 4px ${hex})`; s.k = k; s.i = i; sw.push(s); }));
      let geom = null, lenWas = 0;
      const o = {
        el: svg, get geom() { return geom; },
        set(gm) {
          if (sameG(geom, gm)) return; geom = gm; const d = shapeD(gm); [cp, wash, haze, rim, line].forEach(p => p.setAttribute('d', d));
          if (svg.getAttribute('width') != innerWidth) { svg.setAttribute('width', innerWidth); svg.setAttribute('height', innerHeight); }
          const L = sw[0].getTotalLength ? (sw[0].setAttribute('d', d), sw[0].getTotalLength()) : 0, same = Math.abs(L - lenWas) < 1; lenWas = L;
          sw.forEach(s => { s.setAttribute('d', d); if (same) return;   // the speed is only re-set when the length changes, so the lights don't jump while a window is dragged
            const D = Math.min(260, L * .16), len = D * s.k, dur = Math.max(9, L / 240);
            s.style.setProperty('--len', L + 'px'); s.style.strokeDasharray = `${len} ${L}`; s.style.setProperty('--o0', -(D - len) / 2 + 'px'); s.style.setProperty('--dur', dur + 's');
            s.style.animationDelay = (-s.i * dur / 2) + 's'; });
        },
        glide(to, ms = 650, done) { const from = geom, t0 = performance.now(); const step = now => { const u = Math.min(1, (now - t0) / ms), e = 1 - Math.pow(1 - u, 3); o.set(mixG(from, to(), e)); if (u < 1) requestAnimationFrame(step); else done && done(); }; requestAnimationFrame(step); },
        dim(on) { svg.style.opacity = on ? .3 : 1; },
        remove() { svg.style.opacity = 0; setTimeout(() => svg.remove(), 450); },
      };
      svg.style.opacity = 0; requestAnimationFrame(() => { svg.style.opacity = o.op ?? 1; });
      return o;
    }
    const outlineFor = (t, hex, op, glow) => { const o = makeOutline(hex, glow); o.op = op; o.set(geomOf(fresh(t))); return o; };

    // ---- picking several places: tap Shift over a window while carrying the flame (again: out); Backspace or Ctrl+Z: the last one out ----
    const list = () => [...picks.values()].map(v => v.t);
    const pick = t => { if (t && !picks.has(t.key)) picks.set(t.key, { t, o: outlineFor(t, press.hex, .6) }); };
    const unpick = key => { const v = picks.get(key); if (!v) return; v.o.remove(); picks.delete(key); };
    const togglePick = t => { if (t) picks.has(t.key) ? unpick(t.key) : pick(t); };
    const clearPicks = () => { picks.forEach(v => v.o.remove()); picks.clear(); };
    // the soul's pixels as rows of colours (the flight's input): the first frame of its sprite sheet
    function soulPixels(hex) {
      const pal = { b: shade(hex, 1.18), d: shade(hex, .72), l: shade(hex, 1.5), k: '#1a1a1e', w: '#d8c7a0' };
      return SOUL.map(row => [...row].map(ch => pal[ch] || null));
    }

    // ---- the grab: a new recording from the ring's camera, or moving the running one by its flame ----
    // o: { e (the pointerdown), soul (the element), agent: {name, version, color}, lift() (closes the ring) }
    function grab(o) {
      const hex = hexOf(o.agent.color);
      if (live && live.agent.name === o.agent.name) return begin(o.e, { hex, agent: live.agent, from: o.soul, moving: live, lift: o.lift });
      begin(o.e, { hex, agent: o.agent, from: o.soul, moving: null, lift: o.lift, own: true });
    }
    function grabMove(e, from) { if (live) begin(e, { hex: live.hex, agent: live.agent, from, moving: live, hide: true }); }
    function begin(e, src) {
      if (e.button !== 0 || press) return;
      e.preventDefault(); e.stopPropagation();
      ensure();
      const w = win(), hex = src.hex;
      press = { start: { x: e.clientX, y: e.clientY }, live: false, t: null, sticky: false, hex, src, from: R0(src.from) };
      if (docOf().querySelector('.browser-container')) loadBrowser();   // where the browser's page is, before the flame gets there
      const ownGroup = src.own ? docOf().elementsFromPoint(e.clientX, e.clientY).map(n => n.closest?.('.editor-group-container')).find(Boolean) : null;
      const L = [];
      const on = (type, fn) => { w.addEventListener(type, fn, true); L.push(() => w.removeEventListener(type, fn, true)); };
      press.off = () => L.forEach(f => f());
      const show = on => { if (src.hide) src.from.style.visibility = on ? '' : 'hidden'; };
      const swallow = k => { k.preventDefault(); k.stopPropagation(); };
      on('pointermove', m => {
        if (!press) return;
        const p = { x: m.clientX, y: m.clientY };
        if (!press.live) {
          if (!(m.buttons & 1) || Math.hypot(p.x - press.start.x, p.y - press.start.y) < 5) return;
          press.live = true; flight.start(soulPixels(hex), press.from, p); show(false); src.lift?.();
          if (src.moving) src.moving.parts.forEach(q => q.o.dim(true));
        }
        swallow(m);
        let t = targetAt(p.x, p.y);
        if (t && ownGroup && t.els?.g === ownGroup && Math.hypot(p.x - press.start.x, p.y - press.start.y) < 120) t = null;   // just lifted: not its own window yet
        press.t = t; press.p = p;
        flight.move(p, t, list());
      });
      on('pointerdown', d => { if (press?.sticky) swallow(d); });
      on('click', c => { if (press?.live) swallow(c); });
      on('pointerup', u => {
        if (!press) return;
        if (press.live) swallow(u);
        // let go with Shift held: the flame stays in hand; a click on a window picks it or takes it out again,
        // a click on empty space (or Enter) records the picked ones
        if (press.live && !src.moving && (u.shiftKey || press.sticky)) {
          if (!press.sticky) { press.sticky = true; return; }
          if (press.t) { togglePick(press.t); flight.move(press.p, press.t, list()); return; }
        }
        release(u.shiftKey);
      });
      on('keydown', k => {
        if (!press?.live) return;
        if ((k.key === 'Backspace' || ((k.ctrlKey || k.metaKey) && k.key.toLowerCase() === 'z')) && picks.size) { swallow(k); unpick([...picks.keys()].pop()); flight.move(press.p, press.t, list()); return; }
        if (k.key === 'Escape') { swallow(k); press.t = null; clearPicks(); release(false); return; }
        if (k.key === 'Shift' && !k.repeat && press.t && !src.moving) { togglePick(press.t); flight.move(press.p, press.t, list()); return; }   // tap Shift: pick, tap again: out
        if (k.key === 'Enter' && press.sticky) { swallow(k); release(false); return; }
        if (press.sticky) swallow(k);   // nothing typed into the windows while the flame is in hand
      });
      function release(shift) {
        const pr = press; if (!pr) return; press = null; pr.off();
        if (pr.live) { const sw = c => swallow(c); w.addEventListener('click', sw, true); setTimeout(() => w.removeEventListener('click', sw, true), 300); }   // the click that follows the drop
        if (!pr.live) { if (src.moving) pop(4000); return; }   // a click on a recording's flame: show its card
        const m = src.moving;
        if (m) {   // moving the running recording
          const back = () => { show(true); m.parts.forEach(q => q.o.dim(false)); };
          if (!pr.t || live !== m) return flight.cancel(back);
          const t = pr.t;
          return flight.drop(t, () => { back(); move(m, t, shift); }, [t]);
        }
        const ts = list(); if (pr.t && !picks.has(pr.t.key) && !pr.sticky) ts.push(pr.t);
        clearPicks();
        if (!ts.length) return flight.cancel(() => show(true));
        const at = pr.t && ts.some(t => t.key === pr.t.key) ? pr.t : ts[ts.length - 1];
        flight.drop(at, () => { show(true); record(src.agent, hex, ts); }, ts);
      }
    }

    // ---- recording ----
    // The recorder records one fixed area with one ffmpeg. A recording that moves (another window, a window added or
    // taken out, a window closed) saves the piece so far and goes on in a new piece at once; the island lists each piece.
    const fmt = s => Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0');
    const at = L => fmt((Date.now() - L.t0) / 1000);
    const labelsOf = L => L.parts.map(p => p.t.label).join(' + ');
    function addPart(L, t) { if (!L.parts.some(p => p.t.key === t.key)) L.parts.push({ t: fresh(t), o: outlineFor(t, L.hex, undefined, false) }); }   // no glow over the picture: it would be in the video
    function record(agent, hex, ts, opts = {}) {
      ensure();
      if (live) { done.unshift({ agent, hex, label: ts.map(t => t.label).join(' + '), piece: 1, secs: 0, error: `Not recorded: ${live.agent.name} is recording; stop that first`, at: Date.now() }); pop(5000); return; }
      const L = live = { agent, hex, parts: [], t0: Date.now(), pt0: Date.now(), piece: 1, log: [], opts };
      L.first = new Promise(r => { L.answer = r; });
      ts.forEach(t => addPart(L, t)); L.log.push('started on ' + labelsOf(L));
      draw();   // the island stays small: no card opens by itself (Erik, 2026-12-20)
      cancelAnimationFrame(follow); follow = requestAnimationFrame(tick);
      startPiece(L);
      return L.first;
    }
    const unionOf = rs => { const l = Math.min(...rs.map(r => r.left)), tp = Math.min(...rs.map(r => r.top));
      return { left: l, top: tp, width: Math.max(...rs.map(r => r.left + r.width)) - l, height: Math.max(...rs.map(r => r.top + r.height)) - tp }; };
    async function startPiece(L) {
      const api = window.agentFlameRecord;
      if (!api) { L.answer?.({ ok: false, error: 'the recorder is not in this build' }); return finish('the recorder is not in this build'); }
      L.parts.forEach(p => { p.t = fresh(p.t); });
      const rect = unionOf(L.parts.map(p => area(p.t)));
      const onScreen = !(L.opts.by && L.opts.by !== 'user') || L.parts.some(p => p.t.kind === 'screen');
      L.dirty = false; L.switching = true; L.label = labelsOf(L); L.area = { ...rect, sx: onScreen ? screenX : 0, sy: onScreen ? screenY : 0, dpr: devicePixelRatio * 100 }; L.moved = null;
      const { by, session, fps, reason, project, mic } = L.opts;
      const cap = L.opts.capMin || L.capMin, capMin = cap ? Math.max(0.1, cap - (Date.now() - L.t0) / 60000) : undefined;   // the cap is for the whole recording, every piece included
      const res = await api.start({ target: `${L.agent.name} ${L.agent.version || ''}`.trim(), label: L.label, rect, screen: L.parts.some(p => p.t.kind === 'screen'), browser: L.parts.every(p => p.t.kind === 'browser' || p.t.kind === 'btab'), mixed: L.parts.some(p => p.t.kind === 'browser' || p.t.kind === 'btab') && !L.parts.every(p => p.t.kind === 'browser' || p.t.kind === 'btab'), by, session, capMin, fps, reason, project, mic })
        .catch(e => ({ ok: false, error: String(e?.message || e) }));
      if (live !== L) { if (res && res.ok !== false && res.id) api.stop().catch(() => null); L.answer?.({ ok: false, error: 'stopped while starting' }); L.answer = null; return; }   // stopped while this piece was starting
      L.switching = false;
      L.answer?.(res || { ok: false, error: 'no answer' }); L.answer = null;
      if (!res || res.ok === false) return finish(res?.busy ? `already recording for ${res.target || res.by}` : res?.error || 'could not start');
      L.id = res.id; L.pt0 = Date.now(); if (!L.capMin && res.capSec) L.capMin = res.capSec / 60; draw();   // the recorder's own cap, kept for the next pieces
      if (L.dirty) return newPiece(L, null);   // moved again while this piece was starting
      clearInterval(poll); let n = 0;
      poll = setInterval(async () => {
        if (live !== L) return clearInterval(poll);
        draw();
        if (++n % 2 || L.switching || L.stopping) return;
        const bt = L.parts.find(p => p.t.kind === 'btab');
        if (bt) {   // a browser tab: recorded only while it is in front (checked every second: at most about a second of another tab)
          const b = await api.browserTab?.(bt.t.tabId).catch(() => null), front = b && b.ok !== false ? b.front : null;
          if (live !== L || L.switching || L.stopping) return;
          if (b?.gone) { L.log.push(bt.t.label.replace('Browser tab · ', '') + ' closed'); return stop(); }
          if (front === false && !L.paused) return pauseTab(L, bt);
          if (front === true && L.paused) return resumeTab(L, bt);
        }
        if (L.paused) return;
        const st = await api.state().catch(() => null);
        if (live === L && !L.switching && !L.stopping && !L.paused && st && (st.state === 'idle' || (st.id && L.id && st.id !== L.id))) finish(null);   // stopped elsewhere (the REC button, the time cap)
      }, 500);
    }
    async function pauseTab(L, bt) {
      L.paused = true; L.switching = true; L.log.push(bt.t.label.replace('Browser tab · ', '') + ' not in front: paused at ' + at(L)); bt.o.dim(true); draw();
      const id = L.id; await window.agentFlameRecord?.stop().catch(() => null);
      const d = entry(L); done.unshift(d); done.length = Math.min(done.length, 8); saved(d, await waitSaved(id));
      if (live === L) { L.switching = false; draw(); }
    }
    function resumeTab(L, bt) {
      L.paused = false; L.piece++; L.log.push('back in front: goes on at ' + at(L)); bt.o.dim(false);
      startPiece(L);
    }
    // wait until the recorder has saved a piece (it takes one recording at a time); its result: { id, state, dir }
    async function waitSaved(id) {
      const api = window.agentFlameRecord;
      for (let i = 0; i < 80; i++) { const st = await api?.state().catch(() => null); if (!st) return null; if (st.state === 'idle') return st.lastResult?.id === id ? st.lastResult : null; await sleep(250); }
      return null;
    }
    const entry = (L, error) => ({ id: L.id || null, agent: L.agent, hex: L.hex, label: L.label || labelsOf(L), piece: L.piece, secs: (Date.now() - L.pt0) / 1000, error: error ? 'Not recorded: ' + error : null, at: Date.now(), dir: null });
    function saved(d, r) { if (r?.dir) d.dir = r.dir; if (r?.state === 'failed') d.error = 'Not recorded: the recorder failed' + (r.error ? ' (' + r.error + ')' : ''); sig = ''; draw(); }
    // the next piece: save this one, then start again on the places as they are now
    async function newPiece(L, why) {
      if (why) L.log.push(why + ' at ' + at(L));
      if (L.paused && !L.switching) { draw(); return; }   // nothing records now: the next piece (on resume) takes the places as they are then
      if (L.switching) { L.dirty = true; draw(); return; }
      L.switching = true; draw();
      const api = window.agentFlameRecord, id = L.id;
      await api?.stop().catch(() => null);
      const d = entry(L); done.unshift(d); done.length = Math.min(done.length, 8);
      saved(d, await waitSaved(id));
      if (live !== L || L.stopping) return;
      if (L.paused) { L.piece++; L.switching = false; draw(); return; }   // the recorded tab is not in front: the next piece starts when it is back
      L.piece++; L.switching = false;
      startPiece(L);
    }
    function move(L, t, shift) {
      if (live !== L) return;
      const has = L.parts.find(q => q.t.key === t.key);
      if (shift && has && L.parts.length > 1) { has.o.remove(); L.parts = L.parts.filter(q => q !== has); newPiece(L, 'took out ' + t.label); }
      else if (shift && !has) { addPart(L, t); newPiece(L, 'added ' + t.label); }
      else if (shift) { L.log.push('a recording keeps at least one window'); pop(3000); }
      else if (!has || L.parts.length > 1) {
        const keep = L.parts[0]; L.parts.slice(1).forEach(q => q.o.remove()); L.parts = [keep];
        keep.t = fresh(t); keep.gliding = true; keep.o.glide(() => geomOf(keep.t), 700, () => { keep.gliding = false; });
        newPiece(L, 'moved to ' + t.label);
      }
      sig = ''; draw();
    }
    // follow the windows every frame: the outlines and the flame on the tab stay on them; a closed window drops out
    function tick() {
      follow = 0; const L = live; if (!L) return;
      const lost = L.parts.filter(p => gone(p.t));
      if (lost.length) {
        lost.forEach(p => p.o.remove()); L.parts = L.parts.filter(p => !lost.includes(p));
        const why = lost.map(p => p.t.label).join(' + ') + ' closed';
        if (!L.parts.length) { L.log.push(why); stop(); return; }
        newPiece(L, why);
      }
      for (const p of L.parts) { p.t = fresh(p.t); if (!p.gliding) p.o.set(geomOf(p.t)); }
      if (L.area && !L.switching && !L.stopping && !L.paused && !L.parts.some(p => p.gliding)) {
        const onScreen = !(L.opts.by && L.opts.by !== 'user') || L.parts.some(p => p.t.kind === 'screen');   // an agent's window capture follows the window by itself
        const u = unionOf(L.parts.map(p => area(p.t))), cur = { ...u, sx: onScreen ? screenX : 0, sy: onScreen ? screenY : 0, dpr: devicePixelRatio * 100 };
        // a new piece only for a real move or resize (12 px or more): small flickers of the measured box (a scrollbar,
        // a hover) split a recording for nothing (seen 2026-12-20: a 9 s gap in a recording of a window that never moved)
        const off = (a, b) => ['left', 'top', 'width', 'height', 'sx', 'sy', 'dpr'].some(k => Math.abs((a[k] ?? 0) - (b[k] ?? 0)) > 12);
        if (!off(cur, L.area)) L.moved = null;
        else if (!L.moved || off(cur, L.moved.r)) L.moved = { r: cur, at: performance.now() };
        else if (performance.now() - L.moved.at > 800) { L.moved = null; L.area = cur; newPiece(L, (L.parts.length > 1 ? 'the windows' : L.parts[0].t.label) + ' moved or resized'); }
      }
      placeBadge(L);
      follow = requestAnimationFrame(tick);
    }
    function placeBadge(L) {
      const p = L?.parts.find(q => q.t.kind === 'tab' && q.t.at);
      if (!p) { if (badgeEl) badgeEl.style.display = 'none'; return; }
      if (!badgeEl || !badgeEl.isConnected || badgeEl.hex !== L.hex) {
        badgeEl?.remove(); badgeEl = el('div', 'fr-badge'); badgeEl.hex = L.hex; badgeEl.title = 'The flame of the agent that records this window: drag it to move the recording';
        const c = el('canvas'); soulSheet(c, L.hex); badgeEl.append(c); badgeEl.style.setProperty('--bc', L.hex);
        badgeEl.addEventListener('pointerdown', e => grabMove(e, badgeEl)); layer.append(badgeEl);
      }
      const a = p.t.at; Object.assign(badgeEl.style, { display: '', left: Math.round(a.left + a.width + 3) + 'px', top: Math.round(a.top + (a.height - 18) / 2) + 'px' });
    }
    // ---- the recording island (Erik, 2026-12-14; the presentation's island, after Edward Luo's notch): a pill attached to
    // the top edge of the window. Idle it is small and quiet; while recording it shows the soul, a red dot, the agent and
    // the time. Hover opens it: the live recording (stop and save) and this session's recordings (open the video, open
    // the note). It pops open by itself for a few seconds when a recording is saved or fails. ----
    const done = [];   // this session's pieces: { agent, hex, label, piece, secs, dir, error }
    let isl = null, hover = false, popUntil = 0, popT = 0;
    const ISL_CSS = `
      .fr-isl { position: fixed; left: 50%; top: 0; transform: translateX(-50%); z-index: 2611; background: #050506; color: #e8e6df; border: 1px solid #26262c; border-top: 0;
        border-radius: 0 0 14px 14px; box-shadow: 0 8px 26px rgba(0,0,0,.55); overflow: hidden; width: 150px; height: 22px; font: 12px var(--mw-font, monospace);
        transition: width .4s cubic-bezier(.2,.9,.25,1), height .4s cubic-bezier(.2,.9,.25,1), opacity .2s; opacity: .55; }
      .fr-isl:hover, .fr-isl.on, .fr-isl.open { opacity: 1; }
      .fr-isl.on { width: 230px; height: 28px; }
      .fr-isl.open { width: 440px; height: var(--h, 160px); border-radius: 0 0 18px 18px; }
      .fr-isl .pl { height: 22px; display: flex; align-items: center; gap: 7px; padding: 0 12px; white-space: nowrap; color: #8d8a80; font-size: 11px; }
      .fr-isl.on .pl { height: 28px; color: #e8e6df; font-size: 12px; }
      .fr-isl.open .pl { display: none; }
      .fr-isl canvas.s { width: 12px; height: 16px; image-rendering: pixelated; }
      .fr-isl canvas.g { cursor: grab; }
      .fr-isl i { width: 7px; height: 7px; border-radius: 50%; background: #ff4d5e; animation: fr-blink 1s steps(2) infinite; flex: none; }
      .fr-isl i.ok { background: #7fd18b; animation: none; } .fr-isl i.bad { background: #e0a030; animation: none; }
      @keyframes fr-blink { 50% { opacity: .25; } }
      .fr-isl .tm { margin-left: auto; color: #8d8a80; }
      .fr-isl .bd { display: none; padding: 9px 10px 8px; } .fr-isl.open .bd { display: block; }
      .fr-isl .hd { display: flex; gap: 10px; color: #8d8a80; font-size: 11px; padding: 0 2px 7px; } .fr-isl .hd b { color: #e8e6df; }
      .fr-isl .cd { display: grid; grid-template-columns: 22px 1fr auto; gap: 3px 9px; align-items: center; padding: 7px 9px; margin-bottom: 5px; border-radius: 10px; background: #121216; border: 1px solid #1f1f26; }
      .fr-isl .cd .t { color: #f0ece2; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } .fr-isl .cd .u { color: #9a978e; font-size: 11px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; grid-column: 2 / 4; }
      .fr-isl .cd canvas.s { grid-row: span 2; width: 15px; height: 20px; }
      .fr-isl .bt { display: flex; gap: 5px; }
      .fr-isl button { font: inherit; font-size: 11px; color: #d8d4c8; background: #1d1d24; border: 1px solid #30303a; border-radius: 7px; padding: 2px 9px; cursor: pointer; }
      .fr-isl button:hover { border-color: #5a5a68; } .fr-isl button.main { background: #e8e6df; color: #111; border-color: #e8e6df; }
      .fr-isl .em { color: #6f6e78; font-size: 11px; padding: 2px 2px 4px; }`;
    function soulIcon(hex) { const c = el('canvas', 's'); c.width = 17; c.height = 22; const big = el('canvas'); soulSheet(big, hex); c.getContext('2d').drawImage(big, 0, 0, 17, 22, 0, 0, 17, 22); return c; }
    const grabIcon = hex => { const c = soulIcon(hex); c.classList.add('g'); c.title = 'Drag to move this recording to another window'; c.addEventListener('pointerdown', e => grabMove(e, c)); return c; };
    function island() {
      const doc = docOf();
      if (!doc.getElementById('flame-isl-css')) doc.head.append(el('style', '', { id: 'flame-isl-css', textContent: ISL_CSS }));
      if (isl && isl.isConnected) return isl;
      isl = el('div', 'fr-isl'); isl.title = '';
      isl.addEventListener('pointerenter', () => { hover = true; draw(); });
      isl.addEventListener('pointerleave', () => { if (press) return; hover = false; popUntil = 0; draw(); });
      isl.style.setProperty('--mw-font', 'Consolas, "Courier New", monospace');
      (doc.querySelector('.monaco-workbench') || doc.body).append(isl);
      return isl;
    }
    function pop(ms) { popUntil = Date.now() + ms; clearTimeout(popT); popT = setTimeout(draw, ms + 30); draw(); }
    let sig = '';
    function draw() {
      const box = island(), open = hover || Date.now() < popUntil;
      // rebuilt only when something changes (a rebuild under the pointer would swallow a click); the time updates in place
      const recent = done[0] && Date.now() - done[0].at < 6000;
      const key = [open, live ? [live.id, !!live.stopping, !!live.switching, live.parts.map(p => p.t.key).join(','), live.log.length].join(':') : '-', done.length, recent].join('|');
      if (key === sig && box.firstChild) { if (live?.time) live.time.textContent = at(live); return; }
      sig = key; box.textContent = '';
      const pl = el('div', 'pl'); box.append(pl);
      if (live) {
        pl.append(grabIcon(live.hex), el('i'), el('span', '', { textContent: live.agent.name }));
        live.time = el('span', 'tm', { textContent: at(live) }); pl.append(live.time);
      } else if (recent) { const d = done[0]; pl.append(el('i', d.error ? 'bad' : 'ok'), el('span', '', { textContent: d.error ? 'Not recorded' : 'Saved for ' + d.agent.name })); }
      else pl.append(el('span', '', { textContent: done.length ? `${done.length} recorded · hover` : 'no recordings' }));
      box.classList.toggle('on', !!live); box.classList.toggle('open', open);
      if (!open) return;
      const bd = el('div', 'bd'); box.append(bd);
      const hd = el('div', 'hd', {}); hd.append(el('b', '', { textContent: live ? '● 1 live' : 'Recordings' }), el('span', '', { textContent: done.filter(d => !d.error).length + ' saved this session' })); bd.append(hd);
      if (live) {
        const c = el('div', 'cd'); c.append(grabIcon(live.hex), el('span', 't', { textContent: live.agent.name + ' · ' + labelsOf(live) }));
        const bt = el('div', 'bt'), b = el('button', 'main', { textContent: live.stopping ? 'saving' : 'Stop and save' }); b.onclick = () => stop(); bt.append(b); c.append(bt);
        const tail = () => (live.paused ? ' · paused: the tab is not in front' : live.switching ? ' · next piece starting' : '') + (live.log.length ? ' · ' + live.log[live.log.length - 1] : '');
        const u = el('span', 'u', { textContent: 'recording · ' + at(live) + tail() }); c.append(u); bd.append(c);
        const pt = live.time, L = live; live.time = { set textContent(v) { if (pt) pt.textContent = v; if (live === L) u.textContent = 'recording · ' + v + tail(); } };
      }
      for (const d of done.slice(0, live ? 3 : 4)) {
        const c = el('div', 'cd'); c.append(soulIcon(d.hex), el('span', 't', { textContent: d.agent.name + (d.piece > 1 ? ' · piece ' + d.piece : '') + (d.error ? ' · not recorded' : ' · saved ' + fmt(d.secs)) }));
        const bt = el('div', 'bt');
        if (d.dir) {
          const v = el('button', '', { textContent: 'Video' }); v.onclick = () => window.agentFlameRecord?.open(d.dir + '\\video.mp4'); bt.append(v);
          const n = el('button', '', { textContent: 'Note' }); n.onclick = () => window.agentFlameRecord?.open(d.dir + '\\note.md'); bt.append(n);
        }
        c.append(bt, el('span', 'u', { textContent: d.error || d.label + ' · the note is made for ' + d.agent.name }));
        bd.append(c);
      }
      if (live) bd.append(el('div', 'em', { textContent: 'Drag the flame to another window to move the recording; Shift when you let go adds a window or takes one out.' }));
      else if (!done.length) bd.append(el('div', 'em', { textContent: "Double-click an agent's mascot, then drag the flame by its camera onto a window, a browser tab or the screen's edge." }));
      box.style.setProperty('--h', bd.scrollHeight + 22 + 'px');
    }
    async function stop() {
      const L = live; if (!L || L.stopping) return;
      L.stopping = true; draw();
      await window.agentFlameRecord?.stop().catch(() => null);
      finish(null);
    }
    async function finish(error) {
      clearInterval(poll); poll = 0; cancelAnimationFrame(follow); follow = 0;
      const L = live; live = null; if (!L) return;
      L.answer?.({ ok: false, error: error || 'stopped' }); L.answer = null;   // whoever waits for the first piece gets an answer
      L.parts.forEach(p => p.o.remove()); if (badgeEl) { badgeEl.remove(); badgeEl = null; }
      const d = done[0] && L.id && done[0].id === L.id ? done[0] : entry(L, error);   // stopped while the next piece was being prepared: that piece has its card already
      if (d !== done[0]) { done.unshift(d); done.length = Math.min(done.length, 8); }
      if (error) pop(5000); else draw();   // saved: the pill says so, no black card over the screen (Erik, 2026-12-20)
      if (!error && L.id) saved(d, await waitSaved(L.id));
    }
    // the island is there from the start, quiet, once the workbench is up
    const boot = (n = 0) => setTimeout(() => { if (!docOf().querySelector('.monaco-workbench') && n < 20) return boot(n + 1); try { draw(); } catch { } }, 3000);
    boot();
    const control = {
      targets() {
        return [...document.querySelectorAll('.editor-group-container')].flatMap((g, gi) => [...g.querySelectorAll('.tab')].map(tab => ({
          group: gi, label: tab.querySelector('.label-name')?.textContent?.trim() || tabKey(tab), active: tab.classList.contains('active'), browser: isBrowser(tab) })));
      },
      // o: { g (the group's element), tab (its label: a browser tab records only its page), agent: {name, version, color}, by, session, capMin }
      start(o) {
        ensure();
        if (live) return Promise.resolve({ ok: false, busy: true, target: live.agent.name, error: `already recording for ${live.agent.name}` });
        if (o.all) {   // every window in the editor's main area (the agents' windows), one area round them all
          const gs = [...document.querySelectorAll('.part.editor .editor-group-container')].filter(g => { const r = g.getBoundingClientRect(); return r.width > 40 && r.height > 40; });
          if (!gs.length) return Promise.resolve({ ok: false, error: 'no editor windows are open' });
          return record(o.agent, hexOf(o.agent.color), gs.map(windowTarget), { by: o.by, session: o.session, capMin: o.capMin, fps: o.fps, reason: o.reason, project: o.project, mic: !!o.mic });
        }
        if (o.screen) {   // the whole screen: an agent records what the user shows (the screen area, so everything on it is in the video)
          const t = { kind: 'screen', key: 'screen', label: 'Whole screen', rect: { left: 0, top: 0, width: innerWidth, height: innerHeight } };
          return record(o.agent, hexOf(o.agent.color), [t], { by: o.by, session: o.session, capMin: o.capMin, fps: o.fps, reason: o.reason, project: o.project, mic: !!o.mic });
        }
        if (o.browser) {   // the editor's own browser: whole, or the tab in front (the extension checked it is the one asked for)
          return Promise.resolve(window.agentFlameRecord?.browser?.()).then(b => {
            if (!b || b.ok === false) return { ok: false, error: (b && b.error) || 'the browser did not answer' };
            browser = b;
            const h = browserHost(b);
            if (!h) return { ok: false, error: 'the browser window is not over the editor (minimized, tucked away or hidden)' };
            if (o.browser === 'tab' && (!b.front || (o.tabId && b.front.id !== o.tabId))) return { ok: false, error: 'that browser tab is not in front' };
            return record(o.agent, hexOf(o.agent.color), [browserTarget(h, o.browser, b)], { by: o.by, session: o.session, capMin: o.capMin, fps: o.fps, reason: o.reason, project: o.project });
          });
        }
        const g = o.g; if (!g?.isConnected) return Promise.resolve({ ok: false, error: 'that window is not open' });
        if (g.ownerDocument !== document) return Promise.resolve({ ok: false, error: 'that window is in a popped-out editor window; move it back into the main window to record it' });
        const tab = o.tab && [...g.querySelectorAll('.tab')].find(n => (n.querySelector('.label-name')?.textContent?.trim() || tabKey(n)) === o.tab);
        if (o.page && !(tab && isBrowser(tab))) return Promise.resolve({ ok: false, error: `the browser tab "${o.tab}" is not drawn in its window` });
        const t = tab && isBrowser(tab) && o.page ? tabTarget(g, tab) : windowTarget(g);
        return record(o.agent, hexOf(o.agent.color), [t], { by: o.by, session: o.session, capMin: o.capMin, fps: o.fps, reason: o.reason, project: o.project });
      },
      stop, isLive: () => !!live,
      owner: () => live ? { by: live.opts.by || 'user', session: live.opts.session || null, id: live.id || null } : null,
    };
    return { grab, isLive: () => !!live, stop, targetAt, control, _test: { record, finish, list, picks, done, move, shapeD, geomOf, get live() { return live; } } };
  })();

  let cur = null;   // the open session: one at a time

  function open(o) {
    cur?.close(true);
    const doc = o.doc || document, win = doc.defaultView || window;
    // o.area: a double-click opened the brass ring in the middle of the agent's window (its terminal's box)
    // The ring's size (Erik, 2026-12-13: as large as the window allows): the ring fits the window, with room above it for
    // Voice's controls and below it for Mascot's (fixed-size buttons and words, see ringControls). Color's go to the right
    // of its needle when they fit there, else below the ring like Mascot's.
    const A = o.area, kk = A ? Math.max(.3, Math.min(1.05, (Math.min(A.width, A.height) / 2 - 8) / 300, (A.height / 2 - 74) / 293)) : 0;
    if (A) { o = { ...o, x: A.left + A.width / 2, y: A.top + A.height / 2 }; R0 = 92 * kk; R1 = 172 * kk; ARC = 140 * kk; DEAD = 0; }
    else { R0 = 40; R1 = 92; ARC = (R0 + R1) / 2; DEAD = 26; }
    const host = doc.querySelector('.monaco-workbench') || doc.body, focused = doc.activeElement;   // focus goes back there on close
    if (!doc.getElementById('mascot-wheel-css')) doc.head.append(el('style', '', { id: 'mascot-wheel-css', textContent: CSS + RING_CSS }));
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
    const size = A ? 600 * kk : (R1 + 30) * 2, wheel = el('canvas', 'mw-wheel'), dpr = win.devicePixelRatio || 1;
    wheel.width = wheel.height = size * dpr;
    Object.assign(wheel.style, { width: size + 'px', height: size + 'px' });
    // the dial holds the ring and the middle disc, so they fade out as one
    const dial = el('div', 'mw-dial');
    Object.assign(dial.style, { width: size + 'px', height: size + 'px', left: cx - size / 2 + 'px', top: cy - size / 2 + 'px' });
    let ring = null, veil = null;
    if (A) {
      veil = el('div', 'mwr-veil'); Object.assign(veil.style, { left: A.left + 'px', top: A.top + 'px', width: A.width + 'px', height: A.height + 'px' });
      root.append(veil);
      ring = brassRing(doc, kk); dial.append(ring.el); root.append(dial);
      win.requestAnimationFrame(() => { veil.classList.add('open'); ring.open(); });
      // starting the audio device stalls a frame for most of a second: never during the opening. The first ring of a
      // session opens silent and starts it afterwards (for its hover and pick ticks); later ones play the opening notes.
      if (actx) { try { ringSound.open(sound()); quiet(); } catch { } }
      else setTimeout(() => { if (!s.closed) try { sound(); quiet(); } catch { } }, 900);
      // the camera's soul: shown beyond the camera's needle while the camera is hovered
      const soul = s.soul = el('div', 'mwr-soul'), soulArt = el('canvas'); soul.append(soulArt);
      // the soul stays while the camera or the soul itself is hovered (or carried), and can be grabbed (Erik, 2026-12-13)
      let soulHide = 0;
      const soulOn = on => { clearTimeout(soulHide); if (on) soul.classList.add('in'); else soulHide = setTimeout(() => { if (!grab.C) soul.classList.remove('in'); }, 400); };
      soul.addEventListener('pointerenter', () => soulOn(true));
      soul.addEventListener('pointerleave', () => soulOn(false));
      soul.addEventListener('pointerdown', e => FlameRec.grab({ e, soul, agent: { name: agent.name, version: agent.version, color: agent.color }, lift: () => close() }));   // the flame recorder
      const cam = Object.keys(RING_SLOTS).indexOf('camera'), ca = RING_SLOTS.camera * Math.PI / 180;
      Object.assign(soul.style, { left: cx + Math.cos(ca) * 392 * kk + 'px', top: cy + Math.sin(ca) * 392 * kk + 'px' });   // past the camera's name
      root.append(soul);
      ring.branches.forEach((b, i) => {
        b.hit.addEventListener('pointerenter', () => {
          if (i === cam) { if (!soul.classList.contains('in')) soulSheet(soulArt, k()); soulOn(true); }
          if (sel !== i && !s.picker && !s.renaming) { sel = i; ring.lit(i); try { ringSound.hover(sound()); quiet(); } catch { } }
        });
        b.hit.addEventListener('pointerleave', () => { if (i === cam) soulOn(false); if (sel === i && !s.picker) { sel = -1; ring.lit(-1); } });
        b.hit.addEventListener('pointerdown', e => { e.preventDefault(); e.stopPropagation(); });
        b.hit.addEventListener('click', e => {
          e.stopPropagation();
          if (i === cam) return note('camera: not wired yet');
          if (s.picker || s.renaming) { if (i === s.slot) return; closePicker(true); endRename(); s.msg?.remove(); }   // another socket: switch to it
          pick(i);
        });
      });
    } else { dial.append(wheel); root.append(dial); }
    const hideDial = () => { if (ring) { ring.close(); veil?.classList.remove('open'); setTimeout(() => dial.remove(), 360); } else { dial.classList.add('out'); setTimeout(() => dial.remove(), 260); } };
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
      if (ring) return;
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
    let dragging = !A;
    const pick = i => { try { ringSound.pick(sound()); quiet(); } catch { } s.slot = i; ring?.lit(i); release(i); };
    // back to the plain ring after a pick, a cancel or a save: the ring stays open for the next change (Erik, 2026-12-13)
    function backToRing() {
      closePicker(true); endRename(); s.slot = -1; sel = -1; flatTo = 0;
      ring.flat(false); ring.lit(-1); if (s.cover) s.cover.style.visibility = ''; cover(agent.mascot, agent.color);
    }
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
      if (SLOTS[i] && SLOTS[i] !== 'name') { sel = -1; flatTo = 1; animate(); ring?.flat(true); ring?.lit(i); }   // its socket stays lit   // the wedges fade, the ring stays as the picker's ground
      else if (ring && SLOTS[i] === 'name') { ring.flat(true); ring.lit(i); }   // on the brass ring the ring stays while renaming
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
        Object.assign(s.cover.style, { left: size / 2 - R + 'px', top: size / 2 - R + 'px', width: 2 * R + 'px', height: 2 * R + 'px', background: ring ? 'transparent' : GROUND });
        if (ring) { dial.append(s.cover); Object.assign(s.cover.style, { pointerEvents: 'auto', cursor: 'grab' }); s.cover.addEventListener('pointerdown', pressMascot); }
        else dial.prepend(s.cover);   // under the old ring; on the brass ring's glass, where it can be grabbed
      }
      if (s.cover.dataset.k === key) return;
      const first = !s.cover.dataset.k;
      s.cover.dataset.k = key;
      for (const old of s.cover.children) { old.classList.add('old'); setTimeout(() => old.remove(), 300); }
      const c = el('canvas', first ? '' : 'enter');   // the first one grows in with the disc
      if (ring) { const f = fitPx(mascot, { r: R * 1.35, max: 9 * kk }); paintMascot(c, mascot, hexOf(color), Math.max(1, Math.floor(f * dpr)) / dpr, dpr); }   // its own shape (as the panel), larger, whole pixels
      else paintMascot(c, mascot, hexOf(color), fitPx(mascot, { r: R - 8, max: cell / 2 }), dpr);
      s.cover.append(c); c.getBoundingClientRect(); c.classList.remove('enter');
    }
    
    // ---------- grab the mascot in the middle (Erik, 2026-12-13): the Agent Sessions panel's "spore float" ----------
    // Press it and drag: its pixels lift off onto a soft body on springs that trails, wobbles, breathes, blinks and looks
    // where it goes, with a quiet disk of code characters. Let go: it drifts back, sways in like a leaf, lands with a ring
    // of its own colours and settles. Ported from the editor's agent-drop.js. A press without a drag is still a click.
    let carriedAt = 0;
    const grab = { C: null, fx: null, ctx: null, raf: 0, last: 0, parts: [], P: { x: 0, y: 0 }, press: null };
    const SUB = 1 / 240, GL = '{}()[];=+*<>/.:01#~', BH = ['#a9b7c6', '#cc7832', '#6a8759', '#6897bb', '#ffc66d'];
    const spring = (q, t, r, z, dt) => { const kq = (2 * Math.PI / r) ** 2, c = 4 * Math.PI * z / r; q.v += (-kq * (q.x - t) - c * q.v) * dt; q.x += q.v * dt; };
    const clampV = (v, a, b) => Math.max(a, Math.min(b, v));
    // What can be grabbed: an element to hide while it flies, its pixels, the colour of its eyes, its box.
    function coverSource() {
      const c = s.cover?.lastElementChild; if (!c) return null;
      const [mascot, color] = (s.cover.dataset.k || '').split(' '), off = doc.createElement('canvas');
      paintMascot(off, mascot, hexOf(color), 1, 1);
      return { hide: c, img: off, eye: INK, rect: c.getBoundingClientRect(), tint: hexOf(color) };
    }
    function soulSource() {   // the soul's first frame (17 x 22 pixels, drawn 3 px each)
      const art = s.soul?.firstElementChild; if (!art) return null;
      const off = doc.createElement('canvas'); off.width = 17; off.height = 22; off.getContext('2d').drawImage(art, 0, 0, 17, 22, 0, 0, 17, 22);
      return { hide: art, img: off, eye: '#1a1a1e', rect: s.soul.getBoundingClientRect(), tint: hexOf(agent.color) };
    }
    function grabStart(e, src) {
      if (!src) return false;
      const { img: off, eye: EYE, rect: r, tint } = src, c = src.hide;
      const W = off.width, H = off.height, d = off.getContext('2d').getImageData(0, 0, W, H).data, px = [];
      for (let y = 0; y < H; y++) { const row = []; for (let x = 0; x < W; x++) { const o4 = (y * W + x) * 4; row.push(d[o4 + 3] < 10 ? null : '#' + [d[o4], d[o4 + 1], d[o4 + 2]].map(v => v.toString(16).padStart(2, '0')).join('')); } px.push(row); }
      const Hh = px.length, eyes = []; px.forEach((row, y) => row.forEach((col, x) => { if (col === EYE) eyes.push({ x, y, c: col }); }));
      const body = doc.createElement('canvas'); body.width = W; body.height = Hh; const g = body.getContext('2d');
      px.forEach((row, y) => row.forEach((col, x) => { if (!col) return; g.fillStyle = col === EYE ? ([row[x - 1], row[x + 1]].find(n => n && n !== EYE) || tint) : col; g.fillRect(x, y, 1, 1); }));
      const PW = r.width / W, foot = r.top + Hh * (r.height / H);
      const C = grab.C = { A: { px, W, H: Hh, eyes, body, eye: EYE }, PW, dx: r.left + r.width / 2 - e.clientX, dy: foot - e.clientY,
        bx: { x: r.left + r.width / 2, v: 0 }, by: { x: foot, v: 0 }, rows: px.map(() => ({ x: { x: 0, v: 0 }, y: { x: 0, v: 0 } })), look: { x: 0, v: 0 }, lookHold: true,
        t: 0, t0: 0, blinkAt: 1.4 + Math.random() * 2, spin: 0, eject: 0, phase: 'assemble', home: { x: r.left + r.width / 2, y: foot }, canvas: c };
      C.orb = Array.from({ length: 22 }, () => { const rr = 15 + Math.pow(Math.random(), .8) * 34;
        return { a: Math.random() * 6.283, r: rr, dir: Math.random() < .72 ? 1 : -1, sp: .55 + 18 / rr, ph: Math.random() * 6.283, ch: GL[(Math.random() * GL.length) | 0],
          col: Math.random() < .25 ? tint : BH[(Math.random() * BH.length) | 0], al: .3 + Math.random() * .35, X: { x: C.bx.x, v: 0 }, Y: { x: C.by.x, v: 0 }, resp: .14 + rr / 190, swap: 1 + Math.random() * 4 }; });
      C.pix = []; px.forEach((row, py) => row.forEach((col, pxx) => col && col !== EYE && C.pix.push({ px: pxx, py, c: col, X: { x: r.left + (pxx + .5) * PW, v: (Math.random() - .5) * 60 },
        Y: { x: r.top + (py + .5) * PW, v: -110 * (.6 + Math.random() * .6) }, r: .2 + Math.random() * .1, wait: Math.hypot((pxx - W / 2) * .5, py - H / 2) * .02 + Math.random() * .05, locked: false })));
      if (!grab.fx) {
        grab.fx = el('canvas'); Object.assign(grab.fx.style, { position: 'fixed', left: 0, top: 0, width: '100vw', height: '100vh', zIndex: 2605, pointerEvents: 'none' });
        const dpr2 = win.devicePixelRatio || 1; grab.fx.width = win.innerWidth * dpr2; grab.fx.height = win.innerHeight * dpr2;
        grab.ctx = grab.fx.getContext('2d'); grab.ctx.setTransform(dpr2, 0, 0, dpr2, 0, 0); grab.ctx.imageSmoothingEnabled = false; host.append(grab.fx);
      }
      c.style.visibility = 'hidden';
      try { ringTone(sound(), 330, .06, .18, 0, 520, 'triangle'); quiet(); } catch { }
      if (!grab.raf) { grab.last = 0; grab.raf = win.requestAnimationFrame(grabFrame); }
      return true;
    }
    const geomG = C => ({ w: C.A.W * C.PW, rowH: C.PW * (1 + .03 * Math.sin(C.t * 2 * Math.PI / 2.9)), x0: C.bx.x, foot: C.by.x });
    function cellG(C, px, py, G = geomG(C)) { const r = C.rows[py], x = Math.round((G.x0 - G.w / 2 + r.x.x) * 2) / 2 + px * C.PW, y = G.foot - (C.A.H - py) * G.rowH + r.y.x; return { x: x + C.PW / 2, y: y + G.rowH / 2, w: C.PW, h: G.rowH + .5 }; }
    function physicsG(C, dt, tx, ty, r, z) {
      const H = C.A.H;
      for (let q = dt; q > 1e-6; q -= SUB) {
        const h = Math.min(SUB, q), px = C.bx.x, py = C.by.x; spring(C.bx, tx, r, z, h); spring(C.by, ty, r, z, h);
        const dx = C.bx.x - px, dy = C.by.x - py;
        C.rows.forEach((row, i) => { const up = 1 - i / Math.max(1, H - 1); row.x.x -= dx * up * .32; row.y.x -= dy * up * .18; spring(row.x, 0, .18 + up * .14, .5, h); spring(row.y, 0, .16 + up * .12, .55, h); });
        for (let i = H - 2; i >= 0; i--) { const row = C.rows[i], below = C.rows[i + 1].x.x, lim = C.PW * .55;
          if (row.x.x > below + lim) { row.x.x = below + lim; row.x.v *= .5; } else if (row.x.x < below - lim) { row.x.x = below - lim; row.x.v *= .5; }
          row.y.x = clampV(row.y.x, -C.PW * .35, C.PW * .35); }
        spring(C.look, C.lookHold ? 0 : clampV(C.bx.v / 420, -1, 1), .12, .9, h);
      }
      C.t += dt;
    }
    function spinG(C, dt) {
      for (const q of C.orb) { q.a += q.dir * q.sp * dt; const rr = q.r * C.spin + Math.sin(C.t * .8 + q.ph) * 3, tx = C.bx.x + Math.cos(q.a) * rr * 1.45, ty = C.by.x - C.A.H * C.PW * .5 + Math.sin(q.a) * rr * .38 + Math.cos(q.a) * rr * .1;
        for (let kq = dt; kq > 1e-6; kq -= SUB) { const h = Math.min(SUB, kq); spring(q.X, tx, q.resp, .72, h); spring(q.Y, ty, q.resp, .72, h); }
        if ((q.swap -= dt) < 0) { q.swap = 1.5 + Math.random() * 4; q.ch = GL[(Math.random() * GL.length) | 0]; } }
      C.eject += dt;
      if (C.eject > .32 && C.spin > .5) { C.eject = 0; const q = C.orb[(Math.random() * C.orb.length) | 0], tang = q.a + q.dir * Math.PI / 2, sp = 40 + Math.random() * 50;
        grab.parts.push({ x: q.X.x, y: q.Y.x, vx: Math.cos(tang) * sp * 1.45, vy: Math.sin(tang) * sp * .5 - 10, life: 0, max: .9 + Math.random() * .6, color: q.col, ch: q.ch, drag: 1.4, curl: Math.random() * 6.28 }); }
    }
    function drawG(C) {
      const ctx = grab.ctx, A = C.A, G = geomG(C);
      const orbit = front => { ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        for (const q of C.orb) { if ((Math.sin(q.a) > 0) !== front) continue; ctx.font = (front ? 10 : 8) + 'px ' + (o.font || 'monospace');
          ctx.globalAlpha = clampV(q.al * (front ? .95 : .45) * (.75 + .25 * Math.sin(C.t * 1.3 + q.ph)) * .9 * C.spin, 0, 1); ctx.fillStyle = q.col; ctx.fillText(q.ch, q.X.x, q.Y.x); }
        ctx.globalAlpha = 1; };
      orbit(false);
      for (let i = 0; i < A.H; i++) { const c = cellG(C, 0, i, G); ctx.drawImage(A.body, 0, i, A.W, 1, c.x - C.PW / 2, c.y - G.rowH / 2, G.w, G.rowH + .5); }
      const bt = C.t - C.blinkAt, closed = bt > 0 && bt < .14; if (bt > .14) C.blinkAt = C.t + 2.2 + Math.random() * 3.5;
      const shift = Math.round(C.look.x); ctx.fillStyle = C.A.eye;
      for (const e of A.eyes) { const c = cellG(C, e.x + shift, e.y, G), x = c.x - C.PW / 2, y = c.y - G.rowH / 2; if (closed) ctx.fillRect(x, y + G.rowH * .62, C.PW, G.rowH * .22); else ctx.fillRect(x, y, C.PW, G.rowH + .5); }
      orbit(true);
    }
    function grabFrame(now) {
      const ctx = grab.ctx, C = grab.C, dt = Math.min(.04, (now - (grab.last || now)) / 1000); grab.last = now;
      ctx.clearRect(0, 0, win.innerWidth, win.innerHeight);
      for (let i = grab.parts.length - 1; i >= 0; i--) { const q = grab.parts[i]; q.life += dt; if (q.life >= q.max) { grab.parts.splice(i, 1); continue; }
        if (q.curl != null) { q.curl += dt; q.vx += Math.sin(q.y * .045 + q.curl * 1.7) * 38 * dt; q.vy += Math.cos(q.x * .04 + q.curl * 1.3) * 22 * dt; }
        const kq = Math.exp(-q.drag * dt); q.vx *= kq; q.vy *= kq; q.x += q.vx * dt; q.y += q.vy * dt; const u = q.life / q.max;
        ctx.globalAlpha = Math.pow(1 - u, 1.4) * (.55 + .45 * Math.sin(q.life * 22)) * (q.ch ? .5 : 1); ctx.fillStyle = q.color;
        if (q.ch) { ctx.font = '9px ' + (o.font || 'monospace'); ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(q.ch, q.x, q.y); } else ctx.fillRect(Math.round(q.x - 1), Math.round(q.y - 1), 2, 2); }
      ctx.globalAlpha = 1;
      if (C) {
        C.t0 += dt; const P = grab.P;
        if (C.phase === 'assemble') {
          physicsG(C, dt, P.x + C.dx, P.y + C.dy, .3, .9); let done = true;
          for (const q of C.pix) { const tg = cellG(C, q.px, q.py);
            if (q.locked) { ctx.fillStyle = q.c; ctx.fillRect(tg.x - tg.w / 2, tg.y - tg.h / 2, tg.w, tg.h); continue; }
            if (C.t0 > q.wait) for (let k2 = dt; k2 > 1e-6; k2 -= SUB) { const h = Math.min(SUB, k2); spring(q.X, tg.x, q.r, .82, h); spring(q.Y, tg.y, q.r, .82, h); }
            if (C.t0 > q.wait && Math.hypot(q.X.x - tg.x, q.Y.x - tg.y) < 1.2) { q.locked = true; continue; }
            done = false; ctx.fillStyle = q.c; ctx.fillRect(q.X.x - C.PW / 2, q.Y.x - C.PW / 2, C.PW, C.PW); }
          if (done || C.t0 > 1.4) { C.phase = 'carry'; C.lookHold = false; C.rows.forEach((r, i) => { r.y.v -= 50 * (1 - i / C.A.H); }); C.orb.forEach(q => { q.X.x = C.bx.x; q.Y.x = C.by.x - C.A.H * C.PW * .5; }); }
        } else if (C.phase === 'carry') {
          const bob = Math.sin(C.t * 2 * Math.PI * .7) * 2.4 + Math.sin(C.t * 2 * Math.PI * .7 * 1.618);
          physicsG(C, dt, P.x + C.dx, P.y + C.dy + bob, .3, .9); C.spin = Math.min(1, C.spin + dt * 2); spinG(C, dt); drawG(C);
        } else if (C.phase === 'land') {
          const u = C.t - C.landT0, leaf = Math.sin(u * 5.2) * 14 * Math.exp(-u * 1.6), T = C.home;
          physicsG(C, dt, T.x + leaf, T.y, .62, .92); spinG(C, dt); C.spin = Math.max(0, 1 - u / .7); drawG(C);
          if ((Math.abs(C.by.x - T.y) < 1.2 && Math.abs(C.by.v) < 30 && u > .45) || u > 1.6) {
            C.rows.forEach((r, i) => { r.y.v += 140 * (i / C.A.H); });
            const cols = [...new Set(C.A.px.flat().filter(c => c && c !== C.A.eye))];
            for (let i = 0; i < 30; i++) { const a = i / 30 * Math.PI * 2; grab.parts.push({ x: T.x, y: T.y - 3, vx: Math.cos(a) * 160, vy: Math.sin(a) * 46, life: 0, max: .7, color: cols[i % cols.length], drag: 3 }); }
            try { ringTone(sound(), 220, .07, .25, 0, 165, 'triangle'); quiet(); } catch { }
            C.phase = 'settle'; C.settleT = C.t;
          }
        } else if (C.phase === 'settle') {
          physicsG(C, dt, C.home.x, C.home.y + Math.sin(C.t * 2 * Math.PI * .5) * 2, .5, .9); drawG(C);
          if (C.t - C.settleT > .34) { C.canvas.style.visibility = ''; grab.C = null; if (s.soul && !s.soul.matches(':hover')) s.soul.classList.remove('in'); }
        }
      }
      grab.raf = (grab.C || grab.parts.length) && !s.closed ? win.requestAnimationFrame(grabFrame) : 0;
      if (!grab.raf) { ctx.clearRect(0, 0, win.innerWidth, win.innerHeight); if (grab.C) { grab.C.canvas.style.visibility = ''; grab.C = null; } }
    }
    function pressGrab(e, target, source) {
      if (e.button !== 0 || grab.C) return;
      e.preventDefault(); e.stopPropagation();
      grab.press = { x: e.clientX, y: e.clientY, id: e.pointerId, live: false };
      try { target.setPointerCapture(e.pointerId); } catch { }   // a quick flick that leaves it at once still drags it
      const move = m => {
        grab.P.x = m.clientX; grab.P.y = m.clientY;
        if (!grab.press.live && Math.hypot(m.clientX - grab.press.x, m.clientY - grab.press.y) >= 5) {
          grab.press.live = grabStart(m, source());
        }
      };
      const up = () => {
        target.removeEventListener('pointermove', move); target.removeEventListener('pointerup', up); target.removeEventListener('pointercancel', up);
        const pr = grab.press; grab.press = null;
        if (pr?.live && grab.C) { carriedAt = Date.now(); grab.C.phase = 'land'; grab.C.landT0 = grab.C.t; grab.C.lookHold = true; }
      };
      target.addEventListener('pointermove', move); target.addEventListener('pointerup', up); target.addEventListener('pointercancel', up);
    }
    const pressMascot = e => pressGrab(e, s.cover, coverSource);

    // ---------- pickers: three on an arc under the mascot, the middle one in focus ----------
    async function openPicker(kind) {
      let list;
      if (kind !== 'voice') list = Object.keys(kind === 'color' ? COLORS : MASCOTS).map(n => ({ key: n }));
      else {
        const pool = await o.api.voices().catch(e => String(e.message || e));
        setTimeout(() => { try { if (!s.closed) sound(); } catch { } }, 700);   // ready before the pick, after the items are out
        if (s.closed) return;
        if (!Array.isArray(pool) || !pool.length) return note(Array.isArray(pool) ? 'no voices available' : pool), setTimeout(close, 2600);
        list = shuffled(pool).map(v => ({ key: v.id, ...v }));   // a fresh order every time
      }
      const p = s.picker = { kind, list, focus: Math.max(0, list.findIndex(x => x.key === agent[kind])), els: [], wheel: 0 };
      // Items are made as they come near the middle: the voice list has 700, and making them all stalls the opening.
      p.make = i => {
        if (p.els[i] || (ring && kind !== 'voice')) return;
        const it = list[i], d = el('div', 'mw-ai' + (kind === 'voice' ? ' v' : ''));
        d.style.setProperty('--glow', kind === 'color' ? hexOf(it.key) : kind === 'mascot' ? k() : '#ffb070');
        const c = el('canvas');
        if (kind === 'color') paintMascot(c, agent.mascot, hexOf(it.key), fitPx(agent.mascot, ITEM), dpr);
        else if (kind === 'mascot') paintMascot(c, it.key, k(), fitPx(it.key, ITEM), dpr);
        else { c.width = 80; c.height = 36; }
        d.append(c);
        d.addEventListener('pointerdown', e => { e.preventDefault(); e.stopPropagation(); });
        d.addEventListener('click', e => { e.stopPropagation(); i === p.focus ? choose() : setFocus(i, true); });
        d.style.left = cx + 'px'; d.style.top = (ring && kind === 'voice' ? cy - 293 * kk - 32 : cy) + 'px';   // flies out from the mascot (on the ring, appears up top)
        p.els[i] = d; root.append(d);
      };
      for (let o = -2; o <= 2; o++) p.make((p.focus + o + list.length) % list.length);
      p.first = true;
      if (ring) ringControls(p);
      win.requestAnimationFrame(() => { setFocus(p.focus, false); p.first = false; });   // nothing plays until the list moves
    }
    function place() {
      const p = s.picker, n = p.list.length, R = ARC, STEP = 50;   // on the ring's lower half
      for (let o = -2; o <= 2; o++) p.make((p.focus + o + n) % n);
      p.els.forEach((d, i) => {   // a sparse list: only the items made so far
        let off = i - p.focus; off = ((off % n) + n + Math.floor(n / 2)) % n - Math.floor(n / 2);
        const near = Math.abs(off) <= 1;
        // only the three in view and their two waiting neighbours are touched: 700 voices stay cheap
        if (Math.abs(off) > 2 && d.style.opacity === '0') return;
        if (ring && p.kind === 'voice') {   // Erik, 2026-12-13: one voice, up top, between its arrows
          const on = off === 0;
          d.style.left = cx + 'px'; d.style.top = cy - 293 * kk - 32 + 'px';
          d.style.opacity = on ? 1 : 0; d.style.pointerEvents = on ? 'auto' : 'none'; d.style.transitionDelay = '';
          d.classList.toggle('in', on); d.classList.toggle('focus', on);
          if (on) drawVoice(i);
          return;
        }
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
      p.focus = i; place(); p.ctl?.update();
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
        if (!ring) { dial.classList.add('burst'); hideDial(); }
        voiceLanded(doc, host, cx, cy);
      }
      await apply(kind === 'voice' ? { voice: { id: it.id, name: it.name } } : { [kind]: it.key });
    }
    // Erik, 2026-12-13: on the brass ring the pickers step with arrows beside the mascot, which changes in place;
    // its name shows under it. Enter, or a click on the mascot, picks; Esc or a click outside leaves it as it was.
    function ringControls(p) {
      // Erik, 2026-12-13: each picker's controls sit beyond its own needle, outside the ring (as the design page's stats):
      // Voice above, Color to the right, Mascot below. The mascot in the middle shows the colour or mascot being looked at.
      // buttons and words keep their size at any ring size, so the gaps are in pixels: the nearest arrow 30 px past the
      // needle's tip, the voice line 42 px above it, the mascot's arrows 36 px below it
      const voice = p.kind === 'voice', ctx2 = doc.createElement('canvas').getContext('2d'); ctx2.font = '700 13px ' + (o.font || 'monospace');
      const widest = voice ? 0 : Math.max(...p.list.map(it => ctx2.measureText(it.key).width));   // names never touch the arrows
      const tip = 293 * kk, off = voice ? 42 : Math.max(64 * kk, widest / 2 + 26);
      const roomRight = cx + tip + 30 + 2 * off + 22 <= A.left + A.width - 6;   // room for Color's controls right of its needle
      const [ax, ay] = { voice: [cx, cy - tip - 32], color: roomRight ? [cx + tip + 30 + off, cy] : [cx, cy + tip + 36], mascot: [cx, cy + tip + 36] }[p.kind], step = d => { const n = p.list.length; setFocus((p.focus + d + n) % n, true); try { ringSound.hover(sound()); quiet(); } catch { } };
      const arrow = (txt, d) => {
        const b = el('div', 'mwr-arrow ' + (d < 0 ? 'l' : 'r')); b.append(el('i'));
        Object.assign(b.style, { left: ax + d * off + 'px', top: ay + 'px' });
        b.addEventListener('pointerdown', e => { e.preventDefault(); e.stopPropagation(); });
        b.addEventListener('click', e => { e.stopPropagation(); step(d); });
        root.append(b); return b;
      };
      // the item's name: under the mascot; for a voice, above its line, with the count under the line
      const left = arrow('←', -1), right = arrow('→', 1), label = el('div', 'mwr-pick'), count = el('div', 'mwr-pick');
      // Colour and Mascot: the name between the arrows and the count under it, like a stat's value and its "of 100";
      // Voice: its line sits between the arrows, so the name goes above
      if (voice) { label.classList.add('v'); count.classList.add('v'); }
      Object.assign(label.style, { left: ax + 'px', top: (voice ? ay - 27 : ay - 9) + 'px', maxWidth: Math.min(voice ? 230 : 400, A.width - 16) + 'px', overflow: 'hidden', textOverflow: 'ellipsis' });
      Object.assign(count.style, { left: ax + 'px', top: ay + (voice ? 11 : 16) + 'px' });
      root.append(label, count);
      win.requestAnimationFrame(() => [left, right, label, count].forEach(n => n.classList.add('in')));
      if (p.kind !== 'voice' && s.cover) { s.cover.classList.add('pickable'); s.cover.onclick = e => { e.stopPropagation(); if (Date.now() - carriedAt > 300) choose(); }; }
      p.ctl = {
        els: [left, right, label, count],
        update() {
          const it = p.list[p.focus], n = el('small', '', { textContent: `${p.focus + 1} / ${p.list.length}` });
          label.replaceChildren(el('b', '', { textContent: voice ? it.name || it.key : it.key })); count.replaceChildren(n);
        },
      };
    }
    function closePicker(soft) {
      const p = s.picker;
      if (!p) return;
      if (p.ctl) { p.ctl.els.forEach(n => { n.classList.remove('in'); setTimeout(() => n.remove(), 250); }); if (s.cover) { s.cover.classList.remove('pickable'); s.cover.onclick = null; } }
      s.picker = null; stopClip(soft);
      // only the items in view fly back; the rest (up to 700 voices) just go, or the pick stalls a frame
      p.els.forEach(d => {
        if (d.style.opacity === '0' || !d.style.opacity) return d.remove();
        d.style.transitionDelay = ''; d.classList.remove('in', 'focus'); d.style.opacity = 0; d.style.left = cx + 'px'; d.style.top = cy + 'px';
        setTimeout(() => d.remove(), 340);
      });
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
      A.ctx = sound();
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
      if (A) {   // inside the agent's window: the subline field gives way to the window's right edge
        const room = A.left + A.width - r.left - 10;
        tag.style.maxWidth = room + 'px'; sb.i.style.width = `min(40ch, ${Math.max(120, room - 52)}px)`;
      }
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
        if (Object.keys(change).length) apply(change); else if (ring) backToRing(); else close();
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
      if (ring) { if (ok) backToRing(); return; }   // the ring stays open for the next change; a failure keeps its note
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
        else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); ring ? backToRing() : close(); }
        return;
      }
      // while the wheel is open nothing reaches the terminal behind it (focus stays there: the press was held back)
      e.preventDefault(); e.stopPropagation();
      if (e.key === 'Escape') { if (dragging) { dragging = false; release(-1); } else if (ring && s.picker) backToRing(); else close(); return; }
      const p = s.picker;
      if (!p) {
        if (ring && !s.renaming) {
          const to = { ArrowUp: 0, ArrowRight: 1, ArrowDown: 2, ArrowLeft: 3 }[e.key];
          if (to != null) { sel = to; ring.lit(to); try { ringSound.hover(sound()); quiet(); } catch { } }
          else if (e.key === 'Enter' && sel >= 0) pick(sel);
        }
        return;
      }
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
      if (dragging || s.applying || s.renaming?.tag.contains(e.target) || s.picker?.els.some(d => d.contains(e.target)) || (ring && ring.el.contains(e.target))
        || s.picker?.ctl?.els.some(d => d.contains(e.target)) || (ring && s.cover?.contains(e.target)) || s.soul?.contains(e.target)) return;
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
      if (audio.an) setTimeout(() => audio.an.disconnect(), 250);   // after the clip's fade
      if (actx) quiet();
      closePicker(true);
      if (anim) win.cancelAnimationFrame(anim);
      if (grab.raf) win.cancelAnimationFrame(grab.raf); grab.fx?.remove();
      if (ring) try { ringSound.close(sound()); } catch { }
      hideDial();   // the ring and the middle fade out as one, over the real mascot (redrawn by now after a write)
      if (focused?.isConnected && (!doc.activeElement || doc.activeElement === doc.body || root.contains(doc.activeElement))) focused.focus();
      if (now) root.remove(); else setTimeout(() => root.remove(), 300);
    }
    const api = { close };
    cur = api;
    return api;
  }

  window.MascotWheel = { open, isOpen: () => !!cur, COLORS, paintMascot, FlameRec };
})();
